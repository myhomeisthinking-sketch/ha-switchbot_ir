# SwitchBot IR

[日本語](#日本語) | [English](#english)

## 日本語

SwitchBot の **クラウド API** を使い、ハブに登録した **赤外線リモコン** のボタンを、Home Assistant の **ボタンエンティティ**として登録・管理するカスタムインテグレーションです（赤外線リモコンのみが対象です）。

HA 標準の `switchbot_cloud` 統合とは別に動作します。

## 特長

- SwitchBot アプリで登録した赤外線リモコンの一覧を取得し、`button.ir_sb_cloud_...` として登録
- SwitchBot アプリで学習させたボタン（カスタムボタン）と、標準コマンド（`turnOn` など）の両方に対応
- 標準コマンドの一覧画面（リモコンの種類別）を内蔵
- サイドバーの専用パネル（管理者のみ）で、登録・編集・削除
- クラウドへの問い合わせは、「情報を取得」を押したときだけ
- 削除するとき、そのボタンを参照している設定を一覧表示
- ボタンはリモコンごとにまとまり、パネルの一覧もリモコンごとに表示
- ダッシュボード用のカード（YAML）をリモコンごとに生成
- エリアはリモコンごとに指定（そのリモコンのボタンはすべて同じエリア）
- HA の画面で変更した名前・アイコンは、自動でパネルへ取り込み（下の「HA の画面での変更の扱い」を参照）

## 前提

- SwitchBot のトークンとシークレット（SwitchBot アプリ: プロフィール → 設定 → アプリバージョンを 10 回タップ → 開発者向けオプション）
- SwitchBot ハブに赤外線リモコンが登録されていること
- インターネットへの接続（クラウド API を使います）

## 動作確認環境

- インストール方法: Home Assistant OS
- Home Assistant Core: 2026.11.2
- Supervisor: 2026.11.0
- Operating System: 18.4
- フロントエンド: 20261028.6

## インストール

### HACS（カスタムリポジトリ）

1. HACS を開き、右上のメニューから「カスタムリポジトリ」を選びます。
2. リポジトリに `https://github.com/myhomeisthinking-sketch/ha-switchbot_ir` を、種類に「Integration」を指定して追加します。
3. HACS で「SwitchBot IR」をダウンロードし、HA を再起動します。
4. 設定 → デバイスとサービス → 統合を追加 →「SwitchBot IR」を選びます。
5. サイドバーに「SwitchBot IR」（管理者のみ）が表示されます。

### 手動

1. `custom_components/switchbot_ir/` を、HA の `config/custom_components/` にコピーします。
2. HA を再起動します。
3. 設定 → デバイスとサービス → 統合を追加 →「SwitchBot IR」を選びます。
4. サイドバーに「SwitchBot IR」（管理者のみ）が表示されます。

## 使い方

1. **トークンとシークレットの設定**: 「メーカーのクラウド情報の取り込み」の「設定」に入力します。保存前に、クラウドで有効かどうかを確認します。リセットしたときも、ここから入れ替えます（片方だけの変更もできます）。
2. **情報を取得**: 「情報を取得」を押すと、赤外線リモコンの一覧を取得します。結果は保存され、再起動後も残ります。
3. **ボタンを登録**: リモコンを選び、**種別**と**ボタン名**を入力します。種別を変えても、画面の並びは同じです（リモコン → 種別 → ボタン名 → テスト送信 → エンティティ ID → アクション名称 → アイコン）。
   - **カスタムボタン**: ボタン名に、SwitchBot アプリで学習させたボタンの名前をそのまま入力します（DIY・Others タイプの既定）。
   - **標準コマンド**: ボタン名に、`turnOn`・`turnOff`・`setAll` などの標準コマンド名を入力します。パラメータ欄が表示されます（エアコンの `setAll` は `26,2,3,on` の形式）。ボタン名の下の「こちら」から、リモコンの種類ごとの**標準コマンド一覧**が開きます。「使う」を押すと、コマンド名がボタン名の欄に、パラメータの例があればパラメータの欄にも入力されます（出典: SwitchBot API 公式ドキュメント）。
   - どちらの種別でも、ボタン名は `command` として送信され、アクション名称がボタンの名称になります（標準コマンドのコマンド名を表示名には使いません）。
   - 「テスト送信」で実際に送って確認できます。カスタムボタンのテスト送信に失敗しても、SwitchBot アプリで操作できるボタンなら、種別を標準コマンドに変更して試してください。
   - 続けて、`button.ir_sb_cloud_` の後ろの ID、アクション名称（カスタムボタンでは、ボタン名を入力すると「リモコン名 ボタン名」が自動で入力されます）、アイコン（任意）を入力して追加します。
4. **登録済みのボタン**: リモコンごとに並びます。見出しの「エリアを設定」で、そのリモコンのエリアを設定できます。送信・編集（名称・アイコン・リモコン・種別・ボタン名・パラメータの変更）・削除ができます。削除するときは、そのボタンを参照している設定を表示し、ボタンのエンティティもあわせて削除します。

同じボタンをすでに登録している場合は、追加できません。

## ダッシュボード用カード

パネルの一覧は、リモコンごとにまとまっています。見出しの「カードを生成」を押すと、そのリモコンのボタンを並べたダッシュボード用カードの YAML を作ります。垂直スタックの中に、リモコン名をタイトルにしたエンティティカードを置き、ボタンはエンティティとして並べます。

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
3. ダッシュボードの編集 →「カードを追加」→「手動」に貼り付けます。

- ボタンは登録順に並びます。並びを変えるときは、YAML の順序を入れ替えてください。
- ボタンの表示名は、`name:` の `type: entity` によりエンティティの名前になります（HA の画面で変更すると、カードにも反映されます）。カードだけ別の名前にしたいときは、`name:` を文字列に書き換えてください。
- 行の右端のボタンを押すと、`button.press` を実行します。

## ボタンとして使う

登録したボタンは、ダッシュボードに置いたり、automation や script から押したりできます。

```yaml
- action: button.press
  target:
    entity_id: button.ir_sb_cloud_tv_power
```

- エンティティ ID は登録時に指定したものになります。後から変更するときは、HA の「設定 → デバイスとサービス → エンティティ」で行ってください（登録内容は内部の識別子で管理しているため、影響しません）。
- エリアはリモコン（HA のデバイス）に設定します。そのリモコンのボタンはすべて同じエリアになります。ボタンごとのエリアは持ちません（ボタンごとに設定すると、HA のエンティティ一覧で同じリモコンのボタンが別のグループに分かれるため）。
- `button.press` は値を渡せません。実行のたびにパラメータを変える場合（エアコンの温度など）は、`switchbot_ir.send` サービスを直接呼んでください。
- 複数の操作を続けて行う場合は、script や automation の中で `button.press` を順に呼びます。

## エンティティ ID の接頭句

ボタンのエンティティ ID は、`button.ir_sb_cloud_` で始まります（パネルでは、続きの ID を入力します）。

## HA の画面での変更の扱い

登録内容は統合の保存領域（台帳）が持ち、HA のデバイス・エンティティはその内容から作られます。台帳と HA の表示がずれないよう、次のように扱います。

- **HA の画面でリモコン名（デバイス名）・ボタン名・アイコンを変更した場合**: HA での変更を正として、自動で台帳へ取り込みます（数秒以内）。HA が停止している間の変更も、起動時に取り込みます。取り込んだ内容は HA のログ（情報レベル）に残ります。
- **リモコン名について**: 名前の元はクラウドの名前です。HA の画面で名前を付けると、その名前を台帳に保存して優先します（「情報を取得」を押しても戻りません）。HA の画面で名前の欄を空にすると、クラウドの名前に戻ります。
- **パネルでボタン名・アイコンを変更した場合**: HA 側で上書きされていた値を外し、パネルの値に揃えます。
- **取り込めない変更**（使えないアイコン形式など）: 取り込まず、パネルに警告を表示します。HA で名前・アイコンの欄を空にして保存すると、パネルの値に戻ります。
- **HA の画面でボタンのエンティティを削除した場合**: 台帳に登録内容が残っているので、数秒後に再作成します（エンティティ ID は初期値に戻ります）。
- **台帳にないのに HA に残っているボタン**: 自動では消さず、パネルの一覧の上に表示します。不要なものはパネルから削除できます。
- **HA の画面でボタンのエンティティを無効化した場合**: パネルに「HA で無効化中」と表示し、パネルからの送信もできなくなります。
- エンティティ ID の変更は取り込みの対象外です。パネルは現在の ID を表示します。
- エリアは HA のデバイスの現在値をそのまま表示します。
- パネルは開いたときに、その時点の最新の状態を読み込んで表示します。

## サービス

- `switchbot_ir.send`（`device_id`、`command`、`command_type`、`parameter`）: 赤外線リモコンのボタン（コマンド）を送信します。`command_type` は `customize`（カスタムボタン）または `command`（標準コマンド）です。

## 注意

- SwitchBot API v1.1 の署名認証（トークン・時刻・nonce を、シークレットで HMAC-SHA256）で通信します。
- 呼び出しは 1 日 10,000 回までです。パネルに、この統合の本日の呼び出し回数を表示します（他のアプリやスクリプトの分は含みません）。認証エラー（401）は、上限を超えたときにも返ります。
- API がエラーを返したときは、ステータスコードとメッセージをパネルに表示し、151・152・160・161・171・190 には対処のヒントも添えます。
- 赤外線リモコンの状態は取得できないため、送信が成功しても、機器が実際に動いたかどうかは API では分かりません。
- トークン・シークレット・取得した一覧・登録内容は、統合の保存領域（`.storage/switchbot_ir`）に保存されます。
- 削除時の参照検索は、automations.yaml / scenes.yaml / scripts.yaml / configuration.yaml / ダッシュボード（Lovelace）の保存データが対象です。ダッシュボードのカードなど、検出できない場所もあります。

## セキュリティ

- パネルと API は管理者のみが使えます（サーバー側でも管理者かどうかを確認します）。
- トークンとシークレットは `.storage/switchbot_ir` に、所有者だけが読める権限で保存されます。HA のバックアップにも含まれるので、バックアップは秘匿情報として扱ってください。トークンとシークレットを画面・ログ・API の応答に出すことはありません。
- クラウドとの通信は、証明書を検証する HTTPS です。トークン・シークレットの形式（空白・改行を含まない 8〜512 文字の半角）を検証し、ヘッダーに入れる値も検査してから送ります。
- クラウドから受け取った名称などは、制御文字を除き、長さを制限して保存し、画面に表示する値はすべてエスケープします。
- サービス（`switchbot_ir.send`）は HA の権限の仕組みに従い、管理者以外のユーザーからも呼び出せます。

## ライセンス

MIT License です。詳細は [LICENSE](LICENSE) を参照してください。

同梱のアイコン・ロゴ画像（`custom_components/.../brand/`）には、SwitchBot の商標が含まれます。これらの画像は MIT ライセンスの対象外です。

## 免責事項

本プロジェクトは、SwitchBot の提供元とは無関係の非公式なものです。「SwitchBot」は、その提供元の商標です。

---

## English

SwitchBot IR is a custom integration that uses the **SwitchBot Cloud API** to register and manage buttons from **infrared remote controls** registered with a SwitchBot Hub as **Home Assistant button entities**. Only infrared remote controls are supported.

It operates independently of the built-in HA `switchbot_cloud` integration.

## Features

- Retrieve the list of infrared remote controls registered in the SwitchBot app and register their buttons as `button.ir_sb_cloud_...` entities.
- Support both buttons learned through the SwitchBot app (custom buttons) and standard commands such as `turnOn`.
- Include a built-in list of standard commands organized by remote control type.
- Register, edit, and delete buttons through a dedicated sidebar panel (administrators only).
- Contact the cloud only when "Fetch Information" is selected.
- Display a list of configurations that reference a button before deleting it.
- Group buttons by remote control in both the panel and its lists.
- Generate dashboard card YAML for each remote control.
- Assign an area to each remote control; all buttons belonging to that remote control share the same area.
- Automatically import names and icons changed through the HA interface into the panel. See "Handling Changes Made Through the HA Interface" below.

## Requirements

- SwitchBot token and secret (SwitchBot app: Profile → Settings → tap App Version 10 times → Developer Options).
- An infrared remote control must be registered with a SwitchBot Hub.
- Internet access is required to use the Cloud API.

## Tested Environment

- Installation method: Home Assistant OS
- Home Assistant Core: 2026.11.2
- Supervisor: 2026.11.0
- Operating System: 18.4
- Frontend: 20261028.6

## Installation

### HACS (Custom Repository)

1. Open HACS and select "Custom repositories" from the menu in the upper-right corner.
2. Add `https://github.com/myhomeisthinking-sketch/ha-switchbot_ir` and select **Integration** as the category.
3. Download "SwitchBot IR" through HACS and restart Home Assistant.
4. Go to Settings → Devices & services → Add integration and select "SwitchBot IR".
5. "SwitchBot IR" will appear in the sidebar (administrators only).

### Manual

1. Copy `custom_components/switchbot_ir/` to `config/custom_components/` in your Home Assistant configuration directory.
2. Restart Home Assistant.
3. Go to Settings → Devices & services → Add integration and select "SwitchBot IR".
4. "SwitchBot IR" will appear in the sidebar (administrators only).

## Usage

1. **Configure the Token and Secret**: Enter them under "Settings" in the "Import Manufacturer Cloud Information" section. Their validity with the cloud is checked before saving. If you reset your credentials, replace them here. You can also update only one of the two values.
2. **Fetch Information**: Select "Fetch Information" to retrieve the list of infrared remote controls. The results are saved and remain available after a restart.
3. **Register a Button**: Select a remote control and enter the **Type** and **Button Name**. Changing the type does not change the order of the fields on the screen (Remote Control → Type → Button Name → Test Send → Entity ID → Action Name → Icon).
   - **Custom Buttons**: Enter the name of the button learned through the SwitchBot app exactly as it appears there. This is the default for DIY and Others types.
   - **Standard Commands**: Enter a standard command name such as `turnOn`, `turnOff`, or `setAll` in the Button Name field. A parameter field will appear (`setAll` for an air conditioner uses the format `26,2,3,on`). Select "here" below the Button Name field to open the **standard command list** for each remote control type. Selecting "Use" fills in the command name and, when an example parameter is available, the parameter field as well. (Source: official SwitchBot API documentation.)
   - For both types, the button name is sent as `command`, and the Action Name becomes the button's display name. The standard command name is not used as the display name.
   - Select "Test Send" to send the command and verify it. If a custom button test fails, but the button works through the SwitchBot app, try changing the type to a standard command.
   - Then enter an ID after the `button.ir_sb_cloud_` prefix, an Action Name, and an optional Icon. For custom buttons, entering the button name automatically fills in the Action Name as "Remote Control Name Button Name".
4. **Registered Buttons**: Buttons are grouped by remote control. Select "Set Area" in the heading to assign an area to that remote control. You can send, edit (change the name, icon, remote control, type, button name, or parameter), and delete buttons. Before deletion, the panel displays configurations that reference the button and also deletes its button entity.

A button that has already been registered cannot be added again.

## Dashboard Cards

The panel groups buttons by remote control. Select "Generate Card" in a remote control heading to generate dashboard card YAML containing that remote control's buttons. The generated YAML places an Entities card titled with the remote control name inside a vertical stack, with each button listed as an entity.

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

1. Select "Generate Card".
2. Select "Copy".
3. Open dashboard edit mode → "Add Card" → "Manual" and paste the YAML.

- Buttons appear in registration order. To change their order, rearrange the YAML.
- The displayed button name comes from the entity name through `name: type: entity`. Changes made through the HA interface are reflected in the card. To use a different name only in the card, replace `name:` with a string.
- Selecting the button at the right end of a row executes `button.press`.

## Using Buttons

Registered buttons can be added to dashboards or pressed from automations and scripts.

```yaml
- action: button.press
  target:
    entity_id: button.ir_sb_cloud_tv_power
```

- The entity ID is the one specified during registration. To change it later, use Settings → Devices & services → Entities in HA. This does not affect the integration because registrations are managed using internal identifiers.
- Areas are assigned to remote controls (HA devices). All buttons belonging to a remote control share the same area. Individual buttons do not have separate areas. Assigning areas per button would split buttons belonging to the same remote control into different groups in the HA entity list.
- `button.press` does not accept values. To change parameters each time a command is executed (such as an air conditioner's temperature), call the `switchbot_ir.send` service directly.
- To perform multiple operations in sequence, call `button.press` in order from a script or automation.

## Entity ID Prefix

Button entity IDs begin with `button.ir_sb_cloud_`. Enter the suffix after this prefix in the panel.

## Handling Changes Made Through the HA Interface

The integration's storage area (registry) holds the registrations, and HA devices and entities are created from that data. To keep the registry and HA display in sync, changes are handled as follows:

- **Remote control names (device names), button names, and icons changed through the HA interface**: Changes made in HA take precedence and are automatically imported into the registry within a few seconds. Changes made while HA is stopped are also imported at startup. Imported changes are recorded in the HA log at the info level.
- **Remote control names**: The original name comes from the cloud. When you assign a name through the HA interface, that name is saved in the registry and takes precedence. It remains in effect even after selecting "Fetch Information". Clearing the name field in HA restores the cloud name.
- **Button names and icons changed in the panel**: Any values overridden on the HA side are cleared, and the panel values are applied.
- **Changes that cannot be imported** (such as an unsupported icon format): The changes are not imported, and a warning is displayed in the panel. Clearing the name or icon field in HA and saving restores the panel value.
- **Button entities deleted through the HA interface**: Because the registration remains in the registry, the entity is recreated after a few seconds with its original entity ID.
- **Buttons remaining in HA but absent from the registry**: These are not deleted automatically and are displayed at the top of the panel list. Unneeded entities can be deleted from the panel.
- **Button entities disabled through the HA interface**: The panel displays "Disabled in HA", and the button cannot be sent from the panel.
- Entity ID changes are not imported. The panel displays the current entity ID.
- Areas are displayed using the current value from the HA device.
- The panel loads the latest state whenever it is opened.

## Services

- `switchbot_ir.send` (`device_id`, `command`, `command_type`, `parameter`): Sends an infrared remote control button (command). `command_type` is either `customize` (custom button) or `command` (standard command).

## Notes

- Communication uses SwitchBot API v1.1 signature authentication (token, timestamp, and nonce signed with the secret using HMAC-SHA256).
- The API allows up to 10,000 calls per day. The panel displays this integration's call count for the current day (calls made by other apps or scripts are not included). Authentication errors (401) can also be returned when the limit is exceeded.
- When the API returns an error, the panel displays the status code and message. For error codes 151, 152, 160, 161, 171, and 190, it also provides troubleshooting hints.
- The state of infrared remote controls cannot be retrieved. Therefore, even if a send operation succeeds, the API cannot determine whether the device actually responded.
- The token, secret, retrieved list, and registrations are stored in the integration's storage area (`.storage/switchbot_ir`).
- Reference searches during deletion cover `automations.yaml`, `scenes.yaml`, `scripts.yaml`, `configuration.yaml`, and saved dashboard (Lovelace) data. Some locations, such as dashboard cards, may not be detected.

## Security

- The panel and API are available to administrators only. Administrator status is also checked on the server side.
- The token and secret are stored in `.storage/switchbot_ir` with permissions that allow only their owner to read them. They are also included in HA backups, so backups must be treated as confidential. The token and secret are never exposed in the interface, logs, or API responses.
- Communication with the cloud uses HTTPS with certificate verification. The token and secret are validated to ensure they contain 8–512 ASCII characters with no spaces or line breaks. Values inserted into headers are also validated before being sent.
- Names and other values received from the cloud are stored after removing control characters and limiting their length. All values displayed in the interface are escaped.
- The `switchbot_ir.send` service follows HA's permission system and can also be called by non-administrator users.

## License

MIT License. See [LICENSE](LICENSE) for details.

The bundled icon and logo images (`custom_components/.../brand/`) contain SwitchBot trademarks. These images are excluded from the MIT License.

## Disclaimer

This is an unofficial project and is not affiliated with the provider of SwitchBot. "SwitchBot" is a trademark of its respective provider.