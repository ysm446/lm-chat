# Progress

作成日時: 2026-06-07 21:51
更新日時: 2026-12-24 05:00

このファイルは、完了した作業、確認したこと、残っている注意点を共有するための進捗管理ドキュメントです。

## 完了

- ワークスペース単位のエクスポート / インポートを追加。
- 左サイドバーのワークスペースメニューからエクスポートできるようにした。
- 左サイドバー上部の「ワークスペース」メニューから「新しく作成」「インポートする」を選べるようにした。
- ワークスペース ZIP の初期ファイル名にワークスペース名を含めるようにした。
- Renderer の型 import エラーを修正し、`npm run build` が通る状態にした。
- Git 履歴をもとに `docs/history/changelog.md` を作成。
- `docs` を進捗管理ファイルと資料フォルダに整理。

## 完了（設定 UI 周り / 2026-06-21）

- 左サイドバー最下部の歯車から開く設定ウインドウを追加。LM Studio 風の「左ナビ + 右ペイン」2 ペイン構成。
- 設定を性質で分離。右サイドバー＝会話中に触る生成コントロール（System Prompt / Completion / Context / Memory / Documents）、設定ウインドウ＝アプリ全体設定（Interface / Runtime / Data / Debug）。
- llama.cpp ランタイムを `data/` から `runtime/` へ移行し、ユーザーデータとランタイムバイナリを分離。
- Runtime 設定を「推論エンジン（llama.cpp）」「埋め込み（ruri-v3）」の 2 グループに整理。グループ見出しを視認しやすくした。
- システムリソース表示の状態を設定（`show_system_resources`）として永続化。設定ウインドウを閉じるとステータスバーが消える不具合も修正。
- システムプロンプト編集をプレビュー / 編集トグル化し、校正ボタンを選択テキスト付近に配置。

## 完了（設定 UI / Model セクション）

- 設定ウインドウに「Model」セクションを追加（左ナビ: Interface → Model → Runtime → Data → Debug）。
- `models/` 内の GGUF を一覧表示し、各モデルをカードで表示。パラメータ規模・量子化・アーキテクチャ・Vision 対応バッジ、コンテキスト長・ファイルサイズ・パスを表示。
- バックエンド `/models/local`（`routes/models.py`）が GGUF メタデータから architecture / name / context_length / parameter_count / multimodal を追加抽出するように拡張。
- 設定ウインドウを開いたときに `listLocalModels()` で再スキャンし、最新の一覧をストアへ反映。
- セクション開閉状態 `settings_model_open` を `settings_store.py` の `_DEFAULTS` に追加し永続化。

## 完了（Ruri v3 プレフィックス対応 / 2026-07-04）

- 埋め込みに Ruri v3 の非対称プレフィックスを導入。`embedder.py` を `embed_query()`（`検索クエリ: `）/ `embed_document()`（`検索文書: `）に分離。
- 記憶・文書 RAG の保存側は `embed_document`、検索側は `embed_query` を使うように全呼び出し箇所を更新。
- 既存 DB の `memory_vec`（454 件）・`document_vec`（127 件）を文書プレフィックス付きで再埋め込み済み（マイグレーションは一回限りのスクリプトで実施、DB 削除は不要だった）。

## 完了（ライブラリ切り替え / パス集約 / 2026-07-07）

- ライブラリ切り替えの土台として、全データパスの解決を単一モジュール `backend/paths.py` に集約。
- パスをライブラリ側（`library_*`: DB・assets・config.json・system_prompts.json）と環境側（`app_*`: settings.json・llama_paths.json）に分類する API を用意。切り替え時は `set_library_root()` でライブラリ側だけ差し替える設計。
- ハードコードされていた `data/` 参照を全廃し `paths.py` 経由に置換: `store_base.py`・`config_store.py`（→ library）・`settings_store.py`（→ app）・`system_prompt_store.py`（→ library）・`llama_manager.py`（→ app、マシン固有）・`routes/deps.py`・`routes/data.py`。
- **この段階ではファイル移動なし**。ライブラリ側・環境側とも従来どおり `<repo>/data` を指すため挙動ゼロ変更。全バックエンドモジュールの import と config/settings/prompts の実データ読み取りを確認済み。
## 完了（config.json 分割 / ハード設定の一本化 / 2026-07-07）

- ハード設定 `ctx_size`・`n_gpu_layers` をライブラリ側 `config.json` から環境側 `runtime.json` へ分離（新設 `backend/runtime_store.py`）。マシン固有なのでライブラリ切り替えで不変。
- `config.json`（`config_store`）は作風・RAG チューニング専用に。`_DEFAULTS` から `ctx_size`/`n_gpu_layers` を除去。
- `/config` エンドポイントは **マージ façade** に変更。GET は runtime+config をマージして従来通りのビューを返し、PATCH はキーを振り分けて各ストアへ書く。→ フロント（MessageInput トークンリング・history token_count）は無改修で動作。
- `n_gpu_layers` の二重を解消。実態は `llama_paths.json` 側が**未読の死んだ値**だった。正は `runtime_store` に一本化。`routes/llama.py`・`routes/history.py` の読み取りも runtime_store 経由に変更。
- 一回限りの移行: `runtime.json` 未作成時に旧 `config.json` から `ctx_size`/`n_gpu_layers` を引き継いでシード。既存値（32768 / -1）保全済み。
- 検証: 全バックエンド import、マージ GET / 分離 PATCH の往復、フロント `npm run build` すべて green。
- 残った掃除（軽微・後追い）: `start.bat` の llama_paths.json 初期化に残る死んだ `n_gpu_layers=-1`。未読なので実害なし。start.bat に別の未コミット変更があるため巻き込み回避で保留。

## 完了（ライブラリ切り替え / バックエンド本体 / 2026-07-07）

- マシンレベルのライブラリレジストリ `~/.lmchat/libraries.json`（アクティブ + 最近開いた一覧）を新設（`backend/library_store.py`）。どのライブラリにも属さないポインタとして機能。
- `paths.py`: レジストリからアクティブライブラリを起動時に遅延解決（`_resolve_active_library`）。未設定時は既定 `repo/data` へフォールバック。`machine_root()`/`library_registry_path()` 追加。
- **Store 再初期化（in-place）**: 多数のルートが `from .deps import store` で import 時束縛しているためオブジェクトは作り直さず、`SQLiteStore.reinit()` で db_path/assets を張り替えて再 init。`_connect()` が毎操作で接続を開くので即反映、`memory_engine` も同一 store 参照で有効なまま。
- import 時にパス定数をキャプチャしていた箇所を call-time 化（切り替え追従）: `deps.image_dir()/document_dir()`、`data.py` の `_data_dir()`、`documents.py`。
- 画像配信を StaticFiles 固定マウントから **動的ルート** `GET /assets/images/{path}`（毎回 `image_dir()` 解決 + パストラバーサル防御）へ変更。切り替え後も正しいライブラリの画像を配信。
- API: `GET /library`・`POST /library/switch`・`POST /library/create`（`routes/library.py`）。`deps.switch_library()` がレジストリ更新 → `paths.set_library_root()` → `store.reinit()` をオーケストレーション。
- 検証: 一時ライブラリへ create+switch で新規 DB がシード生成・隔離、元へ戻して13ワークスペース完全復元、レジストリ整合を確認。実データ無傷。
## 完了（ライブラリ切り替え / フロント UI / 2026-07-07）

- サイドバー最上部に **`LibrarySwitcher`** コンポーネントを新設（`src/renderer/components/LibrarySwitcher.tsx`）。`📚 現在のライブラリ名 ▾` ボタン + ドロップダウン（最近開いた一覧・フォルダを開く・新規作成）。「＋ワークスペース」ヘッダーはその下段へ。
- Electron にディレクトリピッカー IPC `lm-chat:choose-library-folder`（open/create モード）を追加。`preload.ts`・`global.d.ts` に `chooseLibraryFolder` を配線。
- `api.ts`: `getLibraryState`/`switchLibrary`/`createLibrary` と `LibraryState`/`LibraryEntry` 型を追加。
- 切り替え/作成時は API 呼び出し後に `chatStore.bootstrap()` を再実行し、**全状態（ワークスペース・セッション・システムプロンプト・UI 設定）をフルリロード**。
- 検証: `npm run build`（tsc -b で Electron main/preload 含む + vite）green。TestClient で GET /library・switch の 404 バリデーション・動的画像配信・パストラバーサル遮断を確認。
- 残る軽微課題: 切り替え中の生成ジョブ・未保存一時チャットの扱い（現状は素直に bootstrap で破棄）。切り替え時のモデル再ロードは不要（llama-server は環境側）。

## 完了（設定 UI ラベル分離 / 切り替え堅牢化 / 2026-07-07）

- 設定 UI の二面を明示ラベル化（決定どおり新規 UI は作らず既存二面を活用）:
  - 設定ウインドウ（`SettingsModal`）左ナビに **「環境設定（このPC）／全ライブラリ共通」** グループ見出しを追加。
  - 右サイドバー（`SettingsPanel view="sidebar"`）冒頭に **「ライブラリ設定／現在のライブラリに保存されます」** スコープ見出しを追加。
- **`ctx_size`（Context Length）コントロールを右サイドバー Context セクションから設定ウインドウ Runtime セクションへ移動**（新設「推論パラメータ」グループ）。マシン固有・全ライブラリ共通である旨のヒントを表示。元の Context セクションは Temperature 中心になったので「Generation」へ改称、ツールチップも更新。
- ライブラリ切り替えの堅牢化: `LibrarySwitcher` 切り替え時に `stopGeneration()` で進行中の生成を中断し、`tempChatMode`/`tempMessages`/`streamingText` を明示リセットしてから `bootstrap()`（bootstrap は一時チャット状態を触らないため）。
- `start.bat` の llama_paths.json 初期化から死んだ `n_gpu_layers=-1` を除去。
- 検証: `npm run build` green。
- 既知の限界: 生成が真にストリーミング中の瞬間に切り替えると、バックエンド側の最終書き込みが切替後ライブラリへ向かう可能性（フロントは abort 済み）。完全解決はバックエンドで切替中の生成をブロック/キューする必要があり、今回のスコープ外。

## 完了（user_version 移行フレーム / 2026-07-07）

- `store_base` にスキーマ版に基づくデータ変換移行を導入。冪等 init（列/テーブル追加）は残しつつ、`_run_migrations()` が `PRAGMA user_version` を見て**データ変換を伴う移行だけ**を昇順適用する2層構造。
- `SCHEMA_VERSION`（現行 = 1、現行スキーマのベースライン）と `_MIGRATIONS`（版→移行関数）を新設。データ変換が必要になったら版を +1 して関数を登録するだけ。
- 新しすぎる DB（`user_version > SCHEMA_VERSION`）は `RuntimeError` で開くのを拒否。
- ライブラリ切り替えの安全策: `deps.switch_library()` は reinit 失敗時に元ライブラリへ revert。ルートは **reinit 成功後にのみレジストリを更新**（`_switch_then_record`）し、壊れた/新しすぎるライブラリへポインタを残さない。switch/create は版エラーを 409 で返す。
- 検証: fresh→v1・既存 v0→v1・dummy v2 移行の実行・too-new 拒否・切替エンドポイント経由の 409 と revert（アクティブ保持・store 継続利用）を全て確認。

## 完了（横断検索 フェーズ1+2 / 2026-07-07）

- **フェーズ1（キーワード）**: `message_fts`（standalone FTS5・id UNINDEXED + content・trigram）を新設し、`messages` へのトリガ（`messages_fts_ai/ad/au`）で自動同期。多数の書き込み経路を手で触らずトリガに一元化。既存メッセージは `_init_db` でバックフィル（638件で検証）。
- **フェーズ2（意味）**: 既存 `memory_vec`（会話 Q&A ペア埋め込み・455件）を流用。**新規ベクトル化なし**で意味検索を実現。
- `store_search.py` の `search_messages()` がキーワード＋意味を **RRF で統合しセッション単位に集約**。キーワードヒットはジャンプ用 message_id を保持、スニペット生成。`GET /search/messages`（`routes/search.py`）。
- フロント: サイドバー検索を「タイトルフィルタ（即時）＋本文横断検索（2文字以上・debounce 300ms）」の2層に拡張。本文検索結果ブロック（スニペット＋語/意ソースバッジ）、クリックで該当ワークスペース＋セッションへジャンプ。
- 検証: 実データでキーワード・意味・RRF マージ・空クエリ高速パス・ルート登録・`npm run build` を確認。
- **距離ゲート追加**: 意味検索が緩く拾う問題に対処。ruri-v3 は cosine 距離が 0.15〜0.26 の狭帯域に圧縮され無関係でも 0.2 前後に居るため、閾値なしだと「近い順 N 件」に無関係が混ざる。実データ計測（関連≲0.18 / 無関係≳0.20）から `_SEMANTIC_MAX_DISTANCE = 0.19` を導入し、超える意味ヒットは break で不採用。キーワードヒットは常に表示。検証: 無関係クエリのヒットが約10→0、関連クエリは維持。将来は設定スライダーで可変化する余地あり。
- **フェーズ3（保留）**: `message_vec` 新設による原文メッセージ単位の正確なジャンプ。セッション集約で粒度が足りないと分かってから着手。

## 完了（モデルフォルダ指定 / 2026-08-23）

- GGUF の探索先を設定できるようにした。環境側 `runtime.json` の `models_dir`（マシン固有・全ライブラリ共通）。未指定なら従来どおり `<repo>/models`。
- `paths.py` に `models_dir()` / `default_models_dir()` を追加し、`routes/models.py` のハードコード `_MODELS_DIR` を廃止。毎リクエスト解決するので設定変更が即反映される。
- `PATCH /config` に `models_dir` を追加（存在しないフォルダは 400、空文字で既定へ戻す、保存時に絶対パスへ正規化）。実効パスの参照用に `GET /models/dir` を新設。
- 設定ウインドウ Model セクション先頭に「モデルフォルダ」カードを追加（現在のパス表示・変更・既定に戻す・エクスプローラーで表示）。変更後は `/models/dir` と `/models/local` を再取得して一覧を更新。
- Electron に IPC `lm-chat:choose-models-folder` を追加（`chooseModelsFolder`）。ダイアログの初期位置は現在のモデルフォルダ。
- 埋め込みモデルのキャッシュ（`models/embeddings`）は対象外。常に `<repo>/models/embeddings` のまま。
- 検証: TestClient で `/models/dir`・`/models/local`・PATCH の 400 / 設定 / 既定戻しを確認。`npm run build` green。

## 完了（llama.cpp の更新と旧バージョン削除 / 2026-12-24）

- llama.cpp の新しいリリース体系（安定版 → `nightly-tag.txt` → ビルド版）に対応し、最新版の取得を復旧。
- 設定ウインドウ Runtime に「インストール済みバージョン」一覧を追加。バージョン・種類・サイズを表示し、使用中以外を削除できる（`GET /llama/runtimes`・`DELETE /llama/runtimes/{id}`）。
- 削除は先に実行ファイル本体を消してから行う。旧版のサーバーが動作中なら 409 で中止し、ファイルが半端に消えないようにした。
- 使用中と最新のバージョンを並べて表示し、更新可能なときはボタンを「Update」にした。
- 修正: インストール完了メッセージが直後に消える問題、リリース情報の取得失敗時に再試行が無限に続く問題。

## 完了（モデルごとの思考レベル選択 / 2026-12-24）

- 入力欄の「思考」を、レベルを持つモデルでは選択式にした（Muse-Glimmer: オフ (low)/medium/high/xhigh、Qwen3.8: オフ/low/medium/xhigh、Qwen4: オフ/low/high/xhigh）。それ以外は従来のオン/オフ。
- レベルは `backend/reasoning.py` がチャットテンプレートから自動判別。選択はモデルごとに `settings.json` へ保存。
- Muse-Glimmer は思考をオフにできない（従来の「オフ」は効かず xhigh で動いていた）ため、オフのときは low を送る。タイトル生成・補完・校正・画像要約にも適用し、思考で出力上限を使い切らないよう余裕を足した。

## 未了（次段）

- 環境側ファイル（`settings.json`・`llama_paths.json`・`runtime.json`）の `~/.lmchat` 等への物理分離（現状は `data/` 同居）。※保留中（予定据え置き）。
- 検索フェーズ3（`message_vec`、保留）。
- 別構想: 生成メッセージのバージョン管理、ストーリー制作支援。

## 確認済み

## 確認済み

- `npm run build` は成功。
- ワークスペース ZIP の試験エクスポートは成功。

## 注意点

- 会話ごとのシステムプロンプトは、専用フィールドとしてはまだ保存されていない。
- Debug の prompt log が有効な場合のみ、生成時に実際に渡した system prompt を後から確認できる。
- ストーリー制作向けには、全文投入ではなく章要約と作品全体要約を使う設計が必要。
