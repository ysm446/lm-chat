# AGENTS.md

このファイルは、LM Chat で作業するエージェント向けのプロジェクトルールです。

## 基本方針

- このプロジェクト固有の説明、判断基準、運用ルールは日本語で書く。
- コード、コマンド、API 名、ファイルパス、識別子は既存の表記を優先し、無理に翻訳しない。
- 既存の実装方針を確認してから変更する。
- ユーザーの未コミット変更を勝手に戻さない。
- 変更は必要な範囲に留め、無関係な整形やリファクタリングを混ぜない。

## プロジェクト概要

ローカル LLM チャットアプリ。Electron + React/TypeScript フロントエンド、Python FastAPI バックエンド、llama-server（llama.cpp）で構成。すべてローカル完結。

## 作業開始時の確認

作業前に、まず以下を確認する。

1. `docs/plan/goals.md`
   - プロジェクトの目的、完成形、重視する価値を把握する。

2. `docs/plan/plan.md`
   - 実装方針、優先順位、今後の予定を把握する。

3. `docs/plan/progress.md`
   - 現在の進捗、完了済み作業、未完了作業、注意点を把握する。

今回の依頼が現在の計画や進捗のどこに関係するかを把握してから作業する。方針と矛盾しそうな場合は、実装前に確認する。

## UI 変更時のルール

- UI に触れる変更（`src/renderer/**` の CSS・コンポーネント、新規画面や部品の追加）を行うときは、**必ず `docs/design/style-guide.md` を読み、そのルールに従う**。アプリ全体でアートスタイルを一貫させるための唯一の基準。
- 色・フォントサイズ・余白・角丸・モーション・z-index は、スタイルガイドで定義された値とトークンから選ぶ。生の hex や新しい寸法をコンポーネント側で発明しない。
- 新しい部品を作る前に、スタイルガイドの「部品」節と既存の同種部品を探し、同じトークンと寸法を再利用する。
- hover / active / focus / disabled / loading / drag の状態を必ず設計する。
- スタイルガイドから外れる必要がある場合は、理由を作業報告に書く。恒久的なルールになるなら、先に `docs/design/style-guide.md` を更新してから実装する。
- 新しいデザイントークンが必要なときは、`src/renderer/styles.css` の `:root` に追加し、スタイルガイドのトークン表も更新する。
- スタイルガイドの「既知のズレ」に該当する箇所を触ったときは、その範囲だけ寄せてよい。無関係な箇所の一括整形はしない。

## 起動

```batch
start.bat
```

- FastAPI: `localhost:8000`（uvicorn `--reload` で自動再読み込み）
- Vite: `localhost:5173`
- Electron: Vite に接続して起動
- llama-server: **起動しない**。アプリからモデルを選択したときに起動する（`localhost:8080`）

バックエンドは `--reload` が有効なので、Python ファイルを保存すると自動反映される。フロントエンドも Vite HMR で自動反映。Electron 自体は再起動が必要。

## 重要なファイル

### バックエンド

| ファイル | 役割 |
|---|---|
| `backend/server.py` | FastAPI ルーター。全エンドポイントの定義 |
| `backend/models.py` | Pydantic モデル。リクエスト/レスポンス型 |
| `backend/store.py` | SQLite CRUD。セッション・ワークスペース・記憶 |
| `backend/llm_proxy.py` | llama-server への HTTP プロキシ。システムプロンプト適用・生成統計抽出 |
| `backend/llama_manager.py` | モデル切り替え・イジェクト・llama-server プロセス管理 |
| `backend/reasoning.py` | モデルごとの思考レベルをチャットテンプレートから判別 |
| `backend/gguf_metadata.py` | GGUF ヘッダーのメタデータ読み取り |
| `backend/paths.py` | 全データパス解決の単一窓口。ライブラリ側（`library_*`）と環境側（`app_*`）を分類。ライブラリ切り替えは `set_library_root()` |
| `backend/config_store.py` | ライブラリ側 `config.json` への作風・RAG 設定永続化（`temperature`, `completion_length`, `memory_*`, `document_*`）。**ハード設定は持たない** |
| `backend/runtime_store.py` | 環境側 `runtime.json` への推論ランタイム設定永続化（`ctx_size`, `n_gpu_layers`, `models_dir`）。マシン固有 |
| `backend/settings_store.py` | 環境側 `settings.json` への UI 設定永続化（`show_left`, `show_right`） |
| `backend/system_prompt_store.py` | `data/system_prompts.json` への保存済みシステムプロンプト管理 |
| `backend/memory/engine.py` | 記憶保存・検索のエントリポイント |
| `backend/memory/embedder.py` | `ruri-v3-310m` による埋め込み生成（初回に自動 DL） |
| `backend/memory/chunker.py` | Q&A ペアチャンキング |

### フロントエンド

| ファイル | 役割 |
|---|---|
| `src/renderer/api.ts` | バックエンド API クライアント関数 |
| `src/renderer/stores/chatStore.ts` | Zustand グローバルストア。すべての UI 状態 |
| `src/renderer/stores/reasoning.ts` | 使用中モデルの思考レベルの選択肢と現在値の解決 |
| `src/renderer/App.tsx` | ルートコンポーネント。グリッドレイアウト・サイドバー開閉状態 |
| `src/renderer/components/ModelBar.tsx` | 上部モデルバー。モデル選択・イジェクト・サイドバートグル |
| `src/renderer/components/ModelPickerModal.tsx` | モデル選択ダイアログ |
| `src/renderer/components/LibrarySwitcher.tsx` | サイドバー最上部のライブラリ（データルート）切り替え。切り替え時は `bootstrap()` で全状態リロード |
| `src/renderer/components/Sidebar.tsx` | 左サイドバー。ワークスペース＋セッションのツリー表示・ドラッグ並べ替え・ワークスペース間移動 |
| `src/renderer/components/ChatView.tsx` | メッセージ一覧。生成統計・メッセージアクションボタン |
| `src/renderer/components/MessageInput.tsx` | 入力エリア。画像添付・トークンリング・インライン補完・選択テキスト校正・送信 |
| `src/renderer/components/SettingsPanel.tsx` | 右サイドバー。システムプロンプト管理・コンテキスト長・GPU オフロード・Temperature・補完長スライダー |
| `src/renderer/styles.css` | 全スタイル（CSS 変数ベース、LM Studio 風ダークテーマ） |

### 設定・データ

| ファイル | 役割 |
|---|---|
| `data/lm_chat.db` | SQLite DB（自動生成）。**ライブラリ側** |
| `data/config.json` | 作風・RAG 設定（`temperature`・`completion_length`・`memory_*`・`document_*`）。**ライブラリ側** |
| `data/system_prompts.json` | 保存済みシステムプロンプト一覧とアクティブテキスト。**ライブラリ側** |
| `data/runtime.json` | 推論ランタイム設定（`ctx_size`・`n_gpu_layers`・`models_dir`）。マシン固有の**環境側** |
| `data/settings.json` | UI 設定（`show_left`・`show_right` サイドバー開閉状態）。**環境側** |
| `data/llama_paths.json` | llama-server の実行ファイルパス（start.bat が書き込み）。モデルパスはアプリからの切り替え時に更新。マシン固有の**環境側** |
| `start.bat` | 全プロセスの一括起動スクリプト |

`data/*.json`（llama_paths.json, config.json, runtime.json, settings.json, system_prompts.json）はすべて `.gitignore` 対象。

パス解決はすべて `backend/paths.py` 経由。ライブラリ側（DB・assets・config.json・system_prompts.json）と環境側（settings.json・runtime.json・llama_paths.json）を分類しており、ライブラリ切り替え時は `paths.set_library_root()` でライブラリ側だけを差し替える。現状はライブラリ側・環境側とも `data/` 同居。

## DB スキーマ（messages テーブル）

```sql
id TEXT, session_id TEXT, role TEXT, content TEXT,
image_data TEXT,           -- 画像（base64 data URL）
created_at TEXT,
position REAL,             -- 表示順序（中間挿入時は前後の中間値を割り当てる）
completion_tokens INTEGER, -- 生成トークン数（アシスタントのみ）
tokens_per_second REAL,    -- 生成速度
elapsed_seconds REAL,      -- 生成時間（秒）
finish_reason TEXT         -- 停止理由（"stop", "length", "user_stopped" 等）
```

新カラムは `_init_db()` 内の `ALTER TABLE` で既存 DB に自動マイグレーションされる。

### スキーマ移行の2層構造

- **冪等 init**（`_init_db`）: 列/テーブル/インデックスの追加を `CREATE IF NOT EXISTS` / `ALTER ADD COLUMN`（try/except）で毎回適用。前方追加専用。
- **`user_version` 移行**（`_run_migrations`）: 冪等 init のあとに走る。**データ変換を伴う移行だけ**を扱う（列削除・値の作り替え・再埋め込み等）。`store_base.SCHEMA_VERSION` が期待版で、DB の `PRAGMA user_version` が古ければ版 N→N+1 の関数（`_MIGRATIONS`）を昇順適用して版を上げる。新しすぎる DB（`user_version > SCHEMA_VERSION`）は `RuntimeError` で開くのを拒否。ライブラリ切り替え時も DB を開いた瞬間に走るため、久しぶりに開いた古いライブラリが自動で追いつく。データ変換が必要になったら `SCHEMA_VERSION` を +1 しその版の移行関数を `_MIGRATIONS` に登録する。

## アーキテクチャ上の注意点

### システムプロンプト
- `backend/system_prompt_store.py` が `data/system_prompts.json` に保存済みプロンプト一覧とアクティブテキストを管理
- `SettingsPanel.tsx` で編集・保存・削除 UI を提供（インライン命名、ドロップダウン選択）
- アクティブテキストは `chatStore.systemPromptText` に保持し、`streamChatMessage` / `streamTempChatMessage` 呼び出し時に渡す
- バックエンド `llm_proxy._build_messages()` が受け取った `system_prompt` 引数を使用（空の場合はデフォルト `SYSTEM_PROMPT` 定数にフォールバック）
- トークン数は `POST /tokenize` で取得（debounce 500ms）

### 一時チャット
- `tempChatMode` フラグが ON のとき、`sendTempMessage` がメッセージを DB に書き込まず Zustand の `tempMessages` にのみ保持
- バックエンドは `/chat/temp/stream` エンドポイントで処理（`stream_temp_chat()` in `llm_proxy.py`）
- `ChatView.tsx` は `tempChatMode` のとき `tempMessages` を表示し、ブランチ/編集/削除ボタンを非表示にする
- 一時チャットモードを終了すると `tempMessages` がリセットされる

### 記憶システム
- 記憶はワークスペース単位でスコープ。`workspace_id` でフィルタ必須
- **記憶ボタン（`memory_enabled`）は「過去の記憶を参照するか」を制御するのみ。保存は常に行われる**
- 記憶検索では**現在開いているセッション自身の記憶は除外**し、重複した文脈注入を避ける
- 埋め込み次元は `ruri-v3-310m` に合わせて **768 次元**（`memory_vec` テーブル）
- FTS5 の MATCH クエリはユーザー入力を `'"' + query.replace('"', ' ') + '"'` でサニタイズ
- FTS5 キーワード検索は `memory_chunks` と JOIN して workspace フィルタを1クエリで完結させる
- 埋め込みは Ruri v3 の非対称プレフィックスを使用: 検索側は `embed_query()`（`検索クエリ: `）、インデックス側は `embed_document()`（`検索文書: `）。記憶・文書 RAG とも保存時は document、検索時は query を使う
- 内部の `_embed()` に `@lru_cache(maxsize=512)` が適用されており、同じテキストの再推論をスキップする。戻り値は `tuple[float, ...]`
- サーバー起動時にバックグラウンドスレッドで `warmup_embedder()` を呼び出し、初回リクエストの遅延を解消する
- DB スキーマ変更時も `data/lm_chat.db` は削除しない。会話・原稿・記憶がすべて入っているため、「スキーマ移行の2層構造」に従って移行処理を追加する

### モデルフォルダ（GGUF の探索先）

- GGUF の探索先は環境側 `runtime.json` の `models_dir`。空文字なら既定の `<repo>/models`（マシン固有なのでライブラリ切り替えでは不変）
- 解決は `paths.models_dir()` / `paths.default_models_dir()` に集約。`routes/models.py` は毎リクエスト解決するので設定変更が即反映される
- 設定は `PATCH /config` の `models_dir` で保存。存在しないフォルダは 400、空文字を渡すと既定へ戻す。保存時に絶対パスへ正規化する
- UI は設定ウインドウの **Model** セクション。フォルダ変更後は `/models/dir` と `/models/local` を再取得して `availableModels` を更新する
- ロード済みモデルのパス（`llama_paths.json` の `active_model_path`）は絶対パスなので、フォルダを変えても実行中のモデルには影響しない
- 埋め込みモデルのキャッシュ（`models/embeddings`）はこの設定とは無関係で、常に `<repo>/models/embeddings`

### llama-server との通信
- `llm_proxy.py` で `chat_template_kwargs: {"enable_thinking": bool}` と `thinking: {"type": "disabled"}` を制御
- 思考レベル（`reasoning_effort`）は `backend/reasoning.py` が GGUF 内蔵テンプレートを試しにレンダリングして判別する（モデル名の対応表は持たない）。結果は `/models/local` の `reasoning`。選択はモデルごとに `settings.json` の `reasoning_by_model` へ保存し、フロントは `stores/reasoning.ts` で解決する
- Muse-Glimmer のように `enable_thinking` を見ず常に思考するモデルもある（`can_disable_thinking: false`）。思考オフの要求は `llm_proxy._apply_thinking()` が最も弱いレベル（low）に置き換え、`max_tokens` に思考ぶんを上乗せする。タイトル生成・補完・校正・画像要約も同じ経路。UI は「オフ (low)」と表示する
- ストリーミングは SSE（`/chat/send/stream`）、非ストリーミングは `/chat/send`
- ストリーミング最終フレームの `timings.predicted_n`・`timings.predicted_per_second`・`timings.predicted_ms`・`choices[0].finish_reason` から生成統計を抽出
- `llama_manager.py` のモデル切り替えは、記録済み PID のプロセスだけを終了する（Windows では `taskkill /F /T /PID`）。他アプリの llama-server は止めない
- mmproj（マルチモーダルプロジェクタ）はモデルと同ディレクトリの `*.gguf` ファイルを自動検出

### インライン補完（オートコンプリート）
- `autocompleteEnabled`（chatStore）が ON のとき、入力テキスト（カーソル前）を 700ms デバウンスで `POST /autocomplete` に送信
- 補完案はゴーストテキスト（薄色）としてテキストエリア上にオーバーレイ表示（`.composer-ghost-layer`）
- Tab で確定（カーソル位置に挿入）、Esc でキャンセル
- テキストが選択されている間は補完を無効化し、代わりに校正モードに入る
- 補完長は `completion_length`（config）で制御（デフォルト 80 トークン）

### 選択テキスト校正
- テキストを範囲選択すると 700ms デバウンスで `POST /correct` に選択テキストを送信
- 校正案はテキストエリアの上に `position: fixed` のポップアップとして表示（紫系ボーダー）
- Tab で選択範囲を校正案に置換（`document.execCommand('insertText')` でネイティブ undo スタックに記録）、Ctrl+Z で元に戻せる
- Esc でキャンセル。校正結果が元テキストと同じ場合はポップアップを表示しない
- `llm_proxy.correct()` は誤字・脱字・文法ミスのみ修正し、内容・表現は変えない指示を持つ

### セッションのワークスペース間移動
- セッションのドラッグハンドルを別ワークスペースのヘッダー行や、そのワークスペース内のセッション行にドロップすると移動できる
- バックエンド `store.move_session()` が `sessions.workspace_id` と `memory_chunks.workspace_id` を同時に更新する（記憶も移動先ワークスペースに帰属が変わる）
- フロントエンドは移動後、移動先ワークスペースのセッション一覧を再取得して状態を更新し、そのセッションにフォーカスを移す
- 同一ワークスペース内でのドラッグは従来通り並べ替えになる（別ワークスペースかどうかは `session.workspace_id` で判定）

### 文書 RAG
- ワークスペース単位で txt / md / json ファイルを取り込める（`POST /documents`）
- `backend/documents/chunker.py` がファイル形式別にチャンク分割（md は見出し優先、json はトップレベルキー/配列単位）
- チャンクは `document_chunks` テーブルに保存し、FTS5（`document_fts`）とベクトル検索（`document_vec`）を両方持つ
- チャット送信時に `build_document_context()` → `combine_contexts()` でワークスペース資料 3 チャンク・会話メモリ 5 チャンクを結合し、デフォルトは資料 2000 文字・記憶 1500 文字の個別上限で補助コンテキストを組み立てる
- サイドバーの各ワークスペース配下に **Documents** セクション（折りたたみ式）を表示
- 資料行をクリックすると `App.tsx` の `currentDocumentId` が更新され、中央エリアに `DocumentEditor` を表示
- `DocumentEditor` は内容を直接編集でき、保存時に再インデックスをバックグラウンド実行する
- `data/assets/documents/{workspace_id}/` にファイル本体を保存

### チャット内検索（Ctrl+F）
- `ChatView.tsx` 内の検索バー（`.chat-search-bar`）で Ctrl+F トグル
- カスタム rehype プラグイン（`makeHighlightPlugin`）が HAST ツリーを走査し、ReactMarkdown レンダリング済みテキストにもインラインハイライトを適用
- 現在のマッチは `.search-highlight.current`（オレンジ系）、その他は `.search-highlight`（黄色系）
- n/N キーまたはボタンで前後のマッチへ移動

### 横断検索（サイドバー検索）
- サイドバー検索は「セッションのタイトルフィルタ（即時）」＋「本文の横断ハイブリッド検索（2文字以上・debounce 300ms）」の2層
- バックエンド `store_search.py` の `search_messages()` が **キーワード（`message_fts`）＋意味（`memory_vec` 流用＝新規ベクトル化なし）を RRF で統合**し、セッション単位に集約して返す
- `message_fts` は `messages` へのトリガ（`messages_fts_ai/ad/au`）で自動同期する standalone FTS5（id UNINDEXED + content, trigram）。既存メッセージは `_init_db` でバックフィル
- 意味検索は記憶ベクトル（会話 Q&A ペアの埋め込み）を流用するため粒度はセッション単位。原文メッセージ単位の正確なジャンプが要るなら将来 `message_vec` を新設する（保留）
- フロントは `Sidebar.tsx` の本文検索結果ブロック（`.sidebar-content-search`）。ヒットクリックで該当ワークスペース＋セッションへジャンプ（`jumpToHit`）

### フロントエンドの状態管理
- すべての状態は `chatStore.ts`（Zustand）に集約
- `sendMessage` がストリーミング・記憶保存・セッション更新・タイトル自動生成を担う
- ユーザーが生成を中断した場合（`AbortError`）、部分テキストを `finish_reason: "user_stopped"` + 経過時間・トークン統計付きで DB に保存し、`getSession` で再取得してメッセージ ID を正規化する
- `activeModelPath` が空のときは `MessageInput` のテキストエリア・送信ボタン・画像添付ボタンを無効化する
- モデル切り替えは `applyModelSwitch` が `/llama/switch-model` → ポーリング → 完了を管理
- 左右サイドバーの開閉状態は `App.tsx` の `showLeft`/`showRight` で管理し、初期値は `/settings` API から取得。変更時は即時 PATCH 保存

### レイアウト構造
```
app-frame (flex column)
├── ModelBar (height: 40px, 固定)
└── app-shell (grid: [左幅]px 1px 1fr 1px [右幅]px)
    ├── left-pane (Sidebar)
    ├── resize-handle
    ├── center-pane (ChatView + MessageInput)
    ├── resize-handle
    └── right-pane (SettingsPanel)
```
サイドバーを隠す場合はカラム幅を `0px` にして `overflow: hidden` で制御（`display: none` はグリッドアイテム数が変わるため使用しない）。

### SSE ストリーミングのイベント形式
```
data: {"type": "token", "content": "..."}  ← トークン
data: {"type": "done", "session": {...}}   ← 完了（セッション全体を返す）
data: {"type": "error", "detail": "..."}  ← エラー
```

## API エンドポイント一覧

```
GET  /health
GET  /v1/models
GET  /models/local               ← モデルフォルダ内の GGUF 一覧（再帰）
GET  /models/dir                 ← GGUF 探索先の実効パス・設定値・既定値・存在有無

GET  /workspaces
POST /workspaces
PATCH /workspaces/{id}
DELETE /workspaces/{id}
POST /workspaces/reorder

GET  /history/sessions?workspace_id=
POST /history/sessions
GET  /history/sessions/{id}
PATCH /history/sessions/{id}
DELETE /history/sessions/{id}
POST /history/sessions/{id}/messages
GET  /history/sessions/{id}/token_count
POST /history/sessions/{id}/branch        ← 指定メッセージまでのセッションを複製
POST /history/sessions/{id}/move          ← セッションを別ワークスペースへ移動
POST /history/sessions/{id}/generate-title

DELETE /history/messages/{id}
PATCH  /history/messages/{id}             ← メッセージ内容を編集

POST /chat/send
POST /chat/send/stream
POST /chat/insert/stream                  ← 既存メッセージ間に user+assistant ペアを挿入してストリーミング生成
POST /chat/temp/stream                    ← 一時チャット（DB 書き込みなし）

POST /memory/save
GET  /memory/search
DELETE /memory/session/{id}
DELETE /memory/workspace/{id}
GET  /memory/stats

GET  /config
PATCH /config                             ← temperature, completion_length, memory_*, document_*（library）＋ ctx_size, n_gpu_layers, models_dir（env/runtime.json へ振り分け）。GET はマージビュー

GET  /library                             ← アクティブライブラリ + 最近開いた一覧
POST /library/switch                      ← 既存ライブラリへ切り替え（Store を in-place reinit）
POST /library/create                      ← 新規ライブラリを作成して切り替え

GET  /settings
PATCH /settings                           ← show_left, show_right

GET  /system-prompts
POST /system-prompts
DELETE /system-prompts/{id}
PATCH /system-prompts/active              ← アクティブテキストを保存

POST /tokenize                            ← {"text": str} → {"token_count": int}
POST /autocomplete                        ← {"text": str} → {"completion": str}
POST /correct                             ← {"text": str} → {"corrected": str}

GET  /llama/status
GET  /llama/props                         ← llama-server のモデルプロパティ取得
GET  /llama/runtime-info                  ← llama.cpp の最新リリースと導入状況（GitHub へ問い合わせ）
POST /llama/install-runtime               ← 最新版をダウンロードして使用版に切り替え
GET  /llama/runtimes                      ← ダウンロード済み llama.cpp の一覧（ローカルのみ参照）
DELETE /llama/runtimes/{id}               ← ダウンロード済み llama.cpp を削除（使用中は 409）
POST /llama/switch-model
POST /llama/eject                         ← llama-server を停止して VRAM 解放

POST /search/web
GET  /search/messages                     ← メッセージ本文の横断ハイブリッド検索（キーワード＋意味）

GET  /documents?workspace_id=        ← ワークスペース資料一覧
POST /documents                      ← 資料アップロード・インデックス（txt/md/json）
GET  /documents/{id}                 ← 資料取得（content フィールド付き）
PATCH /documents/{id}                ← 資料内容更新・再インデックス
DELETE /documents/{id}               ← 資料削除
```

## よくある問題と対処

### DB スキーマエラー（Dimension mismatch 等）
`data/lm_chat.db` は削除しない（会話・原稿・記憶がすべて失われる）。uvicorn ログで原因を特定し、「スキーマ移行の2層構造」に従って移行処理を追加・修正する。埋め込みの次元が合わない場合は、再埋め込みの移行で対応する。

やむを得ず DB を作り直す場合は、先にバックアップを取り、必ずユーザーに確認する。

### llama-server が見つからない（Model switch failed）
`data/llama_paths.json` が壊れているか存在しない。`start.bat` を再実行すると `llama_exe` パスが書き直される。

### 起動直後にチャットが入力できない
正常な動作。モデル未選択時はチャット入力が無効になる。上部モデルバーからモデルを選択してロードすること。

### 記憶が保存されない / 検索されない
uvicorn ログ（LM Chat Backend ウィンドウ）で `Memory save failed` / `Memory context build failed` を確認。

### 生成統計が表示されない
llama-server が `timings` フィールドを返していない場合は表示されない（フォールバックで非表示）。llama-server のバージョンや起動オプションを確認。

### start.bat が起動しない
`start.bat` を直接 `cmd.exe` から実行してエラーメッセージを確認。`ERROR:` プレフィックス付きのメッセージが出るはず。

### 起動直後にデータが取得できない
`start.bat` はバックエンド（`/health`）とフロントエンド（port 5173）の両方が応答するまで待機してから Electron を起動する。バックエンドが 60 秒以内に起動しない場合は uvicorn ログを確認。

## 開発の流れ

1. Python の変更 → uvicorn の `--reload` で自動反映（再起動不要）
2. React/CSS の変更 → Vite HMR で自動反映（再起動不要）
3. `src/main/main.ts` の変更 → Electron を再起動が必要
4. DB スキーマ変更 → 移行処理を追加して再起動（`data/lm_chat.db` は削除しない。「スキーマ移行の2層構造」を参照）
5. `start.bat` の変更 → 全体を再起動

## ドキュメント管理

- `docs/**/*.md` を新規作成または内容更新するときは、本文の先頭付近に作成日時と更新日時を書く。
- 日時は `YYYY-MM-DD HH:MM` 形式で記録する。
- 既存ドキュメントを更新した場合は、更新日時を現在の作業日時に更新する。
- 例:
  - `作成日時: 2026-05-19 22:10`
  - `更新日時: 2026-05-19 22:10`
- `CHANGELOG.md` は Git 履歴やユーザー向け変更を追うための履歴として使う。
- `docs/design/` 配下は設計資料、仕様メモ、調査資料を置く場所として使う。
- `docs/plan/goals.md`、`docs/plan/plan.md`、`docs/plan/progress.md` は進捗管理用の入口として保つ。

## バージョン管理

- アプリのバージョンは `package.json` の `version` を基準にする。
- 機能追加・不具合修正・動作の変更をしたら、同じ作業の中で必ず `CHANGELOG.md` に記録し、変更と同じコミットに含める。
- `CHANGELOG.md` は新しい日付を上にし、日付見出し（`## YYYY-MM-DD`）の下に、利用者に伝わる言葉で書く。コミット ID はコミット後に決まるため省略してよい。
- 計画メモの更新や、動作の変わらない内部整理は記録しなくてよい。
- `CHANGELOG.md` は日本語で書く。
- 未確定の変更は、必要に応じて先頭付近に「未リリース」セクションを作って記録する。
- バージョン見出しや履歴見出しに日時を書く場合は `YYYY-MM-DD HH:MM` 形式を使う。

## コマンド実行ルール

- 各コマンドでは、使う値を先に定義してから使う。
- PowerShell 変数の `$` はエスケープしない。
- 例では具体的な実ファイル名ではなく、必要に応じて `path/to/file.ext` のような一般的なパスを使う。
- ファイル検索は `rg` / `rg --files` を優先する。

## 読み取り手順

UTF-8 no BOM のファイルを行番号付きで読む場合は、次の形式を使う。

```bash
bash -lc 'powershell -NoLogo -Command "
$OutputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false);
Set-Location -LiteralPath (Convert-Path .);
function Get-Lines { param([string]$Path,[int]$Skip=0,[int]$First=40)
  $enc=[Text.UTF8Encoding]::new($false)
  $text=[IO.File]::ReadAllText($Path,$enc)
  if($text.Length -gt 0 -and $text[0] -eq [char]0xFEFF){ $text=$text.Substring(1) }
  $ls=$text -split \"`r?`n\"
  for($i=$Skip; $i -lt [Math]::Min($Skip+$First,$ls.Length); $i++){ \"{0:D4}: {1}\" -f ($i+1), $ls[$i] }
}
Get-Lines -Path \"path/to/file.ext\" -First 120 -Skip 0
"'
```

## 書き込み手順

通常の編集は `apply_patch` を優先する。PowerShell で UTF-8 no BOM の atomic replace が必要な場合は、次の形式を使う。

```bash
bash -lc 'powershell -NoLogo -Command "
$OutputEncoding = [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false);
Set-Location -LiteralPath (Convert-Path .);
function Write-Utf8NoBom { param([string]$Path,[string]$Content)
  $dir = Split-Path -Parent $Path
  if (-not (Test-Path $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  $tmp = [IO.Path]::GetTempFileName()
  try {
    $enc = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($tmp,$Content,$enc)
    Move-Item $tmp $Path -Force
  }
  finally {
    if (Test-Path $tmp) {
      Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
  }
}
$file = \"path/to/your_file.ext\"
$enc  = [Text.UTF8Encoding]::new($false)
$old  = (Test-Path $file) ? ([IO.File]::ReadAllText($file,$enc)) : ''
Write-Utf8NoBom -Path $file -Content ($old+\"`nYOUR_TEXT_HERE`n\")
"'
```

## 検証

- フロントエンドや型に関わる変更後は、可能な限り `npm run build` を実行する。
- バックエンド Python の単体ファイル変更では、可能な限り `py_compile` などで構文確認する。
- 検証できなかった場合は、その理由を作業報告に書く。
