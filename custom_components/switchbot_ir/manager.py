"""Core logic of SwitchBot IR (cloud)."""
from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from homeassistant.components import persistent_notification
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from . import references
from .api import (
    SwitchBotApiError,
    SwitchBotAuthError,
    SwitchBotClient,
    SwitchBotConnectionError,
    SwitchBotError,
    SwitchBotRateLimitError,
)
from .const import (
    CHANGE_DEBOUNCE,
    CMD_CUSTOM,
    CMD_STANDARD,
    COMMAND_RE,
    COMMAND_TYPES,
    DAILY_LIMIT,
    DEVICE_ID_RE,
    DOMAIN,
    ICON_RE,
    RECREATE_DELAY,
    SLUG_PREFIX,
    SLUG_RE,
)

from .button import ButtonHub
from .errors import ManagerError
from .ledger import Ledger

_LOGGER = logging.getLogger(__name__)
T = TypeVar("T")

NOTIFICATION_ID = f"{DOMAIN}_auth"

def _clean_name(value: Any, limit: int) -> str:
    """HAの画面で付けられた名前を、台帳へ入れる形に整える(制御文字を除き、長さを制限)。"""
    return re.sub(r"[\x00-\x1f\x7f]", "", str(value or "")).strip()[:limit]


_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_CRED_RE = re.compile(r"^[\x21-\x7e]{8,512}$")
MAX_REMOTES = 500


def _text(value: Any, limit: int = 100) -> str | None:
    """クラウドから受け取った文字列は、制御文字を除き、長さを制限して保存する。"""
    if value is None:
        return None
    return _CTRL.sub("", str(value)).strip()[:limit]

# SwitchBot API の statusCode(100以外)に添えるヒント
API_HINTS = {
    151: "デバイスの種類が合いません",
    152: "リモコン(デバイス)が見つかりません。「情報を取得」で一覧を更新してください",
    160: "このコマンドは、リモコンが対応していません。ボタン名・コマンド名を確認してください",
    161: "デバイスがオフラインです",
    171: "ハブがオフラインです",
    190: "デバイスの内部エラー、またはコマンドの形式(パラメータなど)が不正の可能性があります",
}


def remote_label(meta: dict[str, Any]) -> str:
    """'ハブ名 / リモコン名(種類)' 形式のラベル."""
    name = meta.get("name") or meta.get("device_id", "?")
    if meta.get("remote_type"):
        name = f"{name}({meta['remote_type']})"
    return f"{meta['hub_name']} / {name}" if meta.get("hub_name") else name


def default_command_type(remote_type: str | None) -> str:
    """学習させるタイプ(DIY・Others)はカスタムボタン、それ以外は標準コマンドを既定にする."""
    rt = (remote_type or "").strip()
    return CMD_CUSTOM if rt == "Others" or rt.startswith("DIY") else CMD_STANDARD


class SwitchBotManager:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.ledger = Ledger(hass)
        self.session = async_get_clientsession(hass)
        self.client = SwitchBotClient(
            self.session,
            lambda: (self.ledger.token, self.ledger.secret),
            self.ledger.count_request,
        )
        self.hub = ButtonHub(hass, self.press_button, self.device_for)
        self.auth_failed = False
        # HAの画面での変更を取り込む処理の、待機中のタイマー
        self._import_unsub: Callable[[], None] | None = None
        self._recreate: dict[str, Callable[[], None]] = {}

    def device_for(self, item: dict[str, Any]) -> dict[str, Any]:
        """ボタンは、そのリモコンのデバイスにまとめる。"""
        did = item["device_id"]
        meta = self._remote_map().get(did) or {}
        return {
            "identifiers": {(DOMAIN, did)},
            "name": self.ledger.group_names.get(did) or meta.get("name") or did,
            "manufacturer": "SwitchBot",
            "model": meta.get("remote_type") or "IR Remote",
        }

    def _base_name(self, item: dict[str, Any]) -> str:
        """クラウドの名前(HAの画面で名前を付ける前の、元の名前)。"""
        did = item["device_id"]
        return (self._remote_map().get(did) or {}).get("name") or did

    async def async_setup(self) -> None:
        await self.ledger.async_load()

    # ------------------------------------------- HAの画面での変更との同期
    # 方針: 名前・アイコンは、HAの画面での変更を正として台帳へ取り込む。パネルでの変更は、HA側の
    # 上書きを外して揃える。HAでエンティティが削除されたら再作成する(台帳が登録内容の保管庫のため)。
    # 台帳にないのにHAに残っているエンティティは、自動では消さず、パネルから削除を選ばせる。
    # リモコン名は、クラウドの名前が元になる。HAの画面で名前を付けると、その名前を台帳に保存して優先する
    # (HAの画面で名前の欄を空にすると、クラウドの名前に戻る)。

    def _log_change(self, text: str) -> None:
        """HAの画面での変更の同期の結果を、ログに残す(パネルには、表示しない)。"""
        _LOGGER.info("HAでの変更の同期: %s", text)

    def start_listeners(self) -> list[Callable[[], None]]:
        """レジストリの更新イベントを購読する。戻り値は、購読解除の関数。"""
        return [
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_entity_event),
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_device_event),
        ]

    @callback
    def async_shutdown(self) -> None:
        if self._import_unsub is not None:
            self._import_unsub()
            self._import_unsub = None
        for unsub in self._recreate.values():
            unsub()
        self._recreate.clear()

    @callback
    def _on_entity_event(self, event: Event) -> None:
        data = event.data
        action = data.get("action")
        entity_id = data.get("entity_id")
        if not entity_id:
            return
        if action == "update":
            if not ({"name", "icon"} & set(data.get("changes") or {})):
                return
            entry = er.async_get(self.hass).async_get(entity_id)
            if entry is not None and entry.platform == DOMAIN:
                self._schedule_import()
        elif action == "remove":
            key = self.hub.key_for_entity_id(entity_id)
            if key is not None and key in self.ledger.buttons:
                self._schedule_recreate(key)

    @callback
    def _on_device_event(self, event: Event) -> None:
        data = event.data
        if data.get("action") != "update" or "name_by_user" not in (data.get("changes") or {}):
            return
        device = dr.async_get(self.hass).async_get(data.get("device_id", ""))
        if device is not None and any(i[0] == DOMAIN for i in device.identifiers):
            self._schedule_import()

    @callback
    def _schedule_import(self) -> None:
        if self._import_unsub is not None:
            return

        @callback
        def _run(_now) -> None:  # noqa: ANN001
            self._import_unsub = None
            try:
                self.import_ha_changes()
            except Exception:  # noqa: BLE001
                _LOGGER.exception("HAでの変更の取り込みに失敗しました")

        self._import_unsub = async_call_later(self.hass, CHANGE_DEBOUNCE, _run)

    @callback
    def _schedule_recreate(self, key: str) -> None:
        if key in self._recreate:
            return

        @callback
        def _run(_now) -> None:  # noqa: ANN001
            self._recreate.pop(key, None)
            item = self.ledger.buttons.get(key)
            if item is None or self.hub.entity_id(key) is not None:
                return
            try:
                self.hub.add(key, item)
                self._log_change(f"HAで削除された {self._eid(key)} を、再作成しました")
            except Exception:  # noqa: BLE001
                _LOGGER.exception("ボタン %s の再作成に失敗しました", key)

        self._recreate[key] = async_call_later(self.hass, RECREATE_DELAY, _run)

    def _groups(self) -> dict[str, dict[str, Any]]:
        """HAのデバイス(1つのリモコン)ごとに、そのボタンを1つ(名前の取得用)。"""
        groups: dict[str, dict[str, Any]] = {}
        for b in self.ledger.buttons.values():
            groups.setdefault(b["device_id"], b)
        return groups

    def _prune_group_names(self) -> None:
        live = set(self._groups())
        for gid in [g for g in self.ledger.group_names if g not in live]:
            self.ledger.del_group_name(gid)

    def _collect_ha_changes(self) -> list[dict[str, Any]]:
        """HA側で上書きされた名前・アイコンのうち、台帳へ取り込めるものを集める。

        取り込めないもの(空・不正なアイコン)は含めない(パネルに警告が残る)。
        """
        found: list[dict[str, Any]] = []
        for gid, item in self._groups().items():
            info = self.device_for(item)
            current = info["name"]
            ha_name = self.hub.device_user_name(info)
            if ha_name:
                new = _clean_name(ha_name, 100)
                if new and new != current:
                    found.append(
                        {"kind": "device", "id": gid, "field": "name", "label": current, "old": current, "new": new}
                    )
            elif gid in self.ledger.group_names and self.hub.device_exists(info):
                # HAの画面で名前の上書きが外された: クラウドの名前に戻す
                base = self._base_name(item)
                found.append(
                    {"kind": "device", "id": gid, "field": "reset", "label": current, "old": current, "new": base}
                )
        for key, b in self.ledger.buttons.items():
            ha = self.hub.ha_changes(key, b, self.device_for(b)["name"])
            name = _clean_name(ha.get("name"), 80)
            if name and name != b["alias"]:
                found.append(
                    {"kind": "button", "id": key, "field": "name", "label": self._eid(key), "old": b["alias"], "new": name}
                )
            icon = ha.get("icon", "")
            if icon and ICON_RE.match(icon) and icon != (b.get("icon") or ""):
                found.append(
                    {"kind": "button", "id": key, "field": "icon", "label": self._eid(key), "old": b.get("icon") or "", "new": icon}
                )
        return found

    def _apply_changes(self, changes: list[dict[str, Any]]) -> list[str]:
        """集めた変更を、台帳とエンティティへ反映し、履歴に残す。反映した内容の説明を返す。"""
        texts: list[str] = []
        devices_changed = False
        for c in changes:
            if c["kind"] != "device":
                continue
            if c["field"] == "name":
                self.ledger.set_group_name(c["id"], c["new"])
                texts.append(f"リモコン名: 「{c['old']}」→「{c['new']}」")
            else:
                self.ledger.del_group_name(c["id"])
                texts.append(f"リモコン名の上書きが外されたので、元の名前「{c['new']}」に戻しました")
            devices_changed = True
        per_key: dict[str, dict[str, str]] = {}
        for c in changes:
            if c["kind"] == "button":
                per_key.setdefault(c["id"], {})[c["field"]] = c["new"]
        for key, upd in per_key.items():
            b = self.ledger.buttons.get(key)
            if b is None:
                continue
            item = dict(b)
            parts = []
            if "name" in upd:
                item["alias"] = upd["name"]
                parts.append(f"名前「{b['alias']}」→「{upd['name']}」")
            if "icon" in upd:
                item["icon"] = upd["icon"]
                parts.append(f"アイコン「{b.get('icon') or 'なし'}」→「{upd['icon']}」")
            self.ledger.set_button(key, item)
            self.hub.update(key, item)
            texts.append(f"{self._eid(key)}: " + "、".join(parts))
        if devices_changed:
            self.hub.sync_devices(self.ledger.buttons)
        for text in texts:
            self._log_change(f"HAでの変更を取り込みました: {text}")
        return texts

    def import_ha_changes(self) -> list[str]:
        changes = self._collect_ha_changes()
        return self._apply_changes(changes) if changes else []

    def reconcile(self) -> None:
        """起動時の突き合わせ。HAが止まっていた間の変更も、ここで拾う。"""
        try:
            self.import_ha_changes()
        except Exception:  # noqa: BLE001
            _LOGGER.exception("台帳とHAの突き合わせに失敗しました")

    def sync_state(self) -> dict[str, Any]:
        return {
            "orphans": self.hub.orphans(self.ledger.buttons),
        }

    def delete_orphans(self, entity_ids: list[str] | None) -> int:
        """台帳にないエンティティを、HAから削除する(entity_ids が None なら全て)。"""
        targets = (
            entity_ids
            if entity_ids is not None
            else [o["entity_id"] for o in self.hub.orphans(self.ledger.buttons)]
        )
        count = sum(1 for eid in targets if self.hub.remove_orphan(eid, self.ledger.buttons))
        if count:
            self._log_change(f"台帳にないエンティティ{count}件を、HAから削除しました")
        return count

    # ------------------------------------------------------------ cloud access

    def _set_auth_failed(self, failed: bool) -> None:
        if failed == self.auth_failed:
            return
        self.auth_failed = failed
        if failed:
            persistent_notification.async_create(
                self.hass,
                "SwitchBotのトークンまたはシークレットが無効です(リセットされた可能性があります)。"
                "サイドバーの「SwitchBot IR」→「設定」から入力し直してください。",
                title="SwitchBot IR: 認証に失敗しました",
                notification_id=NOTIFICATION_ID,
            )
        else:
            persistent_notification.async_dismiss(self.hass, NOTIFICATION_ID)

    @staticmethod
    def _convert(err: SwitchBotError) -> ManagerError:
        if isinstance(err, SwitchBotRateLimitError):
            return ManagerError("APIのレート制限に達しました。しばらく待ってください", 502)
        if isinstance(err, SwitchBotConnectionError):
            return ManagerError(f"SwitchBotクラウドに接続できません: {err}", 502)
        if isinstance(err, SwitchBotApiError):
            hint = API_HINTS.get(err.code)
            text = f"SwitchBot APIがエラーを返しました(code {err.code}: {err.api_message})"
            return ManagerError(f"{hint}\n{text}" if hint else text, 502)
        return ManagerError(f"SwitchBot APIでエラーが発生しました: {err}", 502)

    async def _cloud(self, call: Callable[[], Awaitable[T]]) -> T:
        if not (self.ledger.token and self.ledger.secret):
            raise ManagerError("トークンとシークレットが未設定です。「設定」から入力してください")
        try:
            result = await call()
        except SwitchBotAuthError as err:
            self._set_auth_failed(True)
            raise ManagerError(
                "認証に失敗しました。トークン・シークレットが無効(リセットされた可能性)か、"
                f"1日の上限({DAILY_LIMIT}回)を超えた可能性があります。「設定」を確認してください",
                502,
            ) from err
        except SwitchBotError as err:
            raise self._convert(err) from err
        self._set_auth_failed(False)
        return result

    async def update_credentials(self, token: str, secret: str) -> None:
        token = (token or "").strip() or self.ledger.token
        secret = (secret or "").strip() or self.ledger.secret
        if not token or not secret:
            raise ManagerError("トークンとシークレットの両方を入力してください")
        if not (_CRED_RE.match(token) and _CRED_RE.match(secret)):
            raise ManagerError(
                "トークンまたはシークレットの形式が不正です(空白を含まない半角の英数字・記号、8〜512文字)"
            )
        probe = SwitchBotClient(
            self.session, lambda: (token, secret), self.ledger.count_request
        )
        try:
            await probe.get_devices()
        except SwitchBotAuthError as err:
            raise ManagerError("トークンまたはシークレットが無効です。入力を確認してください", 400) from err
        except SwitchBotError as err:
            raise self._convert(err) from err
        self.ledger.set_credentials(token, secret)
        self._set_auth_failed(False)

    # ------------------------------------------------------------ fetch (明示操作)

    def status(self) -> dict[str, Any]:
        cache = self.ledger.cache
        return {
            "configured": bool(self.ledger.token and self.ledger.secret),
            "auth_failed": self.auth_failed,
            "fetched_at": cache.get("fetched_at"),
            "count": len(cache.get("remotes") or []),
            "calls_today": self.ledger.today_count(),
            "daily_limit": DAILY_LIMIT,
        }

    async def fetch(self) -> dict[str, Any]:
        """クラウドから赤外線リモコンの一覧を取得する。パネルの「情報を取得」を押したときだけ呼ばれる。"""
        body = await self._cloud(lambda: self.client.get_devices())
        hubs = {d.get("deviceId"): d.get("deviceName") for d in body.get("deviceList") or []}
        remotes = [
            {
                "device_id": str(r["deviceId"]),
                "name": _text(r.get("deviceName")),
                "remote_type": _text(r.get("remoteType"), 40),
                "hub_name": _text(hubs.get(r.get("hubDeviceId"))),
            }
            for r in (body.get("infraredRemoteList") or [])[:MAX_REMOTES]
            if DEVICE_ID_RE.match(str(r.get("deviceId") or ""))
        ]
        self.ledger.set_cache({"fetched_at": dt_util.utcnow().isoformat(), "remotes": remotes})
        self.hub.sync_devices(self.ledger.buttons)  # リモコン名の変更を、デバイス名に反映する
        return self.status()

    def _remote_map(self) -> dict[str, dict[str, Any]]:
        return {r["device_id"]: r for r in self.ledger.cache.get("remotes") or []}

    # ------------------------------------------------------------- validation

    @staticmethod
    def _check_command(
        device_id: str, command_type: str, command: str, parameter: str
    ) -> tuple[str, str, str, str]:
        device_id = (device_id or "").strip()
        command_type = (command_type or "").strip()
        command = (command or "").strip()
        parameter = (parameter or "").strip() or "default"
        if not DEVICE_ID_RE.match(device_id):
            raise ManagerError("リモコンのIDが不正です")
        if command_type not in COMMAND_TYPES:
            raise ManagerError("種別が不正です")
        if not command or len(command) > 80 or _CTRL.search(command):
            raise ManagerError("ボタン名を入力してください(80文字以内)")
        if command_type == CMD_STANDARD and not COMMAND_RE.match(command):
            raise ManagerError("標準コマンドのボタン名は、半角英数字で入力してください(例 turnOn)")
        if command_type == CMD_CUSTOM:
            parameter = "default"
        if len(parameter) > 200 or _CTRL.search(parameter):
            raise ManagerError("パラメータが不正です(200文字以内)")
        return device_id, command_type, command, parameter

    @staticmethod
    def _check_fields(alias: str, icon: str) -> tuple[str, str]:
        alias = _CTRL.sub("", alias or "").strip()
        icon = (icon or "").strip()
        if not alias or len(alias) > 80:
            raise ManagerError("アクション名称を入力してください(80文字以内)")
        if icon and not ICON_RE.match(icon):
            raise ManagerError("アイコンの形式が不正です(例 mdi:television)")
        return alias, icon

    # ------------------------------------------------------------------ send

    async def send(self, device_id: str, command: str, command_type: str, parameter: str) -> None:
        d, t, c, p = self._check_command(device_id, command_type, command, parameter)
        await self._cloud(lambda: self.client.send_command(d, c, t, p))

    async def test_send(
        self, device_id: str, command_type: str, command: str, parameter: str
    ) -> None:
        if (device_id or "").strip() not in self._remote_map():
            raise ManagerError("リモコンが一覧にありません。「情報を取得」を押してください", 404)
        await self.send(device_id, command, command_type, parameter)

    # ----------------------------------------------------------------- remotes

    def _eid(self, key: str) -> str:
        return self.hub.entity_id(key) or f"button.{key}"

    async def list_remotes(self) -> list[dict[str, Any]]:
        remotes = self._remote_map()
        out = []
        for did, meta in remotes.items():
            out.append(
                {
                    "device_id": did,
                    "label": remote_label(meta),
                    "name": meta.get("name") or "",
                    "remote_type": meta.get("remote_type") or "",
                    "default_type": default_command_type(meta.get("remote_type")),
                    "buttons": [
                        {
                            "key": k,
                            "entity_id": self._eid(k),
                            "alias": b["alias"],
                            "command": b["command"],
                            "command_type": b["command_type"],
                        }
                        for k, b in self.ledger.buttons.items()
                        if b["device_id"] == did
                    ],
                }
            )
        return out

    # ------------------------------------------------------------------ buttons

    async def list_buttons(self) -> list[dict[str, Any]]:
        remotes = self._remote_map()
        out = []
        for key, b in self.ledger.buttons.items():
            meta = remotes.get(b["device_id"])
            out.append(
                {
                    "key": key,
                    "entity_id": self._eid(key),
                    "ha_changes": self.hub.ha_changes(key, b, self.device_for(b)["name"]),
                    "disabled": self.hub.is_disabled(key),
                    "group_area_id": self.hub.device_area(self.device_for(b)),
                    "alias": b["alias"],
                    "icon": b.get("icon") or "",
                    "device_id": b["device_id"],
                    "label": remote_label(meta) if meta else None,
                    "command_type": b["command_type"],
                    "command": b["command"],
                    "parameter": b["parameter"],
                    # パネルの一覧で、リモコンごとにまとめるための項目
                    "group_id": b["device_id"],
                    "group_name": self.device_for(b)["name"],
                    "group_sub": (meta or {}).get("remote_type") or "",
                }
            )
        return out

    @staticmethod
    def _same_button(b: dict[str, Any], d: str, t: str, c: str, p: str) -> bool:
        return (b["device_id"], b["command_type"], b["command"], b["parameter"]) == (d, t, c, p)

    def _check_area(self, area_id: str | None) -> str | None:
        """None=変更しない / 空文字=解除 / ID=そのエリア(存在を確認)。"""
        if area_id is None:
            return None
        area_id = area_id.strip()
        if area_id and not self.hub.area_exists(area_id):
            raise ManagerError("エリアが見つかりません", status=404)
        return area_id

    async def add_button(
        self,
        device_id: str,
        command_type: str,
        command: str,
        parameter: str,
        slug: str,
        alias: str,
        icon: str,
    ) -> dict[str, Any]:
        alias, icon = self._check_fields(alias, icon)
        if not SLUG_RE.match(slug or ""):
            raise ManagerError("IDは小文字英数字とアンダースコアで入力してください(40文字以内)")
        d, t, c, p = self._check_command(device_id, command_type, command, parameter)
        if d not in self._remote_map():
            raise ManagerError("リモコンが一覧にありません。「情報を取得」を押してください", 404)
        key = f"{SLUG_PREFIX}{slug}"
        if key in self.ledger.buttons or self.hub.is_taken(key):
            raise ManagerError(f"button.{key} は既に使われています", status=409)
        for k, b in self.ledger.buttons.items():
            if self._same_button(b, d, t, c, p):
                raise ManagerError(
                    f"同じボタンが {self._eid(k)} として登録済みです",
                    status=409,
                    extra={"match": {"key": k, "entity_id": self._eid(k)}},
                )
        item = {
            "alias": alias,
            "icon": icon,
            "device_id": d,
            "command_type": t,
            "command": c,
            "parameter": p,
        }
        self.ledger.set_button(key, item)
        self.hub.add(key, item)
        return {"key": key, "entity_id": self._eid(key)}

    async def update_button(
        self,
        key: str,
        alias: str,
        icon: str,
        device_id: str,
        command_type: str,
        command: str,
        parameter: str,
    ) -> dict[str, Any]:
        alias, icon = self._check_fields(alias, icon)
        d, t, c, p = self._check_command(device_id, command_type, command, parameter)
        current = self.ledger.buttons.get(key)
        if current is None:
            raise ManagerError(f"button.{key} が見つかりません", status=404)
        if d != current["device_id"] and d not in self._remote_map():
            raise ManagerError("リモコンが一覧にありません。「情報を取得」を押してください", 404)
        for k, b in self.ledger.buttons.items():
            if k != key and self._same_button(b, d, t, c, p):
                raise ManagerError(f"同じボタンが {self._eid(k)} として登録済みです", status=409)
        item = {
            "alias": alias,
            "icon": icon,
            "device_id": d,
            "command_type": t,
            "command": c,
            "parameter": p,
        }
        self.ledger.set_button(key, item)
        self.hub.update(key, item, align=True)
        return {"key": key, "entity_id": self._eid(key)}

    async def delete_button(self, key: str) -> dict[str, Any]:
        if key not in self.ledger.buttons:
            raise ManagerError(f"button.{key} が見つかりません", status=404)
        self.ledger.del_button(key)  # 先に台帳から消す(HA側の削除と誤認して再作成しないため)
        result = self.hub.remove(key)
        self._prune_group_names()
        return {"ok": True, "entity": result}

    async def button_references(self, key: str) -> list[dict[str, Any]]:
        return await self.hass.async_add_executor_job(
            references.search_references, self.hass.config.config_dir, self._eid(key)
        )

    async def set_group_area(self, group_id: str, area_id: str) -> dict[str, Any]:
        """リモコン(HAのデバイス)のエリアを設定する。ボタンは、デバイスのエリアを引き継ぐ。"""
        area_id = self._check_area(area_id or "") or ""
        item = next((b for b in self.ledger.buttons.values() if b["device_id"] == group_id), None)
        if item is None:
            raise ManagerError("リモコンが見つかりません", status=404)
        self.hub.set_device_area(self.device_for(item), area_id)
        return {"group_id": group_id, "area_id": area_id}

    async def press_button(self, key: str) -> None:
        b = self.ledger.buttons.get(key)
        if b is None:
            raise ManagerError("ボタンが見つかりません", status=404)
        if self.hub.is_disabled(key):
            raise ManagerError("このボタンは、HAで無効化されています。HAで有効にしてください", status=409)
        await self.send(b["device_id"], b["command"], b["command_type"], b["parameter"])
