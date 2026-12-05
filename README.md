# SwitchBot IR

[日本語](#日本語) | [English](#english)

---

# 日本語

SwitchBot の**クラウドAPI**を使い、ハブに登録した**赤外線リモコン**のボタンを、Home Assistant の**ボタンエンティティ**として登録・管理するカスタムインテグレーションです（赤外線リモコンのみが対象です）。

HA標準の `switchbot_cloud` 統合とは別に動作します。

## 特長

- SwitchBotアプリで登録した赤外線リモコンの一覧を取得し、`button.ir_sb_cloud_...` として登録
- SwitchBotアプリで学習させたボタン（カスタムボタン）と、標準コマンド（`turnOn` など）の両方に対応
- 標準コマンドの一覧画面（リモコンの種類別）を内蔵
- サイドバーの専用パネル（管理者のみ）で、登録・編集・削除
- クラウドへの問い合わせは、「情報を取得」を押したときだけ
- 削除するとき、そのボタンを参照している設定を一覧表示
- ボタンはリモコンごとにまとまり、パネルの一覧もリモコンごとに表示
- ダッシュボード用のカード（YAML）をリモコンごとに生成
- エリアはリモコンごとに指定（そのリモコンのボタンは、すべて同じエリアになります）
- HAの画面で変更した名前・アイコンは、自動でパネルへ取り込み（下の「HAの画面での変更の扱い」を参照）

## 前提

- SwitchBot のトークンとシークレット（SwitchBotアプリ：プロフィール → 設定 → アプリバージョンを10回タップ → 開発者向けオプション）
- SwitchBot ハブに、赤外線リモコンが登録されていること
- インターネットへの接続（クラウドAPIを使います）

## 動作確認環境

- インストール方法：Home Assistant OS
- Home Assistant Core：2026.11.2
- Supervisor：2026.11.0
- Operating System：18.4
- フロントエンド：20261028.6

## インストール

### HACS（カスタムリポジトリ）

1. HACS を開き、右上のメニューから「カスタムリポジトリ」を選びます。
2. リポジトリに `https://github.com/myhomeisthinking-sketch/ha-switchbot_ir` を、種類に「Integration」を指定して追加します。
3. HACS で「SwitchBot IR」をダウンロードし、HAを再起動します。
4. 設定 → デバイスとサービス → 統合を追加 →「SwitchBot IR」を選びます。
5. サイドバーに「SwitchBot IR」（管理者のみ）が表示されます。

### 手動

1. `custom_components/switchbot_ir/` を、HAの `config/custom_components/` にコピーします。
2. HAを再起動します。
3. 設定 → デバイスとサービス → 統合を追加 →「SwitchBot IR」を選びます。
4. サイドバーに「SwitchBot IR」（管理者のみ）が表示されます。

## 使い方

1. **トークンとシークレットの設定**：「メーカーのクラウド情報の取り込み」の「設定」に入力します。保存前に、クラウドで有効かどうかを確認します。リセットしたときも、ここから入れ替えます（片方だけの変更もできます）。
2. **情報を取得**：「情報を取得」を押すと、赤外線リモコンの一覧を取得します。結果は保存され、再起動後も残ります。
3. **ボタンを登録**：リモコンを選び、**種別**と**ボタン名**を入力します。種別を変えても、画面の並びは同じです（リモコン → 種別 → ボタン名 → テスト送信 → エンティティID → アクション名称 → アイコン）。
   - **カスタムボタン**：ボタン名に、SwitchBotアプリで学習させたボタンの名前を、そのまま入力します（DIY・Othersタイプの既定）。
   - **標準コマンド**：ボタン名に、`turnOn`・`turnOff`・`setAll` などの標準コマンド名を入力します。パラメータ欄が表示されます（エアコンの `setAll` は `26,2,3,on` の形式）。ボタン名の下の「こちら」から、リモコンの種類ごとの**標準コマンド一覧**を開けます。「使う」を押すと、コマンド名がボタン名の欄に、パラメータの例があればパラメータ欄にも入力されます（出典：SwitchBot API 公式ドキュメント）。
   - どちらの種別でも、ボタン名は `command` として送信され、アクション名称がボタンの表示名になります（標準コマンドのコマンド名は、表示名には使いません）。
   - 「テスト送信」で、実際に送信して確認できます。カスタムボタンのテスト送信に失敗しても、SwitchBotアプリで操作できるボタンなら、種別を標準コマンドに変更して試してください。
   - 続けて、`button.ir_sb_cloud_` の後ろのID、アクション名称（カスタムボタンでは、ボタン名を入力すると「リモコン名 ボタン名」が自動で入力されます）、アイコン（任意）を入力して追加します。
4. **登録済みのボタン**：リモコンごとに並びます。見出しの「エリアを設定」で、そのリモコンのエリアを設定できます。送信 / 編集（名称・アイコン・リモコン・種別・ボタン名・パラメータの変更） / 削除ができます。削除するときは、そのボタンを参照している設定を表示し、ボタンのエンティティも、あわせて削除します。

同じボタンを、すでに登録している場合は、追加できません。

## ダッシュボード用カード

パネルの一覧は、リモコンごとにまとまっています。見出しの「カードを生成」を押すと、そのリモコンのボタンを並べた、ダッシュボード用カードのYAMLを作ります。垂直スタックの中に、リモコン名をタイトルにしたエンティティカードを置き、ボタンをエンティティとして並べます。

```yaml
type: vertical-stack
cards:
  - type: entities
    title: サウンドバー
    entities:
      - entity: button.ir_sb_cloud_soundbar_power
        name:
          type: entity
```

1. 「カードを生成」を押します。
2. 「コピー」を押します。
3. ダッシュボードの編集 →「カードを追加」→「手動」に、貼り付けます。

- ボタンは登録順に並びます。並びを変えるときは、YAMLの順序を入れ替えてください。
- ボタンの表示名は、`name:` の `type: entity` により、エンティティの名前になります（HAの画面で変更すると、カードにも反映されます）。カードだけ別の名前にしたいときは、`name:` を文字列に書き換えてください。
- 行の右端のボタンを押すと、`button.press` を実行します。

## ボタンとして使う

登録したボタンは、ダッシュボードに置いたり、automation や script から押したりできます。

```yaml
- action: button.press
  target:
    entity_id: button.ir_sb_cloud_tv_power
```

- エンティティIDは、登録時に指定したものになります。後から変更するときは、HAの「設定 → デバイスとサービス → エンティティ」で行ってください（登録内容は内部の識別子で管理しているため、影響しません）。
- エリアは、リモコン（HAのデバイス）に設定します。そのリモコンのボタンは、すべて同じエリアになります。ボタンごとのエリアは持ちません（ボタンごとに設定すると、HAのエンティティ一覧で、同じリモコンのボタンが別のグループに分かれるため）。
- `button.press` は、値を渡せません。実行のたびにパラメータを変える場合（エアコンの温度など）は、`switchbot_ir.send` サービスを直接呼んでください。
- 複数の操作を続けて行う場合は、script や automation の中で `button.press` を順に呼びます。

## エンティティIDの接頭句

ボタンのエンティティIDは、`button.ir_sb_cloud_` で始まります（パネルでは、続きのIDを入力します）。

## HAの画面での変更の扱い

登録内容は、統合の保存領域（台帳）が持ち、HAのデバイス・エンティティは、その内容から作られます。台帳とHAの表示がずれないよう、次のように扱います。

- **HAの画面で、リモコン名（デバイス名）・ボタン名・アイコンを変更した場合**：HAでの変更を正として、自動で台帳へ取り込みます（数秒以内）。HAが停止している間の変更も、起動時に取り込みます。取り込んだ内容は、HAのログ（情報レベル）に残ります。
- **リモコン名について**：名前の元は、クラウドの名前です。HAの画面で名前を付けると、その名前を台帳に保存して優先します（「情報を取得」を押しても、戻りません）。HAの画面で名前の欄を空にすると、クラウドの名前に戻ります。
- **パネルで、ボタン名・アイコンを変更した場合**：HA側で上書きされていた値を外し、パネルの値に揃えます。
- **取り込めない変更（使えないアイコン形式など）**：取り込まず、パネルに警告を表示します。HAで名前・アイコンの欄を空にして保存すると、パネルの値に戻ります。
- **HAの画面で、ボタンのエンティティを削除した場合**：台帳に登録内容が残っているので、数秒後に再作成します（エンティティIDは、初期値に戻ります）。
- **台帳にないのに、HAに残っているボタン**：自動では消さず、パネルの一覧の上に表示します。不要なものは、パネルから削除できます。
- **HAの画面で、ボタンのエンティティを無効化した場合**：パネルに「HAで無効化中」と表示し、パネルからの送信もできなくなります。
- エンティティIDの変更は、取り込みの対象外です。パネルは、現在のIDを表示します。
- エリアは、HAのデバイスの現在値を、そのまま表示します。
- パネルは、開いたときに、その時点の最新の状態を読み込んで表示します。

## サービス

- `switchbot_ir.send`（`device_id`、`command`、`command_type`、`parameter`）：指定した赤外線リモコンのボタン（コマンド）を送信します。`command_type` は、`customize`（カスタムボタン）または `command`（標準コマンド）です。

## 注意

- SwitchBot API v1.1 の署名認証（トークン・時刻・nonce を、シークレットで HMAC-SHA256 により署名）を使って通信します。
- APIの呼び出しは、1日10,000回までです。パネルには、この統合による当日の呼び出し回数を表示します（他のアプリやスクリプトによる呼び出しは含みません）。認証エラー（401）は、上限を超えた場合にも返されます。
- APIがエラーを返したときは、ステータスコードとメッセージをパネルに表示し、151・152・160・161・171・190 については、対処のヒントも表示します。
- 赤外線リモコンの状態は取得できないため、送信が成功しても、機器が実際に動作したかどうかはAPIでは分かりません。
- トークン・シークレット・取得した一覧・登録内容は、統合の保存領域（`.storage/switchbot_ir`）に保存されます。
- 削除時の参照検索は、automations.yaml / scenes.yaml / scripts.yaml / configuration.yaml / ダッシュボード（Lovelace）の保存データが対象です。ダッシュボードのカードなど、検出できない場所もあります。

## セキュリティ

- パネルとAPIは、管理者のみが使えます（サーバー側でも、管理者かどうかを確認します）。
- トークンとシークレットは、`.storage/switchbot_ir` に、所有者だけが読める権限で保存されます。HAのバックアップにも含まれるので、バックアップは、秘匿情報として扱ってください。トークンとシークレットを、画面・ログ・APIの応答に出すことはありません。
- クラウドとの通信は、証明書を検証するHTTPSです。トークン・シークレットの形式（空白・改行を含まない、8〜512文字の半角）を検証し、ヘッダーに入れる値も、検査してから送ります。
- クラウドから受け取った名称などは、制御文字を除き、長さを制限して保存し、画面に表示する値は、すべてエスケープします。
- サービス（`switchbot_ir.send`）は、HAの権限の仕組みに従い、管理者以外のユーザーからも呼び出せます。

## ライセンス

MIT License です。詳細は、[LICENSE](LICENSE) を参照してください。

同梱のアイコン・ロゴ画像（`custom_components/.../brand/`）には、SwitchBot の商標が含まれます。これらの画像は、MITライセンスの対象外です。

## 免責事項

本プロジェクトは、SwitchBot の提供元とは無関係の、非公式なものです。「SwitchBot」は、その提供元の商標です。

---

# English

This custom integration uses the **SwitchBot Cloud API** to register and manage buttons for **infrared (IR) remotes** configured on SwitchBot Hubs as **button entities** in Home Assistant. Only IR remotes are supported.

It operates independently of Home Assistant's built-in `switchbot_cloud` integration.

## Features

- Retrieves the list of IR remotes registered in the SwitchBot app and registers their buttons as `button.ir_sb_cloud_...` entities.
- Supports both buttons learned through the SwitchBot app (custom buttons) and standard commands (such as `turnOn`).
- Includes a built-in reference listing standard commands by remote type.
- Provides a dedicated sidebar panel (administrators only) for adding, editing, and deleting buttons.
- Communicates with the cloud only when **Fetch Information** is pressed.
- Displays a list of configurations that reference a button before deleting it.
- Groups buttons by remote and displays them in the panel accordingly.
- Generates YAML for dashboard cards for each remote.
- Allows you to assign an area to each remote. All buttons belonging to that remote share the same area.
- Automatically imports names and icons changed through the Home Assistant interface into the panel. See **Changes Made Through the Home Assistant Interface** below.

## Requirements

- SwitchBot token and secret (in the SwitchBot app: Profile → Settings → tap App Version 10 times → Developer Options).
- An IR remote must be registered on a SwitchBot Hub.
- Internet connection (uses the cloud API).

## Tested Environment

- Installation method: Home Assistant OS
- Home Assistant Core: 2026.11.2
- Supervisor: 2026.11.0
- Operating System: 18.4
- Frontend: 20261028.6

## Installation

### HACS (Custom Repository)

1. Open HACS and select **Custom repositories** from the menu in the upper-right corner.
2. Add `https://github.com/myhomeisthinking-sketch/ha-switchbot_ir` as a repository and select **Integration** as the category.
3. Download **SwitchBot IR** through HACS and restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration** and select **SwitchBot IR**.
5. **SwitchBot IR** will appear in the sidebar (administrators only).

### Manual Installation

1. Copy `custom_components/switchbot_ir/` into `config/custom_components/` in your Home Assistant configuration directory.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and select **SwitchBot IR**.
4. **SwitchBot IR** will appear in the sidebar (administrators only).

## Usage

1. **Set Token and Secret**: Enter your token and secret under **Settings** in the **Import Manufacturer Cloud Information** section. Both credentials are validated against the cloud before being saved. You can replace them here after resetting them, and you can also update either one independently.
2. **Fetch Information**: Press **Fetch Information** to retrieve the list of IR remotes. The results are saved and persist across restarts.
3. **Register Buttons**: Select a remote, then enter the **Type** and **Button Name**. The order of the fields remains the same regardless of the selected type: Remote → Type → Button Name → Test Send → Entity ID → Action Name → Icon.
   - **Custom Buttons**: Enter the button name exactly as it appears in the SwitchBot app for the learned button. This is the default for DIY and Others remote types.
   - **Standard Commands**: Enter a standard command name such as `turnOn`, `turnOff`, or `setAll` in the Button Name field. A parameter field will appear. For an air conditioner, `setAll` uses the format `26,2,3,on`. Select **here** below the Button Name field to open the **standard command list** for each remote type. Press **Use** to populate the command name in the Button Name field and, when an example parameter is available, populate the parameter field as well. Source: the official SwitchBot API documentation.
   - For both types, the button name is sent as `command`, while the Action Name is used as the button's display name. Standard command names are not used as display names.
   - Use **Test Send** to send the command and verify that it works. If a custom button test fails, but the button works in the SwitchBot app, try changing the type to Standard Command.
   - Finally, enter an ID after `button.ir_sb_cloud_`, an Action Name, and an optional Icon. For custom buttons, entering the button name automatically fills in the Action Name with `Remote Name Button Name`.
4. **Manage Registered Buttons**: Buttons are grouped by remote. Select **Set Area** in a remote heading to assign an area to that remote. You can send signals, edit buttons (change the name, icon, remote, type, button name, or parameter), and delete buttons. Before deletion, the integration displays a list of configurations referencing the button and also removes the corresponding button entity.

A button that has already been registered cannot be added again.

## Dashboard Cards

The panel displays buttons grouped by remote. Press **Generate Card** in a remote heading to generate YAML for a dashboard card containing that remote's buttons. The generated YAML places an Entities card, titled with the remote name, inside a vertical stack, with each button listed as an entity.

```yaml
type: vertical-stack
cards:
  - type: entities
    title: Soundbar
    entities:
      - entity: button.ir_sb_cloud_soundbar_power
        name:
          type: entity
```

1. Press **Generate Card**.
2. Press **Copy**.
3. Open the dashboard editor, select **Add Card → Manual**, and paste the YAML.

- Buttons are listed in registration order. To change their order, rearrange the YAML entries.
- The displayed button name is taken from the entity name by using `type: entity` under `name:`. Changes made through the Home Assistant interface are also reflected in the card. To use a different name only in the card, replace `name:` with a string.
- Pressing the button at the right end of a row executes `button.press`.

## Using Buttons

Registered buttons can be added to dashboards or pressed from automations and scripts.

```yaml
- action: button.press
  target:
    entity_id: button.ir_sb_cloud_tv_power
```

- The entity ID is the one specified during registration. To change it later, use **Settings → Devices & Services → Entities** in Home Assistant. This does not affect the integration's internal management, as registered items are identified using internal identifiers.
- Areas are assigned to remotes (Home Assistant devices). All buttons belonging to a remote share the same area. Individual buttons do not have separate area assignments. This avoids splitting buttons belonging to the same remote into different groups in the Home Assistant entity list.
- `button.press` does not accept parameters. If you need to change parameters each time you run a command (for example, an air conditioner's temperature), call the `switchbot_ir.send` service directly.
- To perform multiple operations in sequence, call `button.press` for each button in a script or automation.

## Entity ID Prefix

Button entity IDs start with `button.ir_sb_cloud_`. When registering a button through the panel, enter only the ID suffix.

## Changes Made Through the Home Assistant Interface

The integration's storage area (the registry) holds the registered configurations. Home Assistant devices and entities are created from those configurations. To keep the registry and the Home Assistant interface in sync, changes are handled as follows:

- **When a remote name (device name), button name, or icon is changed through the Home Assistant interface**: The change made in Home Assistant takes precedence and is automatically imported into the registry (within a few seconds). Changes made while Home Assistant is stopped are also imported at startup. Imported changes are recorded in the Home Assistant log at the INFO level.
- **Remote names**: The original name comes from the cloud. When you set a name through the Home Assistant interface, that name is saved in the registry and takes precedence. Pressing **Fetch Information** does not revert it. Clearing the name field in the Home Assistant interface restores the cloud-provided name.
- **When a button name or icon is changed through the panel**: Any value previously overridden through Home Assistant is cleared, and the button is synchronized with the value set in the panel.
- **Changes that cannot be imported (such as unsupported icon formats)**: These are not imported, and a warning is displayed in the panel. If you clear the name or icon field in Home Assistant and save, the value reverts to the one stored in the panel.
- **When a button entity is deleted through the Home Assistant interface**: Its configuration remains in the registry, so the entity is recreated after a few seconds. Its entity ID is reset to the initial value.
- **Buttons that remain in Home Assistant but are no longer in the registry**: These are not automatically deleted and are displayed above the panel's main list. You can remove unwanted buttons through the panel.
- **When a button entity is disabled through the Home Assistant interface**: The panel displays **Disabled in HA**, and the button cannot be used to send signals from the panel.
- Entity ID changes are not imported. The panel displays the current entity ID.
- The panel displays the current area assigned to the Home Assistant device.
- Each time the panel is opened, it loads and displays the latest available state.

## Services

- `switchbot_ir.send` (`device_id`, `command`, `command_type`, `parameter`): Sends a command to an IR remote button. `command_type` is either `customize` (custom button) or `command` (standard command).

## Notes

- Communication uses SwitchBot API v1.1 signature authentication. The signature is generated using HMAC-SHA256 with the secret and the token, timestamp, and nonce.
- The API allows up to 10,000 calls per day. The panel displays the number of calls made by this integration on the current day (calls made by other apps or scripts are not included). An authentication error (401) may also be returned when the daily limit is exceeded.
- When the API returns an error, the panel displays the status code and message. For error codes 151, 152, 160, 161, 171, and 190, it also displays troubleshooting hints.
- The state of an IR remote cannot be retrieved. Therefore, even if a command is sent successfully, the API cannot confirm whether the actual device operated as expected.
- The token, secret, fetched remote list, and registered configurations are stored in the integration's storage directory (`.storage/switchbot_ir`).
- Reference checks performed before deletion cover `automations.yaml`, `scenes.yaml`, `scripts.yaml`, `configuration.yaml`, and saved dashboard (Lovelace) data. Some references, such as those in dashboard cards, may not be detected.

## Security

- The panel and its API are accessible to administrators only. Administrator privileges are also verified on the server side.
- The token and secret are stored in `.storage/switchbot_ir` with permissions that allow only their owner to read them. They are also included in Home Assistant backups, so backups should be treated as confidential. Neither credential is exposed in the UI, logs, or API responses.
- Communication with the cloud uses HTTPS with certificate verification. The token and secret formats (8–512 ASCII characters, without spaces or line breaks) are validated, and values are checked before being included in request headers.
- Names and other data received from the cloud have control characters removed and their lengths restricted before storage. All values displayed in the UI are properly escaped.
- The service (`switchbot_ir.send`) follows Home Assistant's permission system and can also be called by non-administrator users.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

The bundled icon and logo images (`custom_components/.../brand/`) contain SwitchBot trademarks. These images are not covered by the MIT License.

## Disclaimer

This is an unofficial project and is not affiliated with the provider of SwitchBot. "SwitchBot" is a trademark of its respective owner.