# niconico-festival-tools

投稿祭運営向けのニコニコ動画情報収集ツールです。

ニコニコ動画の公式スナップショット検索APIを利用し、指定したタグ・投稿期間の動画を取得します。その後、投稿者一覧（Excel）と照合し、対象作品のみをExcel形式で出力します。

## 想定用途

例えば、ボカコレなどの投稿祭において、

* 「ボカコレ2026冬ルーキー参加曲」
* 「ボカコレ2026冬TOP100ランキング参加曲」

などのタグが付いた動画のうち、運営が管理している投稿者一覧に含まれる作品だけを抽出し、一覧化できます。

---

## 主な機能

* ニコニコ動画公式スナップショット検索APIを利用
* 指定タグ（複数可）の動画を取得
* 投稿日時による絞り込み
* 投稿者一覧（Excel）による絞り込み
* 検索対象タグとの一致状況を出力
* Excel形式で一覧を出力
* 重複動画の自動除去

---

## ディレクトリ構成

```text
.
├── config/
│   └── config.yml
├── input/
│   └── users.xlsx
├── output/
│   └── result.xlsx
├── src/
│   ├── api/
│   ├── io/
│   ├── models/
│   ├── service/
│   └── main.py
├── requirements.txt
└── README.md
```

---

## 動作環境

* Python 3.11以上

---

## セットアップ

### 1. リポジトリをクローン

```bash
git clone https://github.com/GAKKI-D-Neb/niconico-festival-tools.git
cd niconico-festival-tools
```

### 2. 仮想環境を作成

#### macOS / Linux

```bash
python3.11 -m venv .venv
```

#### Windows

```powershell
python -m venv .venv
```

### 3. 仮想環境を有効化

#### macOS / Linux

```bash
source .venv/bin/activate
```

#### Windows

```powershell
.venv\Scripts\activate
```

### 4. 必要ライブラリをインストール

```bash
pip install -r requirements.txt
```

---

## 使用手順

### 1. 投稿者一覧を作成する

`input/users.xlsx` を作成し、対象となる投稿者のニコニコユーザーIDと投稿者名を入力します。

|   user_id | user_name |
| --------: | --------- |
| 139084096 | D-Neb     |
| 123456789 | Example   |

---

### 2. 検索条件を設定する

`config/config.yml` を編集します。

主な設定項目は以下のとおりです。

| 項目             | 内容            |
| -------------- | ------------- |
| `tags`         | 検索対象タグ（複数指定可） |
| `exclude_tags` | 除外タグ          |
| `start_date`   | 検索開始日         |
| `end_date`     | 検索終了日         |

例

```yaml
search:

  tags:
    - ボカコレ2026冬ルーキー参加曲
    - ボカコレ2026冬TOP100ランキング参加曲

  exclude_tags: []

  start_date: 2026-02-19
  end_date: 2026-02-23
```

---

### 3. プログラムを実行する

```bash
python -m src.main
```

---

### 4. 処理内容

プログラムは以下の流れで動作します。

1. 設定ファイルを読み込む
2. 投稿者一覧をExcelから取得
3. 指定タグ・投稿期間の動画を取得
4. 投稿者IDで絞り込み
5. 一致した検索タグを抽出
6. 重複動画を除去
7. Excelへ出力

---

### 5. 出力結果

処理が完了すると

```text
output/result.xlsx
```

が生成されます。

出力項目

| 項目              | 内容              |
| --------------- | --------------- |
| user_id         | 投稿者ID           |
| owner_name      | 投稿者名            |
| content_id      | 動画ID            |
| title           | 動画タイトル          |
| registered_at   | 投稿日             |
| matched_tags    | 検索対象タグのうち一致したタグ |
| tags            | 動画に付与されている全タグ   |
| view_counter    | 再生数             |
| comment_counter | コメント数           |
| mylist_counter  | マイリスト数          |
| like_counter    | いいね数            |
| duration        | 動画時間（秒）         |
| url             | 動画URL           |

URL列にはハイパーリンクが設定されているため、そのまま動画ページを開くことができます。

---

## 設定ファイル

設定は `config/config.yml` で管理します。

主な設定項目

| 項目                    | 内容              |
| --------------------- | --------------- |
| `api.endpoint`        | スナップショットAPIのURL |
| `api.limit`           | 1回の取得件数         |
| `search.tags`         | 検索対象タグ          |
| `search.exclude_tags` | 除外タグ            |
| `search.start_date`   | 検索開始日           |
| `search.end_date`     | 検索終了日           |
| `input.user_excel`    | 入力Excel         |
| `output.result_excel` | 出力Excel         |

---

## 使用API

本ツールでは、ニコニコ動画公式のスナップショット検索APIを利用しています。

https://site.nicovideo.jp/search-api-docs/snapshot/

---

## 留意事項

* 本ツールはニコニコ動画の公式スナップショット検索APIを利用しています。
  * スナップショットAPIのデータはリアルタイムでは更新されず、毎日5:00頃（日本時間）に更新されます。
  * そのため、投稿された動画はAPIの更新が行われるまで検索結果に含まれません。

* 投稿者一覧（`input/users.xlsx`）は利用者があらかじめ作成する必要があります。
  * ニコニコユーザーIDと投稿者名を手動で入力してください。
  * 投稿者一覧を自動生成する機能は本ツールには含まれていません。