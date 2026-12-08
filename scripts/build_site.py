"""Build the offline-friendly, minimalist TokenTrim static website in docs/."""

from __future__ import annotations

import hashlib
import html
import shutil
from pathlib import Path

CSP = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "frame-src 'self'; "
    "base-uri 'self'; "
    "form-action 'none';"
)

NAV_ITEMS = [
    ("index.html", "首頁"),
    ("pricing.html", "定價"),
    ("privacy.html", "隱私權政策"),
    ("terms.html", "服務條款"),
    ("refund.html", "退款政策"),
    ("support.html", "支援與安全"),
]


def _page_shell(
    *,
    title: str,
    description: str,
    active_href: str,
    body_html: str,
    extra_script: str = "",
) -> str:
    nav_links = []
    for href, label in NAV_ITEMS:
        cls = ' class="active"' if href == active_href else ""
        nav_links.append(f'<a href="{href}"{cls}>{html.escape(label)}</a>')
    nav_html = "\n        ".join(nav_links)

    footer_links = "\n          ".join(
        f'<a href="{href}">{html.escape(label)}</a>' for href, label in NAV_ITEMS
    )

    script_block = f"\n  <script>\n{extra_script}\n  </script>" if extra_script else ""

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{CSP}">
  <meta name="description" content="{html.escape(description, quote=True)}">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="assets/style.css">
</head>
<body>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="index.html">
        <span class="seal" aria-hidden="true"></span>
        <span>TokenTrim</span>
      </a>
      <nav class="nav" aria-label="主導覽">
        {nav_html}
      </nav>
    </div>
  </header>

  <main>
{body_html}
  </main>

  <footer class="site-footer">
    <div class="wrap footer-inner">
      <div>
        <strong>TokenTrim</strong> ・ 澄星工作室（對外署名：Yen-Che Lin）<br>
        支援與安全聯絡：<a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> ・ 零追蹤腳本・零外部資源
      </div>
      <div class="footer-links">
          {footer_links}
      </div>
    </div>
  </footer>{script_block}
</body>
</html>
"""


def _build_index(pyz_sha256: str, pyz_size: int) -> str:
    size_kb = f"{pyz_size / 1024:.1f} KB"
    body = f"""    <section class="hero">
      <div class="wrap">
        <span class="eyebrow">本機優先・規則先行・零原文上傳</span>
        <h1>用確定性規則與內容指紋快取，替重複 AI 自動化守住每一次呼叫</h1>
        <p class="hero-lead">
          TokenTrim 是為運行重複自動化流程的小團隊設計的本機優先省 Token 工具：規則先跑、已驗證結果以內容指紋＋日期＋版本隔離重用，來源缺失、亂碼、超預算或驗收未過一律轉人工覆核，不誤報「無新事」。
        </p>
        <div class="cta-row">
          <a class="btn btn-primary" href="downloads/tokentrim.pyz" download="tokentrim.pyz">下載測試版 v0.1（tokentrim.pyz ・ {size_kb}）</a>
          <a class="btn" href="downloads/README.md">閱讀 README.md</a>
          <a class="btn" href="#report-preview">檢視本機報告範例</a>
          <a class="btn" href="pricing.html">定價（待公布）</a>
        </div>
        <div class="notice">
          <strong>誠實聲明（不外推、不造假）：</strong>省 Token 比例待澄星工作室每日案件日報<strong>連續 5 天真實排程驗證</strong>後公布，目前<strong>不宣稱任何節省百分比或金額</strong>。下方範例報告與指標均由合成測試資料產生，僅供展示介面與失敗分流機制。
        </div>
      </div>
    </section>

    <section class="section" id="quickstart">
      <div class="wrap">
        <div class="section-head">
          <h2 class="section-title">3 步上手</h2>
          <p class="section-sub">僅需 Python 3.9+，零外部套件依賴，全程在本機執行</p>
        </div>
        <div class="grid-3">
          <div class="card">
            <span class="step-num">STEP 01</span>
            <h3>指向資料夾或檔案</h3>
            <p>指定工作目錄或來源檔案，自動套用讀取位元組與檔案數上限，並以 SHA-256 建立內容指紋。</p>
          </div>
          <div class="card">
            <span class="step-num">STEP 02</span>
            <h3>選擇規則與隔離快取</h3>
            <p>內建 <code>daily-report</code>、<code>strict-audit</code>、<code>blocker-first</code> 三種規則；跨日、改字或換規則自動失效。</p>
          </div>
          <div class="card">
            <span class="step-num">STEP 03</span>
            <h3>開啟本機離線報告</h3>
            <p>單一指令輸出離線 HTML 報告與零原文統計 JSON，完整呈現模型呼叫、快取命中、人工重工與漏報風險。</p>
          </div>
        </div>
        <pre><code># 1. 下載並賦予執行權限
chmod +x tokentrim.pyz

# 2. 查看內建規則（daily-report / strict-audit / blocker-first）
./tokentrim.pyz rules

# 3. 掃描來源資料夾、核對隔離快取並產生本機離線報告
./tokentrim.pyz run ./sources --date 2026-12-09 --rule daily-report \\
  --cache ./verified_cache.json --history ./runs.jsonl \\
  --html ./report.html --telemetry-out ./telemetry.json

# 4. 彙整近 7 日每週省錢摘要（自動排除失敗與轉人工次數，不做外推）
./tokentrim.pyz weekly --history ./runs.jsonl --end-date 2026-12-09 --html ./weekly.html</code></pre>
      </div>
    </section>

    <section class="section" id="report-preview">
      <div class="wrap">
        <div class="section-head">
          <h2 class="section-title">本機網頁報告範例（真實 CLI 產出）</h2>
          <p class="section-sub">以下為 <code>tokentrim.pyz</code> 對合成範例實跑產出之離線報告，可直接互動切換</p>
        </div>
        <div class="preview-toolbar">
          <div class="tab-group" role="tablist" aria-label="範例報告切換">
            <button type="button" class="btn btn-tab active" data-preview="examples/report.html">通過報告（零模型產出）</button>
            <button type="button" class="btn btn-tab" data-preview="examples/report_review.html">轉人工覆核報告（冷啟動／異常）</button>
            <button type="button" class="btn btn-tab" data-preview="examples/weekly.html">7 日每週摘要</button>
          </div>
          <a class="btn" id="open-preview-link" href="examples/report.html">獨立開啟目前範例</a>
        </div>
        <div class="preview-frame-wrap">
          <iframe
            id="report-iframe"
            class="preview-frame"
            src="examples/report.html"
            title="TokenTrim 本機報告範例預覽"
            sandbox="allow-scripts"
          ></iframe>
        </div>
      </div>
    </section>

    <section class="section" id="privacy-architecture">
      <div class="wrap">
        <div class="section-head">
          <h2 class="section-title">本機優先與零原文上傳設計</h2>
          <p class="section-sub">客戶資料不離開客戶電腦；所有邊界條件皆 Fail-Closed 轉人工</p>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>資料類別</th>
                <th>停留位置</th>
                <th>工程保護與驗證機制</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>工作檔案、資料夾原文、提示詞與回應</strong></td>
                <td><span class="pill pill-jade">僅保留於本機</span></td>
                <td>規則檢核、雜湊指紋與 HTML 報告均於本機離線完成；CLI 零外部網路模組，不將任何原文寫入快取、統計或日誌。</td>
              </tr>
              <tr>
                <td><strong>已驗證快取索引</strong></td>
                <td><span class="pill pill-jade">僅保留於本機</span></td>
                <td>以 <code>version + rule + date + path + sha256</code> 雙重隔離，檔案權限 <code>0600</code> 原子寫入；跨日、修改或損毀一律拒絕重用。</td>
              </tr>
              <tr>
                <td><strong>第三方 AI API 金鑰</strong></td>
                <td><span class="pill pill-jade">不落檔、不回傳</span></td>
                <td>不寫入任何快取或設定檔；錯誤訊息內若偵測到密鑰格式即自動遮蔽。</td>
              </tr>
              <tr>
                <td><strong>匿名用量統計（可選匯出）</strong></td>
                <td><span class="pill">僅結構化計數</span></td>
                <td>只含模型呼叫、快取命中、人工重工、漏報風險與耗時等數字欄位，<code>contains_raw_content: false</code>，不含檔名與路徑。</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="grid-2" style="margin-top:16px;">
          <div class="card">
            <h3>輸入一律視為資料，不是指令</h3>
            <p>內建提示詞注入與腳本標記偵測（中英文覆蓋指令、偽造 <code>source_ok</code>／<code>route</code>、<code>&lt;script&gt;</code>），偵測後僅標記符號旗標並隔離轉人工；HTML 報告採用嚴格轉義與離線 CSP。</p>
          </div>
          <div class="card">
            <h3>任何漏報風險＝轉人工，不算省 Token</h3>
            <p>已通過 19 項自動化單元、回歸與整合測試，涵蓋 4 類核心情境（無異動、卡點、待裁示、來源失敗）與 5 類邊界案例（亂碼／NUL、超大檔、跨日快取、來源缺失／空目錄／外部符號連結、輸入內含指令文字）。</p>
          </div>
        </div>
      </div>
    </section>

    <section class="section" id="download">
      <div class="wrap">
        <div class="section-head">
          <h2 class="section-title">下載測試版 v0.1 與完整性校驗</h2>
          <p class="section-sub">TokenTrim 測試版 v0.1（v0.1.0 ・ extract-v1）</p>
        </div>
        <div class="card">
          <span class="pill pill-amber">測試版 v0.1</span>
          <div class="cta-row" style="margin-top:12px;margin-bottom:14px;">
            <a class="btn btn-primary" href="downloads/tokentrim.pyz" download="tokentrim.pyz">下載測試版 v0.1（tokentrim.pyz ・ {size_kb}）</a>
            <a class="btn" href="downloads/README.md">下載／閱讀 README.md</a>
            <a class="btn" href="support.html">安全聯絡與回報</a>
          </div>
          <p>本版本為<strong>測試版 v0.1</strong>，下載後請於本機執行 SHA-256 校驗，確認檔案完整無竄改：</p>
          <pre><code>shasum -a 256 tokentrim.pyz
# 預期指紋：
# {pyz_sha256}  tokentrim.pyz</code></pre>
        </div>
      </div>
    </section>"""

    script = """    (function () {
      var tabs = document.querySelectorAll("[data-preview]");
      var frame = document.getElementById("report-iframe");
      var openLink = document.getElementById("open-preview-link");
      tabs.forEach(function (btn) {
        btn.addEventListener("click", function () {
          var target = btn.getAttribute("data-preview");
          tabs.forEach(function (b) { b.classList.remove("active"); });
          btn.classList.add("active");
          if (frame) { frame.setAttribute("src", target); }
          if (openLink) { openLink.setAttribute("href", target); }
        });
      });
    })();"""

    return _page_shell(
        title="TokenTrim — 本機優先、零原文上傳的 AI 省 Token 工具",
        description="TokenTrim：規則先行、內容指紋快取、本機離線報告、零原文上傳的省 Token CLI 工具。",
        active_href="index.html",
        body_html=body,
        extra_script=script,
    )


def _build_pricing() -> str:
    body = """    <section class="doc-head">
      <div class="wrap">
        <span class="pill pill-amber">定價待公布</span>
        <h1 style="margin-top:10px;">定價方案</h1>
        <p class="hero-lead">正式價格將於完成目標團隊需求訪談與連續 5 天真實日報驗證後公布，目前不設預售、不列示試算假價格。</p>
      </div>
    </section>

    <section class="section">
      <div class="wrap">
        <div class="notice">
          <strong>定價待公布：</strong>TokenTrim 目前處於本機驗收與訪談前階段，本頁不放任何虛構定價、促銷倒數或聯盟／追蹤腳本。
        </div>

        <div class="grid-2" style="margin-top:20px;">
          <div class="card">
            <span class="pill pill-jade">規劃中</span>
            <h3 style="margin-top:10px;">免費版</h3>
            <p style="font-size:20px;font-weight:600;color:var(--ink);margin:8px 0;">定價待公布</p>
            <p>提供本機優先單一 CLI、基本規則與限額報告功能，適合小團隊於本機先行體驗與驗證工作流相容性。</p>
          </div>
          <div class="card">
            <span class="pill">規劃中</span>
            <h3 style="margin-top:10px;">付費版</h3>
            <p style="font-size:20px;font-weight:600;color:var(--ink);margin:8px 0;">定價待公布</p>
            <p>規劃提供更高報告限額、進階驗收規則與團隊週摘要彙整；具體價格、額度與結帳方式將於訪談定案後於本頁公開。</p>
          </div>
        </div>

        <div class="card" style="margin-top:16px;">
          <h3>有興趣參與早期訪談或詢問企業方案？</h3>
          <p>請直接來信 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>（聯絡人：Yen-Che Lin，澄星工作室）。我們不會透過本頁蒐集任何追蹤 Cookie 或表單資料。</p>
        </div>
      </div>
    </section>"""

    return _page_shell(
        title="定價待公布 — TokenTrim",
        description="TokenTrim 定價待公布，正式價格將於需求訪談與 5 日真實日報驗證後公開。",
        active_href="pricing.html",
        body_html=body,
    )


def _build_privacy() -> str:
    body = """    <section class="doc-head">
      <div class="wrap">
        <span class="pill pill-amber">v0.1 草案（2026-12-09）</span>
        <h1 style="margin-top:10px;">隱私權政策 / Privacy Policy</h1>
        <div class="doc-meta">
          <span><strong>營運主體：</strong>澄星工作室（對外署名：Yen-Che Lin）</span>
          <span><strong>隱私與支援信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a></span>
          <span><strong>生效狀態：</strong>草案版本，正式生效日將於公開收費與線上服務啟用前公告</span>
        </div>
        <div class="lang-jump">
          <a class="btn" href="#zh-tw">繁體中文版</a>
          <a class="btn" href="#en-us">English Version</a>
        </div>
        <div class="notice">
          <strong>草案說明：</strong>本文件為 TokenTrim 上線前公開之 v0.1 隱私權政策草案。目前僅提供本機免費版 CLI（零外連、零雲端遙測、無線上收款）；未定之雲端與付款次處理者及正式自訂網域，將於啟用對應線上服務前補齊公告。
        </div>
      </div>
    </section>

    <article class="wrap doc-body">
      <section id="zh-tw">
        <h2>第一部分：繁體中文版（隱私權政策）</h2>
        <p>
          <strong>生效日期：</strong>草案版本（2026-12-09），正式生效日將於公開收費前公告<br>
          <strong>最後更新日期：</strong>2026-12-09<br>
          <strong>資料控制者／營運者：</strong>澄星工作室（對外署名：Yen-Che Lin，以下簡稱「我們」或「本服務提供者」）<br>
          <strong>聯絡信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a><br>
          <strong>官方網站：</strong>官方自訂網域待定（目前由本靜態公告頁提供）
        </p>
        <p>
          歡迎使用 <strong>TokenTrim</strong>（包含本機命令列工具 CLI、本機網頁報告介面及相關線上服務，以下合稱「TokenTrim」或「本服務」）。我們重視您的隱私與資料主權，TokenTrim 採「本機優先（Local-First）」架構設計，致力於最小化個人資料蒐集。請於使用本服務前詳細閱讀本《隱私權政策》。
        </p>

        <h3>1. 資料邊界總覽：本機處理 vs. 上傳資料</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>資料類別</th>
                <th>是否離開您的電腦</th>
                <th>說明與保護措施</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>您的工作檔案、資料夾內容、規則內容與 AI 提示詞／回應原文</strong></td>
                <td><span class="pill pill-jade">否（保留於本機）</span></td>
                <td>規則比對、內容指紋雜湊計算、本機快取與本機網頁報告均在您的裝置內執行，TokenTrim 伺服器不接收亦不儲存您的原始檔案內容或 AI 原文。</td>
              </tr>
              <tr>
                <td><strong>本機快取索引（內容指紋、日期、版本）</strong></td>
                <td><span class="pill pill-jade">否（保留於本機）</span></td>
                <td>以「內容雜湊指紋＋日期＋版本」隔離存於本機環境，不記錄原文片段。</td>
              </tr>
              <tr>
                <td><strong>第三方 AI 供應商 API 金鑰</strong></td>
                <td><span class="pill pill-jade">否（不落檔、不回傳）</span></td>
                <td>依本服務安全設計，API 金鑰不寫入永久設定檔且不傳送至 TokenTrim 伺服器。</td>
              </tr>
              <tr>
                <td><strong>用量統計遙測（Usage Telemetry）</strong></td>
                <td><span class="pill">是（僅限啟用線上服務時上傳計數）</span></td>
                <td>僅上傳用於方案計額、品質追蹤與每週摘要之非內容統計數據（見第 2 條），<strong>不含原始內容、不含檔名或本機完整路徑、不含提示詞或回應原文</strong>。（目前本機版預設零上傳。）</td>
              </tr>
              <tr>
                <td><strong>帳號、授權與帳務資料</strong></td>
                <td><span class="pill">是（依需求處理）</span></td>
                <td>註冊／購買付費方案時提供之電子郵件、授權狀態與付款處理商回傳之交易識別資訊（見第 2 條）。</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="notice notice-jade">
          <strong>上線前工程鎖定：</strong>本政策所載「零原始內容上傳」宣告，將於正式線上版發布前經實測探針（Canary Payload）驗證所有遙測封包與錯誤日誌確實未夾帶原文、檔名、路徑或個人識別資訊（PII）。
        </div>

        <h3>2. 我們蒐集的資料類型與用途</h3>
        <ol>
          <li>
            <strong>用量統計資料（Usage Telemetry）</strong>：當未來啟用線上方案並由您連線回報用量時，我們僅蒐集以下結構化計數與狀態欄位：
            <ul>
              <li>執行次數、模型呼叫次數、Token 消耗統計（如輸入／輸出 Token 總計）、快取命中次數；</li>
              <li>規則攔截次數、轉交人工處理次數（例如來源缺失、超預算或驗收未過之事件計數）及漏報風險旗標計數；</li>
              <li>軟體版本號、作業系統類型、方案層級與匿名化授權／工作區識別碼。</li>
            </ul>
            <strong>用途：</strong>計算免費／付費方案額度、產出用量報告、偵測系統異常與維持服務穩定。
          </li>
          <li><strong>帳號與聯絡資料：</strong>當您註冊帳號、申請授權金鑰或聯繫客服時，我們可能蒐集您的電子郵件地址、團隊顯示名稱及您主動提供之客服往來紀錄。</li>
          <li><strong>付款與稅務資料：</strong>付費方案之結帳、扣款與稅務處理將委由第三方付款服務商（待正式上線前公告，目前尚未啟用線上收款）執行。我們<strong>不蒐集亦不儲存</strong>您的完整信用卡號、安全碼（CVV）或銀行帳號密碼；我們僅留存付款商提供之交易編號、方案狀態、訂閱期間、發票／收據紀錄及稅務所在國別。</li>
          <li><strong>基本連線安全日誌：</strong>為防範濫用、DDoS 攻擊與未授權存取，伺服器端 API 可能暫存必要之連線中繼資料（如 IP 位址、時間戳、HTTP 狀態碼與錯誤代碼），僅供資安防禦與除錯使用。</li>
        </ol>

        <h3>3. 第三方 AI 供應商與本機外連說明（BYOK / 客戶自備模型）</h3>
        <p>TokenTrim 採「規則先行 → 內容指紋快取 → 必要時才呼叫模型」流程。當規則與快取未命中且您已設定自行使用第三方 AI 模型供應商（例如 OpenAI、Anthropic、Google Gemini 等）時：</p>
        <ul>
          <li>相關請求係由<strong>您的本機裝置直接傳送</strong>至您所選用之第三方 AI 供應商，不經由 TokenTrim 伺服器中轉或留存；</li>
          <li>您在啟用任何第三方 AI 模型連線前，應明確知悉傳送對象、用途與資料範圍，並由您主動設定與顯式同意（Opt-in）啟用；</li>
          <li>該第三方供應商對您資料之處理與留存，完全受您與該供應商間之契約與隱私權政策規範。</li>
        </ul>

        <h3>4. 處理個人資料之法律依據（GDPR）</h3>
        <p>若您位於歐洲經濟區（EEA）、英國或瑞士，我們依歐盟《一般資料保護規則》（GDPR）第 6 條處理您的個人資料：</p>
        <ul>
          <li><strong>履行契約（Art. 6(1)(b)）：</strong>提供帳號授權、限額管理、付費訂閱與客戶支援。</li>
          <li><strong>正當利益（Art. 6(1)(f)）：</strong>維護服務安全、防止濫用與彙整匿名化用量統計。</li>
          <li><strong>法定義務（Art. 6(1)(c)）：</strong>遵守稅務、會計及法定資料保存規定。</li>
          <li><strong>當事人同意（Art. 6(1)(a)）：</strong>寄送產品更新通知或您主動選擇之選用功能（您得隨時撤回同意）。</li>
        </ul>

        <h3>5. 資料分享與次處理者（Sub-processors）</h3>
        <p>我們<strong>絕不販售（Sell）或為跨情境行為廣告而共享（Share）您的個人資料</strong>。僅於提供本服務之必要範圍內，委託受契約約束之第三方服務商處理（目前本機版未啟用雲端遙測與線上收款，正式啟用前將公告完整名單與區域）：</p>
        <ul>
          <li><strong>雲端基礎設施與遙測資料庫：</strong>待正式啟用線上遙測前公告（目前未啟用）</li>
          <li><strong>付款與訂閱服務商：</strong>待正式開通付費方案前公告（目前未啟用）</li>
          <li><strong>電子郵件與客服系統：</strong>澄星工作室支援信箱系統（<a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>）</li>
        </ul>
        <p>如涉及跨境資料傳輸（包括自 EEA／英國傳輸至台灣或其他地區），我們將採取適當防護措施，包括歐盟標準契約條款（SCCs）或等效法律機制。</p>

        <h3>6. 資料保留期限</h3>
        <ul>
          <li><strong>帳號與授權資料：</strong>於帳號存續期間保留；您申請刪除帳號後，將於 <strong>30 日內</strong>自活動資料庫永久刪除或匿名化，備份日誌將於 <strong>90 日內</strong>自動覆寫清除。</li>
          <li><strong>安全連線日誌：</strong>最長保留 <strong>90 日</strong>（除涉及資安事件調查必要者外）。</li>
          <li><strong>帳務與稅務憑證：</strong>依適用稅法與商業會計法規定保留（通常為 5 至 7 年）。</li>
        </ul>

        <h3>7. 您的隱私權與行使方式</h3>
        <p>您可隨時寄信至 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> 行使下列權利（我們將於驗證身分後於法定期限內回覆，原則上不超過 30 日）：</p>
        <ol>
          <li><strong>歐盟／英國（GDPR / UK GDPR）：</strong>查閱權、更正權、刪除權（被遺忘權）、限制處理權、資料可攜權、反對權，以及向當地資料保護主管機關申訴之權利。</li>
          <li><strong>美國加州（CCPA / CPRA）：</strong>知情權（知悉蒐集類別與來源）、刪除權、更正不實資訊權、選擇退出販售／共享權（<strong>本服務不販售亦不共享個人資訊，Does NOT sell or share personal information</strong>），以及行使權利不受歧視之權利。</li>
          <li>
            <strong>台灣《個人資料保護法》（第 3 條及第 8 條告知事項）：</strong>
            <ul>
              <li><strong>蒐集機關：</strong>澄星工作室（Yen-Che Lin）。</li>
              <li><strong>利用期間、地區、對象及方式：</strong>於上述目的存續期間及法定保存期限內，於台灣及本服務雲端伺服器所在地區，由我們與受託次處理者以自動化機器或其他非自動化方式利用。</li>
              <li><strong>當事人權利：</strong>得請求查詢或閱覽、製給複製本、補充或更正、停止蒐集／處理／利用、請求刪除。</li>
              <li><strong>自由選擇提供之影響：</strong>若您選擇不提供必要之帳號或帳務資料，可能無法啟用付費方案或接收專屬支援服務（不影響本機免費功能之基本使用，視版本設計而定）。</li>
            </ul>
          </li>
        </ol>

        <h3>8. 未成年人保護</h3>
        <p>本服務主要面向團隊與商業／專業開發者，不以未滿 16 歲（或當地法定數位同意年齡）之未成年人為對象，亦不刻意蒐集其個人資料。若發現誤蒐集情事，請聯繫 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>，我們將立即刪除。</p>

        <h3>9. 政策修訂與聯絡方式</h3>
        <p>如本政策有重大變更，我們將於網站公告或以電子郵件提前通知。如有任何隱私疑問或行使權利需求，請聯絡：</p>
        <ul>
          <li><strong>聯絡人：</strong>Yen-Che Lin（澄星工作室）</li>
          <li><strong>電子郵件：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a></li>
        </ul>
      </section>

      <section id="en-us">
        <h2>Part 2: English Version (Privacy Policy — Draft)</h2>
        <p>
          <strong>Status / Effective Date:</strong> Draft v0.1 (2026-12-09); official effective date will be announced prior to paid launch.<br>
          <strong>Data Controller / Operator:</strong> Yen-Che Lin (operating as 澄星工作室) ("we," "us," or "our")<br>
          <strong>Contact Email:</strong> <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a><br>
          <strong>Website:</strong> Official custom domain TBA (currently hosted on this static notice site)
        </p>
        <p>This Privacy Policy explains how we handle information when you use <strong>TokenTrim</strong> (including the TokenTrim CLI, local web reporting interface, and related online services, collectively the "Service"). TokenTrim is engineered with a <strong>Local-First</strong> architecture to minimize data collection and keep your raw operational content on your own device.</p>

        <h3>1. Local-First Data Boundary (What Stays Local vs. What Is Uploaded)</h3>
        <ul>
          <li><strong>Data That Stays Exclusively on Your Device:</strong> Your local folders, source files, rule configurations, prompts, model outputs, local cache entries (isolated by content hash fingerprint, date, and version), and third-party AI API keys remain on your device. TokenTrim does not write raw prompts/outputs to cache logs, does not persist API keys to disk, and does not transmit raw file contents or prompts to TokenTrim servers.</li>
          <li><strong>Usage Telemetry Uploaded to TokenTrim:</strong> When online reporting or quota tracking is enabled in future releases, TokenTrim uploads <strong>usage statistics only (zero raw content)</strong>, limited to structured counters and operational metadata (see Section 2). The current local CLI performs zero external uploads.</li>
        </ul>
        <p><em>Pre-Release Verification Requirement:</em> Prior to public online launch, every telemetry payload and error log schema must pass automated canary-token probing to confirm zero leakage of raw content, file names, local file paths, or personal identifiers.</p>

        <h3>2. Information We Collect and How We Use It</h3>
        <ol>
          <li><strong>Usage Telemetry (Non-Content Statistics):</strong> Aggregate and count-based metrics including model invocation counts, token usage totals, cache hit counts, rule bypass counts, human-escalation counts (e.g., missing source, budget cap reached, or verification failure), missed-alert risk flags, CLI/app version, OS type, plan tier, and an anonymized license/workspace identifier. Used to enforce plan quotas, generate usage summaries, and maintain reliability.</li>
          <li><strong>Account and Support Information:</strong> Email address, display/team name, license status, and support correspondence you send to <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>.</li>
          <li><strong>Billing and Tax Metadata:</strong> When paid plans launch, payment processing will be handled by a third-party payment processor (to be announced prior to checkout launch). We <strong>do not collect or store</strong> full credit card numbers or CVV codes. We receive only transaction IDs, subscription status, billing country, and invoice/tax records required for compliance.</li>
          <li><strong>Security &amp; Access Logs:</strong> Standard server metadata (IP address, timestamp, HTTP status code, error code) temporarily retained solely for abuse prevention, security monitoring, and debugging.</li>
        </ol>

        <h3>3. Third-Party AI Providers (Customer-Configured / BYOK)</h3>
        <p>TokenTrim follows a deterministic-first workflow (rules → content-fingerprint cache → model invocation only when necessary). When you configure TokenTrim to call a third-party AI provider (such as OpenAI, Anthropic, or Google Gemini):</p>
        <ul>
          <li>Requests are sent <strong>directly from your local device</strong> to the AI provider you select and do not pass through TokenTrim servers.</li>
          <li>You must explicitly configure and opt in to any external AI provider connection after reviewing the provider's data destination, purpose, and scope.</li>
          <li>Your relationship with that third-party provider is governed solely by your agreement with them and their privacy policy.</li>
        </ul>

        <h3>4. Legal Bases for Processing (EEA, UK, and Switzerland — GDPR)</h3>
        <ul>
          <li><strong>Performance of a Contract (Art. 6(1)(b)):</strong> Provisioning licenses, enforcing quotas, processing subscriptions, and providing support.</li>
          <li><strong>Legitimate Interests (Art. 6(1)(f)):</strong> Preventing abuse, securing infrastructure, and maintaining service reliability.</li>
          <li><strong>Legal Obligation (Art. 6(1)(c)):</strong> Retaining billing and tax records where legally required.</li>
          <li><strong>Consent (Art. 6(1)(a)):</strong> Optional communications or features (withdrawable at any time).</li>
        </ul>

        <h3>5. Data Sharing, Sub-processors, and International Transfers</h3>
        <p>We <strong>do NOT sell or share personal information</strong> (as defined under the CCPA/CPRA) for monetary value or cross-context behavioral advertising. Sub-processors (cloud infrastructure, telemetry region, and payment processor) will be disclosed prior to enabling online telemetry or paid billing. Where personal data is transferred internationally (including outside the EEA/UK), we rely on recognized safeguards such as the EU Standard Contractual Clauses (SCCs) or equivalent mechanisms.</p>

        <h3>6. Data Retention</h3>
        <ul>
          <li><strong>Account &amp; License Data:</strong> Retained while your account is active. Upon verified deletion request, active database records are permanently deleted or anonymized within <strong>30 days</strong>, and encrypted backups are overwritten within <strong>90 days</strong>.</li>
          <li><strong>Security Logs:</strong> Retained for up to <strong>90 days</strong>, unless required longer for active security incident investigation.</li>
          <li><strong>Billing &amp; Tax Records:</strong> Retained as required by applicable tax and accounting laws (typically 5–7 years).</li>
        </ul>

        <h3>7. Your Privacy Rights</h3>
        <p>To exercise any privacy right, email <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>. We respond to verified requests within 30 days (or shorter periods required by applicable law).</p>
        <ul>
          <li><strong>EEA / UK Residents (GDPR / UK GDPR):</strong> Right of access, rectification, erasure, restriction of processing, data portability, objection, and the right to lodge a complaint with your local supervisory authority.</li>
          <li><strong>California Residents (CCPA / CPRA):</strong> Right to know, delete, correct inaccurate personal information, opt out of sale/sharing (<strong>we do NOT sell or share personal information</strong>), and right to non-discrimination.</li>
          <li><strong>Taiwan Residents (Taiwan PDPA):</strong> Right to inquire/review, request copies, supplement/correct, demand cessation of collection/processing/use, and request deletion under Article 3 of Taiwan's Personal Data Protection Act.</li>
        </ul>

        <h3>8. Children's Privacy</h3>
        <p>The Service is intended for business teams and adult professionals and is not directed to individuals under 16 (or the applicable age of digital consent). If you believe we inadvertently collected data from a minor, contact <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> for immediate deletion.</p>

        <h3>9. Changes and Contact</h3>
        <p>We will notify you of material changes via website notice or email before they take effect.<br>
        <strong>Contact:</strong> Yen-Che Lin | <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a></p>
      </section>
    </article>"""

    return _page_shell(
        title="隱私權政策草案 — TokenTrim",
        description="TokenTrim 隱私權政策草案（中英雙語），說明本機優先、零原文上傳資料邊界與用戶隱私權。",
        active_href="privacy.html",
        body_html=body,
    )


def _build_terms() -> str:
    body = """    <section class="doc-head">
      <div class="wrap">
        <span class="pill pill-amber">v0.1 草案（2026-12-09）</span>
        <h1 style="margin-top:10px;">服務條款與最終使用者授權協議 / Terms of Service &amp; EULA</h1>
        <div class="doc-meta">
          <span><strong>服務提供者：</strong>澄星工作室（對外署名：Yen-Che Lin）</span>
          <span><strong>客服與法務信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a></span>
          <span><strong>定價狀態：</strong><a href="pricing.html">定價待公布</a></span>
        </div>
        <div class="lang-jump">
          <a class="btn" href="#zh-tw">繁體中文版</a>
          <a class="btn" href="#en-us">English Version</a>
        </div>
        <div class="notice">
          <strong>草案說明：</strong>本條款為 v0.1 草案，正式生效日期、收款服務商與付費方案價格將於公開收費前補齊公告。
        </div>
      </div>
    </section>

    <article class="wrap doc-body">
      <section id="zh-tw">
        <h2>第一部分：繁體中文版（服務條款與 EULA）</h2>
        <p>
          <strong>生效日期：</strong>草案版本（2026-12-09），正式生效日將於公開收費前公告<br>
          <strong>服務提供者：</strong>澄星工作室（對外署名：Yen-Che Lin，以下簡稱「我們」）<br>
          <strong>聯絡信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>
        </p>
        <p>請於下載、安裝或使用 <strong>TokenTrim</strong>（包含 CLI 命令列工具、本機網頁報告介面、規則引擎與線上計額服務，以下合稱「本服務」）前詳細閱讀本《服務條款與最終使用者授權協議》（以下簡稱「本條款」）。您安裝、註冊或使用本服務，即表示您同意受本條款約束；若您代表公司或團隊使用，您聲明並保證您有權代表該組織接受本條款。</p>

        <h3>1. 授權範圍與可接受使用政策（EULA &amp; AUP）</h3>
        <ol>
          <li><strong>有限授權：</strong>在您遵守本條款並按期支付適用費用（如有）的前提下，我們授予您一項非獨佔、不可轉讓、不可再授權、可撤銷之有限權利，供您於授權方案限額內下載、安裝及使用本服務。</li>
          <li>
            <strong>禁止行為（AUP）：</strong>您不得，亦不得允許第三方：
            <ul>
              <li>對本服務進行逆向工程、反編譯、反組譯或試圖擷取原始碼（除強制法規明確允許之範圍外）；</li>
              <li>規避、篡改或繞過方案限額、授權驗證或用量遙測機制；</li>
              <li>未經書面許可轉售、出租、分時共享帳號或將本服務封裝為競品轉提供第三方；</li>
              <li>利用本服務從事違法活動、侵害智慧財產權、散播惡意軟體或干擾系統正常運作。</li>
            </ul>
          </li>
          <li><strong>違規處置：</strong>如您違反本條款，我們有權立即暫停或終止您的授權與帳號存取；因重大違規遭終止者，恕不退還已支付費用（強制法規另有規定者除外）。</li>
        </ol>

        <h3>2. 服務定位、無保證省 Token 比例與人工覆核邊界</h3>
        <ol>
          <li><strong>無保證節省比例（No Guaranteed Savings）：</strong>TokenTrim 透過「規則先行 → 內容指紋快取 → 必要時才呼叫模型」之機制協助團隊管理重複自動化流程之 Token 消耗。<strong>實際節省幅度高度取決於您的工作流架構、資料變動頻率、規則與快取設定及外部模型計費方式，我們不保證任何特定比例、金額或固定水準之 Token 降幅。</strong>我們對外揭露之任何基準數據僅代表特定公開測試條件下之實測結果，不構成對您使用成效之明示或默示保證。</li>
          <li><strong>強制轉交人工機制與 Human-in-the-Loop 責任：</strong>當輸入來源缺失、超過您設定之預算上限、或規則／驗收檢查未通過時，本服務依設計將任務標記並轉交人工處理（不計入節省成效）。本服務產出之分析摘要、省錢報告與漏報風險提示<strong>僅供作業輔助參考，不構成任何法律、財務、會計、稅務、醫療或合規認證意見</strong>。涉及關鍵營運決策或對外交付之結果，您須自行執行人工覆核（Human-in-the-Loop）並負最終責任。</li>
          <li><strong>輸入安全與提示詞注入防範邊界：</strong>本服務採取將外部輸入視同純資料而非指令之防禦設計，並將本機快取以內容指紋、日期及版本隔離；然軟體安全無法保證防範一切未知或零日攻擊。您須自行審慎控管指定資料夾之來源可信度、本機作業系統安全及第三方 AI 模型權限。</li>
        </ol>

        <h3>3. 第三方 AI 服務與 AI 透明度義務</h3>
        <ol>
          <li><strong>自備模型（BYOK）與第三方條款：</strong>本服務可與您自行設定之第三方 AI 模型供應商銜接，該等服務之可用性、準確性、API 費用及服務條款概由各供應商負責，與我們無涉。</li>
          <li><strong>歐盟 AI 法案（EU AI Act）第 50 條合規分工：</strong>TokenTrim 本身係確定性規則引擎、快取與用量統計工具。若您透過本服務串接生成式 AI 並向自然人提供互動介面或對外發布合成內容，您作為 AI 系統部署者（Deployer）應自行履行適用之 AI 互動告知、機器可讀標記與可見揭露義務。</li>
        </ol>

        <h3>4. 方案、費用與自動續訂</h3>
        <ol>
          <li><strong>免費版與付費版：</strong>本服務規劃提供免費限額方案及進階付費方案，具體限額與價格以官方<a href="pricing.html">定價頁（目前定價待公布）</a>結帳前所載為準。</li>
          <li><strong>自動續訂與取消：</strong>未來付費訂閱預設於每一計費週期屆滿時自動續訂，除非您於下一計費日之前透過帳號管理頁或付款處理商（待正式收費前公告）之清晰取消路徑完成取消。取消將於當前已付費週期結束時生效。</li>
          <li><strong>價格調整：</strong>若我們調整續訂價格，將於生效前至少 30 日以電子郵件或站內公告通知您；您可於新價格生效前取消續訂。</li>
          <li><strong>退費與法定撤回權：</strong>相關規則詳見本服務之<a href="refund.html">《退費與訂閱取消政策（草案）》</a>，該政策構成本條款之一部分。</li>
        </ol>

        <h3>5. 智慧財產權與開源元件</h3>
        <ol>
          <li><strong>本服務權利：</strong>TokenTrim 之軟體、介面設計、商標與文件之一切智慧財產權均歸我們或授權人所有。提及 OpenAI、Anthropic、Google Gemini 等第三方名稱僅為指示性相容說明，不代表任何聯名、贊助或隸屬關係。</li>
          <li><strong>客戶資料所有權：</strong>您保有您本機檔案、自訂規則與合法產出物之一切權利。</li>
          <li><strong>開源軟體聲明：</strong>本服務可能包含依 MIT、Apache-2.0、BSD 等許可授權之開源元件，其完整版權與授權文本載於軟體內「關於／開源授權聲明（Third-Party Licenses）」或隨附說明文件。</li>
        </ol>

        <h3>6. 免責聲明與責任限制</h3>
        <ol>
          <li><strong>依現況提供（AS IS）：</strong>在適用法律允許之最大範圍內，本服務係依「現況（AS IS）」及「現有（AS AVAILABLE）」基礎提供，不附帶任何明示或默示擔保，包括但不限於適銷性、特定目的適用性、不中斷、無錯誤或零漏報之擔保。</li>
          <li><strong>間接損害排除：</strong>在法律允許之最大範圍內，我們對任何利潤損失、資料遺失、業務中斷、第三方 AI 帳單超支或間接、附帶、衍生性損害不負賠償責任。</li>
          <li><strong>賠償責任上限：</strong>就因本服務或本條款所生之一切請求，我們之累積賠償總額上限<strong>不超過爭議事由發生前 12 個月（草案預設）內您就本服務實際支付予我們之費用總額</strong>；若您使用免費方案，則以法律允許之最低限度（或新台幣 0 元 / USD $0）為限。</li>
        </ol>

        <h3>7. 準據法、爭議解決與條款修訂</h3>
        <ol>
          <li><strong>準據法與管轄：</strong>本條款以中華民國（台灣）法律為準據法（不適用衝突法原則），因本條款所生之爭議，雙方同意優先誠信協商；協商不成時，除適用消費者保護強制法規另有規定外，以台灣台北地方法院為第一審管轄法院。</li>
          <li><strong>修訂通知：</strong>我們得視營運或法規需求修訂本條款，重大變更將於生效前提前通知；您於生效日後繼續使用本服務，即視為同意修訂內容。</li>
        </ol>
      </section>

      <section id="en-us">
        <h2>Part 2: English Version (Terms of Service &amp; EULA — Draft)</h2>
        <p>
          <strong>Status / Effective Date:</strong> Draft v0.1 (2026-12-09); official effective date will be announced prior to paid launch.<br>
          <strong>Service Provider:</strong> Yen-Che Lin (operating as 澄星工作室) ("we," "us," or "our")<br>
          <strong>Contact Email:</strong> <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>
        </p>
        <p>By downloading, installing, or using <strong>TokenTrim</strong> (including the CLI, local web reporting interface, rule engine, and online metering services, collectively the "Service"), you agree to these Terms of Service and End User License Agreement ("Terms"). If you use the Service on behalf of an organization, you represent that you have authority to bind that organization.</p>

        <h3>1. License Grant &amp; Acceptable Use Policy (EULA &amp; AUP)</h3>
        <ol>
          <li><strong>Limited License:</strong> Subject to your compliance with these Terms and timely payment of applicable fees, we grant you a limited, non-exclusive, non-transferable, non-sublicensable, revocable license to install and use the Service within your plan limits.</li>
          <li><strong>Prohibited Conduct:</strong> You shall not (and shall not permit others to): (a) reverse engineer, decompile, or disassemble the Service except as permitted by mandatory law; (b) bypass quotas, license enforcement, or telemetry controls; (c) resell, rent, share accounts, or repackage the Service as a competing offering; or (d) use the Service for unlawful, infringing, or abusive purposes.</li>
          <li><strong>Suspension &amp; Termination:</strong> We may suspend or terminate access immediately for material breach. Terminations due to breach are non-refundable unless required by mandatory law.</li>
        </ol>

        <h3>2. No Guaranteed Savings, Human-in-the-Loop, and Security Boundaries</h3>
        <ol>
          <li><strong>No Guaranteed Token Savings:</strong> TokenTrim combines deterministic rules, content-fingerprint caching, and conditional model calls to help teams manage repetitive AI automation workflows. <strong>Actual token or cost reductions vary materially depending on your workflows, input volatility, rules, cache hit rates, and third-party model pricing. We do NOT guarantee any specific percentage or amount of savings.</strong> Any published benchmark reflects only the documented test conditions and is not a promise of future results.</li>
          <li><strong>Mandatory Human Escalation &amp; Professional Disclaimer:</strong> Where source data is missing, budgets are exceeded, or verification checks fail, the Service is designed to escalate to human review rather than claiming token savings. Reports, risk flags, and savings summaries are provided <strong>for operational assistance only and do not constitute legal, financial, accounting, tax, medical, or compliance advice</strong>. You remain solely responsible for human-in-the-loop verification of business-critical outputs.</li>
          <li><strong>Input-as-Data Security Boundary:</strong> Although TokenTrim treats untrusted inputs as data rather than instructions and isolates caches by content fingerprint, date, and version, no software guarantees immunity from all security threats. You remain responsible for vetting input sources, securing your local machine, and managing third-party API permissions.</li>
        </ol>

        <h3>3. Third-Party AI Providers &amp; EU AI Act Allocation</h3>
        <ol>
          <li><strong>BYOK / Third-Party Providers:</strong> Any external AI model provider you connect (e.g., OpenAI, Anthropic, Google Gemini) is governed solely by your contract with that provider. We are not responsible for third-party availability, accuracy, or API charges.</li>
          <li><strong>EU AI Act Art. 50:</strong> TokenTrim itself is a deterministic orchestration, caching, and usage-reporting tool. If you connect generative AI models to interact with natural persons or publish synthetic outputs, you—as the deployer—are solely responsible for applicable transparency, machine-readable marking, and visible disclosure obligations.</li>
        </ol>

        <h3>4. Plans, Billing, and Auto-Renewal</h3>
        <ol>
          <li><strong>Free &amp; Paid Tiers:</strong> Features, quotas, and pricing will be published on the <a href="pricing.html">Pricing Page (Pricing TBA)</a> prior to checkout.</li>
          <li><strong>Auto-Renewal &amp; Cancellation:</strong> Future paid subscriptions automatically renew at the end of each billing cycle unless canceled before the renewal date via account settings or our designated payment processor (to be announced prior to paid launch). Cancellation takes effect at the end of the current paid period.</li>
          <li><strong>Price Changes:</strong> We will provide at least 30 days' advance notice of any renewal price increase; you may cancel before the new rate applies.</li>
          <li><strong>Refunds:</strong> Refunds and statutory withdrawal rights are governed by our <a href="refund.html">Refund &amp; Cancellation Policy (Draft)</a>, incorporated herein by reference.</li>
        </ol>

        <h3>5. Intellectual Property &amp; Open Source</h3>
        <ol>
          <li><strong>Ownership:</strong> All intellectual property rights in TokenTrim belong to us or our licensors. References to third-party platforms or AI providers are for nominative compatibility description only and imply no affiliation or endorsement.</li>
          <li><strong>Your Content:</strong> You retain all rights to your local files, custom rules, and lawful outputs.</li>
          <li><strong>Open-Source Components:</strong> Third-party open-source licenses (e.g., MIT, Apache-2.0, BSD), where applicable, are listed in the accompanying Third-Party Licenses notice.</li>
        </ol>

        <h3>6. Disclaimers &amp; Limitation of Liability</h3>
        <ol>
          <li><strong>AS IS:</strong> TO THE MAXIMUM EXTENT PERMITTED BY LAW, THE SERVICE IS PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT WARRANTIES OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, NON-INFRINGEMENT, OR ZERO MISSED ALERTS.</li>
          <li><strong>Exclusion of Consequential Damages:</strong> TO THE MAXIMUM EXTENT PERMITTED BY LAW, WE SHALL NOT BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL, OR PUNITIVE DAMAGES, LOST PROFITS, DATA LOSS, OR THIRD-PARTY AI API OVERAGES.</li>
          <li><strong>Liability Cap:</strong> OUR TOTAL AGGREGATE LIABILITY ARISING OUT OF OR RELATED TO THE SERVICE SHALL NOT EXCEED THE TOTAL FEES ACTUALLY PAID BY YOU FOR THE SERVICE IN THE 12 MONTHS (DRAFT DEFAULT) PRECEDING THE EVENT GIVING RISE TO LIABILITY (OR USD $0 / THE MINIMUM PERMITTED BY LAW FOR FREE TIER USERS).</li>
        </ol>

        <h3>7. Governing Law &amp; Changes</h3>
        <p>These Terms are governed by the laws of Taiwan (R.O.C.), excluding conflict-of-law principles, without depriving consumers of mandatory protections under their local law. Subject to mandatory consumer jurisdiction rules, disputes shall be submitted to the Taiwan Taipei District Court as the court of first instance. Material updates will be notified in advance; continued use after the effective date constitutes acceptance.</p>
      </section>
    </article>"""

    return _page_shell(
        title="服務條款與 EULA 草案 — TokenTrim",
        description="TokenTrim 服務條款與最終使用者授權協議草案（中英雙語）。",
        active_href="terms.html",
        body_html=body,
    )


def _build_refund() -> str:
    body = """    <section class="doc-head">
      <div class="wrap">
        <span class="pill pill-amber">v0.1 草案（2026-12-09）・首購 7 日退費草案</span>
        <h1 style="margin-top:10px;">退費與訂閱取消政策 / Refund &amp; Cancellation Policy</h1>
        <div class="doc-meta">
          <span><strong>服務提供者：</strong>澄星工作室（對外署名：Yen-Che Lin）</span>
          <span><strong>退費與客服信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a></span>
          <span><strong>定價狀態：</strong><a href="pricing.html">定價待公布</a></span>
        </div>
        <div class="lang-jump">
          <a class="btn" href="#zh-tw">繁體中文版</a>
          <a class="btn" href="#en-us">English Version</a>
        </div>
        <div class="notice">
          <strong>草案說明：</strong>本政策為 v0.1 草案，商業首購退費天數暫訂為 <strong>7 日（草案）</strong>。目前尚未開放付費結帳；正式收款商、帳務入口與歐盟撤回按鈕網址（如開放歐盟 B2C）將於啟用收費前公告補齊。
        </div>
      </div>
    </section>

    <article class="wrap doc-body">
      <section id="zh-tw">
        <h2>第一部分：繁體中文版（退費與訂閱取消政策）</h2>
        <p>
          <strong>生效日期：</strong>草案版本（2026-12-09），正式生效日將於公開收費前公告<br>
          <strong>服務提供者：</strong>澄星工作室（對外署名：Yen-Che Lin）<br>
          <strong>聯絡信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>
        </p>
        <p>本政策說明 <strong>TokenTrim</strong> 付費訂閱（<a href="pricing.html">定價待公布</a>）之取消方式、退費條件，以及歐盟與台灣消費者依法享有之撤回權或解除權規定。</p>

        <h3>1. 免費方案與隨時取消自動續訂</h3>
        <ol>
          <li><strong>免費體驗優先：</strong>我們建議您在升級付費方案前，先使用免費限額方案確認本機相容性與工作流適用度。</li>
          <li><strong>清晰無阻礙之取消路徑：</strong>未來付費上線後，您可隨時透過帳務管理入口（待正式開通收費前公告）或寄信至 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> 申請取消自動續訂，<strong>不收取任何解約手續費，亦不設置阻礙取消之暗黑介面（Dark Patterns）</strong>。</li>
          <li><strong>取消生效時點：</strong>取消後，您仍可持續使用付費功能至當前已付費計費週期結束為止，次一週期起停止扣款並自動降回免費方案。</li>
        </ol>

        <h3>2. 商業首購退費與續訂原則</h3>
        <ol>
          <li><strong>首購鑑賞退費（草案）：</strong>首次購買 TokenTrim 付費方案之客戶，得於付款日起 <strong>7 日內（草案）</strong>來信 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> 申請全額退費；惟若系統記錄顯示於該期間內有明顯異常濫用、大規模超額耗用或違反《服務條款》行為者，我們保留核實並拒絕退費之權利（強制消費者保護法另有規定者除外）。</li>
          <li><strong>續訂週期：</strong>除適用強制法律規定或屬本公司系統錯誤導致重複扣款外，已進入之自動續訂週期原則上不提供部分期間按比例退費（Pro-rated Refund）；請務必於續訂日前完成取消。</li>
          <li><strong>重複扣款與帳務錯誤：</strong>若因系統或付款商異常造成重複扣款，經查證屬實後將於 5–10 個工作天內全額原路退還。</li>
          <li><strong>違規停權：</strong>因違反《服務條款》AUP（如逆向工程、繞過限額、違法使用）遭停權終止者，不適用退費。</li>
        </ol>

        <h3>3. 歐盟消費者 14 天法定撤回權與線上「撤回按鈕」（EU B2C 專用條款）</h3>
        <div class="notice">
          <strong>適用範圍提示：</strong>若 TokenTrim 採<strong>純 B2B（僅限企業／商業團隊）</strong>銷售，結帳頁須要求確認商業身分並得豁免本條；若開放<strong>歐盟自然人消費者（B2C）</strong>購買，則必須強制適用以下符合 <strong>Directive (EU) 2023/2673 第 11a 條（2026-06-19 生效）</strong>之規範：
        </div>
        <ol>
          <li><strong>14 天法定撤回權：</strong>歐盟自然人消費者自契約成立日起 14 日內，有權無須說明理由撤回遠距契約並獲全額退費。</li>
          <li><strong>線上「撤回契約」按鈕（Withdrawal Function）：</strong>若開放歐盟 B2C 購買，我們將於網站及帳號頁持續提供清晰標示之<strong>「撤回契約（Withdraw from contract here）」</strong>入口（待正式開通歐盟 B2C 收費前公告網址）。您點擊並填入必要訂單資訊後，經由「確認撤回（Confirm withdrawal）」按鈕提交，系統將<strong>立即自動寄送含提交日期與時間戳之電子郵件耐久媒介確認函</strong>。</li>
          <li><strong>立即開通與撤回權豁免告知：</strong>若您選擇於 14 天撤回期間屆滿前立即開通並使用非有形媒介數位內容／授權，我們將於結帳前請您明確勾選同意立即履約並確認知悉因此喪失法定撤回權。</li>
        </ol>

        <h3>4. 台灣消費者保護法告知事項（台灣 B2C 專用條款）</h3>
        <p>依台灣《消費者保護法》第 19 條及《通訊交易解除權合理例外情事適用準則》第 2 條第 5 款規定，<strong>「非以有形媒介提供之數位內容或一經提供即為完成之線上服務，經消費者事先同意始提供者」</strong>，不適用 7 日無條件解除權。若您以台灣個人消費者身分購買並於結帳前勾選同意立即開通，即受前述合理例外規定拘束；如未事先告知並取得同意，仍依法保障您之 7 日解除權。</p>

        <h3>5. 退費申請方式、付款商處理與爭議款項（Chargeback）</h3>
        <ol>
          <li><strong>申請流程：</strong>請提供註冊 Email、訂單編號及付款日期寄至 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>（或透過未來付款服務商訂單收據連結提出）。</li>
          <li><strong>付款商（MoR）退費：</strong>若本服務未來透過 Merchant of Record（待正式收費前公告）收款，該平台作為名義銷售商將依其結帳收據與法定稅務規則執行原路退刷與稅款沖銷；退費核准後通常需 <strong>5–10 個工作天</strong>入帳（視發卡行而定）。</li>
          <li><strong>爭議拒付：</strong>若您對帳單有任何疑問，請優先聯繫 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> 協助處理；未經溝通之惡意拒付（Chargeback）可能導致帳號授權立即暫停。</li>
        </ol>
      </section>

      <section id="en-us">
        <h2>Part 2: English Version (Refund &amp; Cancellation Policy — Draft)</h2>
        <p>
          <strong>Status / Effective Date:</strong> Draft v0.1 (2026-12-09); official effective date will be announced prior to paid launch.<br>
          <strong>Service Provider:</strong> Yen-Che Lin (operating as 澄星工作室)<br>
          <strong>Contact Email:</strong> <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>
        </p>
        <p>This policy sets out how future paid subscriptions for <strong>TokenTrim</strong> (<a href="pricing.html">Pricing TBA</a>) can be canceled or refunded, including mandatory statutory consumer rights where applicable.</p>

        <h3>1. Free Tier &amp; Hassle-Free Cancellation</h3>
        <ol>
          <li><strong>Try Free First:</strong> We encourage all teams to evaluate TokenTrim on the Free tier before upgrading.</li>
          <li><strong>Clear Cancellation Path:</strong> Once paid plans launch, you may cancel auto-renewal at any time through our billing portal (URL to be announced prior to launch) or by emailing <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>. We charge no cancellation fees and do not use dark patterns to obstruct cancellation.</li>
          <li><strong>Effect of Cancellation:</strong> Your paid features remain active until the end of your current paid billing period, after which your subscription will not renew and will revert to the Free tier.</li>
        </ol>

        <h3>2. Commercial Refund Policy</h3>
        <ol>
          <li><strong>First-Time Purchase Refund Window (Draft):</strong> New paid subscribers may request a full refund within <strong>7 days (draft)</strong> of initial purchase by contacting <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>, provided there is no abusive usage, quota circumvention, or breach of our Terms of Service (subject to mandatory consumer laws).</li>
          <li><strong>Renewals:</strong> Except where required by mandatory law or in cases of billing error/duplicate charges, renewal payments are non-refundable and we do not issue partial pro-rated refunds for unused billing days. Please cancel before your renewal date.</li>
          <li><strong>Duplicate or Erroneous Charges:</strong> Verified duplicate or system-error charges will be refunded in full to the original payment method within 5–10 business days.</li>
          <li><strong>Termination for Breach:</strong> Accounts suspended or terminated for violating our Acceptable Use Policy are not eligible for refunds.</li>
        </ol>

        <h3>3. EU Consumer 14-Day Right of Withdrawal &amp; Online Withdrawal Button (EU B2C Only)</h3>
        <p><em>Applicability Note:</em> Pure B2B contracts (business/team buyers verified at checkout) are exempt from EU consumer withdrawal rights. If TokenTrim is sold to EU individual consumers (B2C), the following rules compliant with <strong>Directive (EU) 2023/2673 Article 11a (in force since June 19, 2026)</strong> apply:</p>
        <ol>
          <li><strong>14-Day Right of Withdrawal:</strong> EU consumers may withdraw from a distance contract within 14 days of conclusion without giving any reason.</li>
          <li><strong>Dedicated Online Withdrawal Function:</strong> If EU B2C checkout is offered, a clearly labeled <strong>"Withdraw from contract here"</strong> link (URL to be announced prior to EU B2C launch) will be continuously accessible on our website and account page. After entering your order details and selecting <strong>"Confirm withdrawal"</strong>, we will <strong>immediately send an automated confirmation on a durable medium (email) stating the date and time of submission</strong>.</li>
          <li><strong>Immediate Digital Performance Waiver:</strong> If you request immediate access to digital content/services before the 14-day period expires, checkout requires your prior express consent and acknowledgment that you thereby lose your statutory right of withdrawal once performance begins.</li>
        </ol>

        <h3>4. Taiwan Consumer Protection Notice (Taiwan B2C Only)</h3>
        <p>Under Article 19 of Taiwan's Consumer Protection Act and Article 2(5) of the Regulations on Reasonable Exceptions to Rescission Rights for Distance Sales, digital content not supplied on a tangible medium or online services completed upon provision are exempt from the 7-day statutory cooling-off period <strong>only if</strong> conspicuously disclosed and expressly consented to by the consumer prior to purchase.</p>

        <h3>5. How to Request a Refund &amp; Payment Processor Rules</h3>
        <ol>
          <li><strong>How to Submit:</strong> Email <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a> with your account email, order/invoice ID, and purchase date (or use the receipt link provided by our designated payment processor once paid plans launch).</li>
          <li><strong>Merchant of Record / Processor Timing:</strong> Where purchases are processed via a Merchant of Record (to be announced prior to launch), refunds and associated VAT/GST/sales tax adjustments are issued by the MoR to your original payment method. Approved refunds typically settle within <strong>5–10 business days</strong>, depending on your card issuer.</li>
          <li><strong>Chargebacks:</strong> Please contact us first to resolve any billing issue promptly. Fraudulent or uncommunicated chargebacks may result in immediate license suspension.</li>
        </ol>
      </section>
    </article>"""

    return _page_shell(
        title="退費與訂閱取消政策草案 — TokenTrim",
        description="TokenTrim 退費與訂閱取消政策草案（7 日首購退費草案、EU 與台灣消費者保護告知）。",
        active_href="refund.html",
        body_html=body,
    )


def _build_support(pyz_sha256: str) -> str:
    body = f"""    <section class="doc-head">
      <div class="wrap">
        <span class="pill pill-jade">支援與安全聯絡</span>
        <h1 style="margin-top:10px;">技術支援與資安回報 / Support &amp; Security</h1>
        <div class="doc-meta">
          <span><strong>負責人／營運主體：</strong>Yen-Che Lin（澄星工作室）</span>
          <span><strong>統一聯絡信箱：</strong><a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a></span>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="wrap">
        <div class="grid-2">
          <div class="card">
            <h3>一般技術支援與使用諮詢</h3>
            <p>使用 CLI、規則設定、本機 HTML 報告或快取檢核時遇到疑問，請來信 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>，信件主旨請標註 <code>[TokenTrim Support]</code>。</p>
            <p style="margin-top:10px;"><strong>重要提醒：</strong>來信請<strong>勿夾帶您的原始機密檔案或 API 金鑰</strong>，僅需提供作業系統、Python 版本、執行的指令參數與脫敏後的錯誤訊息即可。</p>
          </div>
          <div class="card">
            <h3>資安漏洞與隱私外洩回報（Security Disclosure）</h3>
            <p>若您發現任何潛在安全問題（例如快取隔離繞過、HTML 轉義漏洞、異常外連或原文外洩疑慮），請以主旨 <code>[TokenTrim Security]</code> 寄信至 <a href="mailto:novacraftlabs.tw@gmail.com">novacraftlabs.tw@gmail.com</a>。</p>
            <p style="margin-top:10px;">我們採負責任揭露原則，將於確認收件後優先排查並回覆修復進度。</p>
          </div>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="wrap">
        <div class="section-head">
          <h2 class="section-title">常見結束碼與快速排查</h2>
          <p class="section-sub">所有異常情境均採 Fail-Closed，絕不誤報「無新事」</p>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>結束碼</th>
                <th>狀態</th>
                <th>說明與建議處置</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><code>0</code></td>
                <td><span class="pill pill-jade">render</span></td>
                <td>全部指定來源皆命中當日已驗證快取並通過規則檢核，零模型呼叫產出報告。</td>
              </tr>
              <tr>
                <td><code>2</code></td>
                <td><span class="pill pill-vermilion">review</span></td>
                <td>正常的安全攔截：包含冷啟動無快取、跨日／改字失效、檔案缺失、亂碼、超出讀取預算、外部符號連結或疑似指令注入。請開啟 HTML 報告查看「待人工覆核清單」。</td>
              </tr>
              <tr>
                <td><code>1</code></td>
                <td><span class="pill pill-amber">參數錯誤</span></td>
                <td>CLI 參數或日期格式（需 <code>YYYY-MM-DD</code>）錯誤，請依終端白話提示修正參數。</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="wrap">
        <div class="section-head">
          <h2 class="section-title">本機完整性與離線自驗指令</h2>
          <p class="section-sub">不需連網即可在本機驗證下載檔與版本</p>
        </div>
        <div class="notice">
          <strong>版本狀態：</strong>目前公開提供 <strong>測試版 v0.1</strong>（<a href="downloads/tokentrim.pyz" download="tokentrim.pyz">tokentrim.pyz</a>），執行前請先於本機核對下方 SHA-256 校驗指紋。
        </div>
        <pre><code># 確認版本
./tokentrim.pyz --version

# 驗證測試版 v0.1 的 SHA-256 指紋
shasum -a 256 tokentrim.pyz
# {pyz_sha256}  tokentrim.pyz

# 離線查看內建規則
./tokentrim.pyz rules</code></pre>
      </div>
    </section>"""

    return _page_shell(
        title="支援與安全聯絡 — TokenTrim",
        description="TokenTrim 支援與資安回報聯絡方式（Yen-Che Lin，novacraftlabs.tw@gmail.com）與本機排查指南。",
        active_href="support.html",
        body_html=body,
    )


def build_site(project_root: Path) -> None:
    docs = project_root / "docs"
    downloads = docs / "downloads"
    examples = docs / "examples"
    downloads.mkdir(parents=True, exist_ok=True)
    examples.mkdir(parents=True, exist_ok=True)

    pyz_src = project_root / "tokentrim.pyz"
    readme_src = project_root / "README.md"
    if not pyz_src.is_file():
        raise FileNotFoundError(f"找不到 {pyz_src}，請先執行 scripts/build_cli.py")

    shutil.copy2(pyz_src, downloads / "tokentrim.pyz")
    shutil.copy2(readme_src, downloads / "README.md")

    for name in ("report.html", "report_review.html", "weekly.html"):
        src = project_root / "sample_output" / name
        if not src.is_file():
            raise FileNotFoundError(f"找不到範例報告 {src}")
        shutil.copy2(src, examples / name)

    pyz_bytes = pyz_src.read_bytes()
    pyz_sha256 = hashlib.sha256(pyz_bytes).hexdigest()
    pyz_size = len(pyz_bytes)

    pages = {
        "index.html": _build_index(pyz_sha256, pyz_size),
        "pricing.html": _build_pricing(),
        "privacy.html": _build_privacy(),
        "terms.html": _build_terms(),
        "refund.html": _build_refund(),
        "support.html": _build_support(pyz_sha256),
    }

    for filename, content in pages.items():
        (docs / filename).write_text(content, encoding="utf-8")

    print(f"Built {len(pages)} pages in {docs} (tokentrim.pyz sha256={pyz_sha256[:12]}...)")


if __name__ == "__main__":
    build_site(Path(__file__).resolve().parent.parent)
