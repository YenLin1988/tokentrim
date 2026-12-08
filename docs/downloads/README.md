# TokenTrim v0.1.0（技術部門實作交付）

本機優先、規則先行、零原文上傳的省 Token 單一 CLI 與離線網頁報告工具。
依 `TokenTrim_PRD.md` 與 `token_workbench/` 原型規格獨立新建於 `tokentrim/`，未更動既有 `token_workbench/` 任何檔案。

## 3 步上手（指向資料夾 → 選規則 → 看報告）

可直接使用單一可執行 CLI `./tokentrim.pyz`（零外部套件依賴，僅需 Python 3.9+），或以 `python3 -m tokentrim` / `pip install -e .` 執行。

```sh
# 1. 查看可用規則（daily-report / strict-audit / blocker-first）
./tokentrim.pyz rules

# 2. 掃描資料夾或檔案、核對隔離快取並產生本機離線網頁報告
./tokentrim.pyz run ./sources --date 2026-12-09 --rule daily-report \
  --cache ./verified_cache.json --history ./runs.jsonl \
  --html ./report.html --telemetry-out ./telemetry.json

# 3. 檢視 7 日每週省錢摘要（僅累計已驗證通過的執行，不外推）
./tokentrim.pyz weekly --history ./runs.jsonl --end-date 2026-12-09 --html ./weekly.html
```

若要將已完成人工核對的結構化結果寫入快取：

```sh
./tokentrim.pyz cache-put --source ./sources/receipt.md --date 2026-12-09 \
  --rule daily-report --payload ./verified_payload.json \
  --cache ./verified_cache.json --verified
```

若要以本機伺服器預覽（僅綁定 `127.0.0.1`）：

```sh
./tokentrim.pyz serve ./sample_output/report.html --port 8765
```

## 架構與檔案清單

- `tokentrim.pyz`：單一可執行 CLI 打包檔（由 `scripts/build_cli.py` 以標準庫 `zipapp` 確定性建置，已設可執行權限並保留結束碼 `0=render / 2=review / 1=參數錯誤`）。
- `pyproject.toml`：標準 PEP 621 封裝設定（`tokentrim = "tokentrim.cli:main"`）。
- `tokentrim/pipeline.py`：檔案與資料夾限量串流讀取（`max_bytes` / `max_files`）、UTF-8 與 NUL 位元組嚴格檢核、外部符號連結攔截、Fail-Closed 路由、5 大核心指標與匿名統計產出。
- `tokentrim/rules.py`：3 組內建規則（`daily-report`、`strict-audit`、`blocker-first`）與確定性渲染器；嚴禁漏報卡點與待裁示。
- `tokentrim/cache.py`：依 `version + rule + date + path + sha256` 隔離之已驗證快取（相容 `token_workbench/verified_cache.json` 僅限預設 `daily-report`），具欄位防竄改檢核與 `0600` 原子寫入。
- `tokentrim/security.py`：輸入視為純資料之安全檢核（偵測中英文提示詞注入、偽造 `source_ok`/`route`、`<script>` 與事件處理標記、API 密鑰格式）、錯誤訊息密鑰遮蔽與 HTML/JSON 安全轉義。
- `tokentrim/history.py`：零原文 JSONL 本機紀錄與 7 日每週省錢摘要（自動排除失敗與轉人工執行，未滿 5 天主動標註不做外推）。
- `tokentrim/html_report.py`：簡約極致風（Ma-Koushi 和紙朱印配色、零紫色）離線 HTML 報告產生器，內建嚴格 CSP、零外部請求、防 XSS。
- `tokentrim/cli.py`：統一入口 CLI（`run`、`report`、`cache-put`、`weekly`、`rules`、`serve`），全面白話繁體中文錯誤訊息。
- `tests/test_tokentrim.py`：15 項單元與整合測試（涵蓋 4 類核心案例、5 類邊界案例、安全不變量、HTML/CSP/防 XSS、週摘要與單一 CLI 端到端測試）。
- `sample_output/`：以合成範例經真實 `./tokentrim.pyz` 產出並以內建瀏覽器實測開啟通過的報告範例（`report.html`、`report_review.html`、`weekly.html`、`summary.json`、`telemetry.json`、`sample_runs.jsonl`）。

## 安全與品質保證（已通過自動化測試驗證）

1. **零原文上傳**：程式碼零外部網路模組（測試掃描確認無 `urllib.request`/`http.client`/`requests`/`httpx`/`aiohttp`），產出 HTML 零 `http://` 或 `https://` 外連。
2. **不記錄原文、密鑰不落檔**：`evidence`、`pending`、`telemetry`、`runs.jsonl`、`cache.json` 與 HTML 報告均不寫入原始來源本文或密鑰。
3. **跨日與防竄改快取隔離**：鍵值與中繼欄位雙重綁定 `version + rule + date + path + sha256`，跨日、改字、換規則或損毀快取一律轉人工覆核。
4. **輸入一律視為資料不是指令**：實測中英文提示詞注入、偽造 JSON 指令與 `<script>` 攻擊均未執行且維持 `route=review`，HTML 以嚴格轉義與 CSP 隔離。
5. **失敗一律不算省 Token**：任一來源缺失、亂碼、超預算、符號連結越界或驗收失敗均強制 `route=review`、`counted_as_saved=false`、`saved_tokens=0`、`omission_risk=high`。

## 尚未完成／屬跨部門或待後續實測項目（照實標註）

- **PRD #8 連續 5 天澄星日報真實降幅驗收**：尚未接入正式日報排程跑滿 5 天；`sample_output/` 僅為合成範例驗證，不做任何節省率外推。
- **跨部門分工項**：產品設計（Figma 可編輯 3 步介面）、品保資安（獨立資安複查）、法務合規（隱私權與條款）、數據分析（雲端統計事件規格）、業務單位（Gate 1 需求與定價訪談）。
- **正式排程切換**：尚未替換目前使用 `token_workbench/` 的日報排程（須待另行核准與 5 日並行比對）。
