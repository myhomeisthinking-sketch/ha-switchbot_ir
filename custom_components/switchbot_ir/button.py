"""Button platform: every registered item becomes a button entity."""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .errors import ManagerError

_LOGGER = logging.getLogger(__name__)


DeviceFor = Callable[[dict[str, Any]], dict[str, Any]]
"""登録内容(item)から、そのボタンが属するデバイスの情報を返す関数。

返す辞書は {"identifiers": {(DOMAIN, id)}, "name": ..., "manufacturer": ..., "model": ...}。
"""


def unique_id(key: str) -> str:
    return f"{DOMAIN}_{key}"


class PanelButton(ButtonEntity):
    """パネルで登録した1件(信号・ボタン)に対応するボタンエンティティ。"""

    _attr_should_poll = False
    _attr_has_entity_name = False

    def __init__(
        self,
        press: Callable[[str], Awaitable[None]],
        key: str,
        item: dict[str, Any],
        device: dict[str, Any],
    ) -> None:
        self._press = press
        self.key = key
        self._attr_unique_id = unique_id(key)
        self._apply(item, device)

    def _apply(self, item: dict[str, Any], device: dict[str, Any]) -> None:
        self._attr_name = item["alias"]
        self._attr_icon = item.get("icon") or None
        self._attr_device_info = DeviceInfo(**device)

    @callback
    def update_item(self, item: dict[str, Any], device: dict[str, Any]) -> None:
        self._apply(item, device)
        if self.hass is not None:
            self.async_write_ha_state()

    async def async_press(self) -> None:
        try:
            await self._press(self.key)
        except ManagerError as err:
            raise HomeAssistantError(str(err)) from err


class ButtonHub:
    """ボタンエンティティの追加・更新・削除をまとめて扱う。"""

    def __init__(
        self,
        hass: HomeAssistant,
        press: Callable[[str], Awaitable[None]],
        device_for: DeviceFor,
    ) -> None:
        self.hass = hass
        self._press = press
        self._device_for = device_for
        self._entry: ConfigEntry | None = None
        self._add: AddEntitiesCallback | None = None
        self.entities: dict[str, PanelButton] = {}

    # ---- プラットフォームとの接続 -------------------------------------
    def attach(
        self,
        entry: ConfigEntry,
        add_entities: AddEntitiesCallback,
        items: dict[str, dict[str, Any]],
    ) -> None:
        self._entry = entry
        self._add = add_entities
        for key, item in items.items():
            self._register(key, item)
        add_entities([self._make(key, item) for key, item in items.items()])

    def detach(self) -> None:
        self._entry = None
        self._add = None
        self.entities.clear()

    # ---- 内部 ------------------------------------------------------------
    def _register(self, key: str, item: dict[str, Any]) -> None:
        """エンティティIDが「button.<接頭句><ID>」になるよう、先にレジストリへ登録しておく。"""
        er.async_get(self.hass).async_get_or_create(
            "button",
            DOMAIN,
            unique_id(key),
            suggested_object_id=key,
            config_entry=self._entry,
            original_name=item["alias"],
        )

    def _make(self, key: str, item: dict[str, Any]) -> PanelButton:
        ent = PanelButton(self._press, key, item, self._device_for(item))
        self.entities[key] = ent
        return ent

    # ---- 操作 ------------------------------------------------------------
    def entity_id(self, key: str) -> str | None:
        """レジストリ上の実際のエンティティID(HAの画面で変更されていても追従する)。"""
        return er.async_get(self.hass).async_get_entity_id("button", DOMAIN, unique_id(key))

    def is_taken(self, object_id: str) -> bool:
        entity_id = f"button.{object_id}"
        return (
            er.async_get(self.hass).async_is_registered(entity_id)
            or self.hass.states.get(entity_id) is not None
        )

    # ---- HAの画面で変更された、デバイス名・ボタン名・アイコン ----------------------------
    def ha_changes(self, key: str, item: dict[str, Any], device_name: str) -> dict[str, str]:
        """HA側で、ユーザーが上書きした名前・アイコンのうち、パネルの内容と違うものを返す。

        HAは、ユーザーが変更した値を別に保存し、表示ではそちらを優先する。パネルで変えても、
        HAの表示は変わらなくなるので、パネルで知らせる。エンティティIDの変更は、対象外
        (パネルは、現在のIDを追従して表示するため)。
        """
        registry = er.async_get(self.hass)
        entity_id = self.entity_id(key)
        entry = registry.async_get(entity_id) if entity_id else None
        if entry is None:
            return {}
        changes: dict[str, str] = {}
        if entry.name and entry.name != item["alias"]:
            changes["name"] = entry.name
        if entry.icon and entry.icon != (item.get("icon") or ""):
            changes["icon"] = entry.icon
        device = dr.async_get(self.hass).async_get(entry.device_id) if entry.device_id else None
        if device is not None and device.name_by_user and device.name_by_user != device_name:
            changes["device_name"] = device.name_by_user
        return changes

    # ---- エリア(デバイス単位) ---------------------------------------------------
    # ボタン(エンティティ)ごとにエリアを設定すると、同じ機器のボタンが、HAの一覧で別のグループに
    # 分かれてしまうため、エリアは、機器のデバイスにだけ設定する。ボタンは、デバイスのエリアを引き継ぐ。
    def area_exists(self, area_id: str) -> bool:
        return ar.async_get(self.hass).async_get_area(area_id) is not None

    def _find_device(self, device: dict[str, Any]) -> dr.DeviceEntry | None:
        """このインテグレーションの config entry に属するデバイスを、identifiers から探す。

        HA 2026.8 以降、identifiers は config entry ごとにしか一意でないため、
        async_get_device は非推奨。config entry を指定する async_get_device_by_identifier を使う。
        """
        if self._entry is None:
            return None
        dev_reg = dr.async_get(self.hass)
        for identifier in device["identifiers"]:
            found = dev_reg.async_get_device_by_identifier(identifier, self._entry.entry_id)
            if found is not None:
                return found
        return None

    def device_exists(self, device: dict[str, Any]) -> bool:
        return self._find_device(device) is not None

    def device_area(self, device: dict[str, Any]) -> str:
        """HAのデバイスの、現在のエリアID(デバイスがなければ空)。"""
        found = self._find_device(device)
        return (found.area_id if found is not None else None) or ""

    def set_device_area(self, device: dict[str, Any], area_id: str | None) -> bool:
        """デバイスのエリアを設定する(空・Noneで解除)。デバイスがまだなければ False。"""
        dev_reg = dr.async_get(self.hass)
        found = self._find_device(device)
        if found is None:
            return False
        dev_reg.async_update_device(found.id, area_id=area_id or None)
        # エンティティ単位のエリア(上書き)が残っていると、同じ機器のボタンが別のグループに
        # 分かれるので、解除して、デバイスのエリアに揃える
        ent_reg = er.async_get(self.hass)
        for entry in er.async_entries_for_device(ent_reg, found.id, include_disabled_entities=True):
            if entry.platform == DOMAIN and entry.area_id:
                ent_reg.async_update_entity(entry.entity_id, area_id=None)
        return True

    def add(self, key: str, item: dict[str, Any]) -> None:
        if self._add is None:
            raise ManagerError("ボタンのプラットフォームが読み込まれていません", 503)
        self._register(key, item)
        self.sync_device(key, item)  # デバイスを先に作っておく(エリアを、すぐ設定できるように)
        self._add([self._make(key, item)])

    def update(self, key: str, item: dict[str, Any], align: bool = False) -> None:
        """align=True: パネルでの変更。HA側で上書きされた名前・アイコンを外して、パネルの値に揃える。"""
        ent = self.entities.get(key)
        if ent is not None:
            ent.update_item(item, self._device_for(item))
        self.sync_device(key, item, align)
        if align:
            self.clear_entity_overrides(key, item)

    # ---- デバイス(ボタンを、家電・リモコンごとのデバイスにまとめる) -----------------
    def sync_device(self, key: str, item: dict[str, Any], align: bool = False) -> None:
        """ボタンが属するデバイスを、登録内容に合わせる(デバイス名の変更・付け替えにも対応)。

        align=True: パネルでの変更。HA側で上書きされたデバイス名を外して、パネルの名前に揃える。
        """
        if self._entry is None:
            return
        registry = er.async_get(self.hass)
        entity_id = self.entity_id(key)
        entry = registry.async_get(entity_id) if entity_id else None
        if entry is None:
            return
        device = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self._entry.entry_id, **self._device_for(item)
        )
        previous = entry.device_id
        if previous != device.id:
            registry.async_update_entity(entity_id, device_id=device.id)
            self._drop_empty_device(previous)
        if align and device.name_by_user:
            dr.async_get(self.hass).async_update_device(device.id, name_by_user=None)

    def sync_devices(self, items: dict[str, dict[str, Any]], align: bool = False) -> None:
        """全ボタンのデバイスを、登録内容に合わせる(取得結果・名称が変わったとき)。"""
        for key, item in items.items():
            ent = self.entities.get(key)
            if ent is not None:
                ent.update_item(item, self._device_for(item))
            self.sync_device(key, item, align)

    def _drop_empty_device(self, device_id: str | None) -> None:
        """エンティティが1つもなくなったデバイスは、削除する。"""
        if not device_id:
            return
        if er.async_entries_for_device(
            er.async_get(self.hass), device_id, include_disabled_entities=True
        ):
            return
        dr.async_get(self.hass).async_remove_device(device_id)

    # ---- HAの画面での変更を取り込む/揃えるための補助 ---------------------------------
    def key_for_entity_id(self, entity_id: str) -> str | None:
        """読み込み済みのボタンのうち、このエンティティIDのものの登録キー(なければ None)。"""
        for key, ent in self.entities.items():
            if ent.entity_id == entity_id:
                return key
        return None

    def is_disabled(self, key: str) -> bool:
        """HAの画面で、そのボタンのエンティティが無効化されているか。"""
        registry = er.async_get(self.hass)
        entity_id = self.entity_id(key)
        entry = registry.async_get(entity_id) if entity_id else None
        return entry is not None and entry.disabled_by is not None

    def device_user_name(self, device: dict[str, Any]) -> str:
        """HAの画面で、そのデバイスに付けられた名前(上書きがなければ空)。"""
        found = self._find_device(device)
        return (found.name_by_user if found is not None else None) or ""

    def clear_entity_overrides(self, key: str, item: dict[str, Any]) -> None:
        """HA側の名前・アイコンの上書きを外し、HAが持つ元の値も、パネルの値に揃える。"""
        registry = er.async_get(self.hass)
        entity_id = self.entity_id(key)
        entry = registry.async_get(entity_id) if entity_id else None
        if entry is None:
            return
        icon = item.get("icon") or None
        fields: dict[str, Any] = {}
        if entry.name:
            fields["name"] = None
        if entry.icon:
            fields["icon"] = None
        if entry.original_name != item["alias"]:
            fields["original_name"] = item["alias"]
        if entry.original_icon != icon:
            fields["original_icon"] = icon
        if fields:
            registry.async_update_entity(entity_id, **fields)

    def clear_device_override(self, device: dict[str, Any]) -> None:
        dev_reg = dr.async_get(self.hass)
        found = self._find_device(device)
        if found is not None and found.name_by_user:
            dev_reg.async_update_device(found.id, name_by_user=None)

    def orphans(self, items: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
        """HAのレジストリにあるが、台帳(パネル)に登録のないボタン。信号データがないので、復元はできない。"""
        if self._entry is None:
            return []
        registry = er.async_get(self.hass)
        prefix = f"{DOMAIN}_"
        found: list[dict[str, str]] = []
        for entry in er.async_entries_for_config_entry(registry, self._entry.entry_id):
            uid = entry.unique_id or ""
            if (
                entry.platform != DOMAIN
                or not entry.entity_id.startswith("button.")
                or not uid.startswith(prefix)
                or uid[len(prefix):] in items
            ):
                continue
            found.append(
                {
                    "entity_id": entry.entity_id,
                    "name": entry.name or entry.original_name or entry.entity_id,
                }
            )
        return found

    def remove_orphan(self, entity_id: str, items: dict[str, dict[str, Any]]) -> bool:
        """台帳にないエンティティだけを、レジストリから削除する(台帳にあるものは、消さない)。"""
        if entity_id not in {o["entity_id"] for o in self.orphans(items)}:
            return False
        registry = er.async_get(self.hass)
        entry = registry.async_get(entity_id)
        device_id = entry.device_id if entry is not None else None
        registry.async_remove(entity_id)
        self._drop_empty_device(device_id)
        return True

    def remove(self, key: str) -> str:
        """エンティティとレジストリ登録を削除する。戻り値: removed / absent"""
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id("button", DOMAIN, unique_id(key))
        entry = registry.async_get(entity_id) if entity_id else None
        device_id = entry.device_id if entry is not None else None
        ent = self.entities.pop(key, None)
        result = "absent"
        if entity_id is not None:
            registry.async_remove(entity_id)  # 生きているエンティティも、これで取り除かれる
            self._drop_empty_device(device_id)
            result = "removed"
        elif ent is not None and ent.hass is not None:
            self.hass.async_create_task(ent.async_remove())
            result = "removed"
        return result


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    mgr = hass.data[DOMAIN]["manager"]
    mgr.hub.attach(entry, async_add_entities, mgr.ledger.buttons)
