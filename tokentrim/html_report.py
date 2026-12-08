"""Offline minimalist HTML report generator (簡約極致風 / Ma-Koushi aesthetic)."""

from __future__ import annotations

from typing import Any

from .rules import RULES
from .security import safe_html_escape as esc, safe_json_for_script

_CSP = (
    "default-src 'none'; "
    "style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; "
    "img-src 'self' data:; "
    "base-uri 'none'; "
    "form-action 'none';"
)

_CSS = """
:root {
  --bg: #FAF9F6;
  --surface: #FFFFFF;
  --surface-subtle: #F4F2EC;
  --border: #E7E5E0;
  --border-strong: #D6D3CB;
  --ink: #18181B;
  --ink-2: #57534E;
  --ink-3: #78716C;
  --jade: #0F766E;
  --jade-bg: #F0FDFA;
  --jade-border: #CCFBF1;
  --vermilion: #B42318;
  --vermilion-bg: #FEF3F2;
  --vermilion-border: #FECDCA;
  --amber: #B45309;
  --amber-bg: #FFFBEB;
  --amber-border: #FDE68A;
  --radius: 10px;
  --font-sans: "PingFang TC", "Noto Sans TC", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}
.page {
  max-width: 1040px;
  margin: 0 auto;
  padding: 36px 24px 64px;
}
.header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding-bottom: 24px;
  border-bottom: 1px solid var(--border);
}
.brand {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.brand-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.mark {
  width: 10px;
  height: 10px;
  border-radius: 2px;
  background: var(--vermilion);
  display: inline-block;
}
.title {
  margin: 0;
  font-size: 22px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.subtitle {
  color: var(--ink-2);
  font-size: 13px;
}
.badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--ink-2);
}
.pill-jade {
  background: var(--jade-bg);
  border-color: var(--jade-border);
  color: var(--jade);
}
.pill-vermilion {
  background: var(--vermilion-bg);
  border-color: var(--vermilion-border);
  color: var(--vermilion);
}
.pill-amber {
  background: var(--amber-bg);
  border-color: var(--amber-border);
  color: var(--amber);
}
.steps {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 20px;
}
.step {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 12px 14px;
  display: flex;
  gap: 10px;
  align-items: baseline;
}
.step-num {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-3);
  font-weight: 600;
}
.step-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink);
}
.step-desc {
  font-size: 12px;
  color: var(--ink-3);
}
.verdict {
  margin-top: 20px;
  padding: 16px 20px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--surface);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.verdict-jade {
  border-left: 3px solid var(--jade);
}
.verdict-vermilion {
  border-left: 3px solid var(--vermilion);
  background: var(--vermilion-bg);
  border-color: var(--vermilion-border);
  border-left-color: var(--vermilion);
}
.verdict-title {
  font-size: 15px;
  font-weight: 600;
  margin: 0 0 2px;
}
.verdict-reason {
  margin: 0;
  font-size: 13px;
  color: var(--ink-2);
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
  margin-top: 20px;
}
.kpi {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
}
.kpi-label {
  font-size: 12px;
  color: var(--ink-3);
  margin-bottom: 6px;
}
.kpi-value {
  font-size: 24px;
  font-weight: 600;
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}
.kpi-sub {
  margin-top: 6px;
  font-size: 11px;
  color: var(--ink-3);
}
.kpi-jade .kpi-value { color: var(--jade); }
.kpi-vermilion .kpi-value { color: var(--vermilion); }
.kpi-amber .kpi-value { color: var(--amber); }

.section {
  margin-top: 28px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px 22px;
}
.section-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.section-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
}
.section-meta {
  font-size: 12px;
  color: var(--ink-3);
}
.report-box {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px 16px;
  font-family: var(--font-sans);
  font-size: 13.5px;
  line-height: 1.75;
  white-space: pre-wrap;
  word-break: break-word;
  margin: 0;
}
.btn {
  appearance: none;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink);
  border-radius: 6px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  font-family: var(--font-sans);
}
.btn:hover { background: var(--surface-subtle); }
.btn.active {
  background: var(--ink);
  color: var(--surface);
  border-color: var(--ink);
}
.filter-group {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
th {
  text-align: left;
  font-weight: 500;
  color: var(--ink-3);
  font-size: 12px;
  padding: 10px 10px;
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
td {
  padding: 11px 10px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
}
tr:last-child td { border-bottom: none; }
.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono);
  font-size: 12.5px;
}
.mono {
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ink-2);
}
.review-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.review-item {
  border: 1px solid var(--vermilion-border);
  background: var(--vermilion-bg);
  border-radius: 8px;
  padding: 12px 14px;
}
.review-item-head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-weight: 600;
  font-size: 13px;
  color: var(--vermilion);
}
.review-item-reason {
  margin-top: 4px;
  font-size: 13px;
  color: var(--ink);
}
.warn-banner {
  margin-top: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid var(--amber-border);
  background: var(--amber-bg);
  color: var(--amber);
  font-size: 12.5px;
}
.security-strip {
  margin-top: 24px;
  padding: 14px 18px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--surface-subtle);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: var(--ink-2);
}
.telemetry-box {
  margin-top: 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px 14px;
  font-family: var(--font-mono);
  font-size: 12px;
  white-space: pre-wrap;
  overflow-x: auto;
  display: none;
}
.telemetry-box.open { display: block; }
.hidden { display: none !important; }
.empty-note {
  color: var(--ink-3);
  font-size: 13px;
  margin: 4px 0 0;
}
.footer {
  margin-top: 28px;
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--ink-3);
}
@media (max-width: 860px) {
  .kpi-grid { grid-template-columns: repeat(2, 1fr); }
  .steps { grid-template-columns: 1fr; }
}
@media print {
  body { background: #FFFFFF; }
  .btn, .filter-group { display: none; }
}
"""

_STATUS_LABEL = {
    "cache_hit": ("快取命中", "pill-jade"),
    "needs_review": ("待人工核對", "pill-vermilion"),
    "oversized": ("超出上限", "pill-vermilion"),
    "garbled_encoding": ("編碼異常", "pill-vermilion"),
    "read_error": ("讀取失敗", "pill-vermilion"),
}

_FLAG_LABEL = {
    "instruction_like_text": "疑似指令文字（已隔離為純資料）",
    "html_script_markup": "含腳本標記（已轉義隔離）",
    "possible_secret": "疑似密鑰格式（未記錄原文）",
    "binary_nul_bytes": "含二進位空位元組",
    "invalid_utf8": "非有效 UTF-8",
    "unsafe_symlink": "外部符號連結已攔截",
}

_RISK_LABEL = {
    "low": ("低", "kpi-jade", "pill-jade"),
    "medium": ("中", "kpi-amber", "pill-amber"),
    "high": ("高", "kpi-vermilion", "pill-vermilion"),
}


def _fmt_int(value: int) -> str:
    return f"{int(value):,}"


def _fmt_bytes(value: int) -> str:
    if value < 1024:
        return f"{value} B"
    if value < 1024 * 1024:
        return f"{value / 1024:.1f} KB"
    return f"{value / (1024 * 1024):.2f} MB"


def _render_weekly_section(weekly: dict[str, Any]) -> str:
    rows_html: list[str] = []
    for day in weekly.get("daily", []):
        hit_text = (
            f"{day['cache_hits']}/{day['sources_total']}"
            if day["sources_total"] > 0
            else "—"
        )
        rows_html.append(
            "<tr>"
            f"<td class='mono'>{esc(day['date'])}</td>"
            f"<td class='num'>{day['runs']}</td>"
            f"<td class='num'>{day['render_runs']} / {day['review_runs']}</td>"
            f"<td class='num'>{_fmt_int(day['model_calls'])}</td>"
            f"<td class='num'>{_fmt_int(day['saved_tokens'])}</td>"
            f"<td class='num'>{esc(hit_text)}</td>"
            f"<td class='num'>{day['manual_rework']}</td>"
            "</tr>"
        )

    hit_pct = f"{weekly.get('avg_cache_hit_rate', 0.0) * 100:.1f}%"
    return f"""
    <section class="section">
      <div class="section-head">
        <h2 class="section-title">每週省錢摘要（{esc(weekly['period_start'])} ～ {esc(weekly['period_end'])}）</h2>
        <span class="section-meta">有效天數：{weekly['active_days']} 天・總執行 {weekly['total_runs']} 次</span>
      </div>
      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">通過 / 轉人工</div>
          <div class="kpi-value">{weekly['render_runs']} / {weekly['review_runs']}</div>
          <div class="kpi-sub">失敗不計入節省</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">週模型呼叫</div>
          <div class="kpi-value">{_fmt_int(weekly['total_model_calls'])}</div>
          <div class="kpi-sub">規則與快取路徑</div>
        </div>
        <div class="kpi kpi-jade">
          <div class="kpi-label">週實測省下 Token</div>
          <div class="kpi-value">{_fmt_int(weekly['total_saved_tokens'])}</div>
          <div class="kpi-sub">僅累計已驗證通過次數</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">平均快取命中</div>
          <div class="kpi-value">{esc(hit_pct)}</div>
          <div class="kpi-sub">依內容＋日期＋版本隔離</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">人工重工累計</div>
          <div class="kpi-value">{_fmt_int(weekly['total_manual_rework'])}</div>
          <div class="kpi-sub">高漏報風險次數：{weekly['high_risk_runs']}</div>
        </div>
      </div>
      <div class="warn-banner">{esc(weekly['honest_note'])}</div>
      <div style="overflow-x:auto;margin-top:14px;">
        <table>
          <thead>
            <tr>
              <th>日期</th>
              <th class="num">執行次數</th>
              <th class="num">通過 / 覆核</th>
              <th class="num">模型呼叫</th>
              <th class="num">實測節省 Token</th>
              <th class="num">快取命中</th>
              <th class="num">人工重工</th>
            </tr>
          </thead>
          <tbody>
            {''.join(rows_html)}
          </tbody>
        </table>
      </div>
    </section>
    """


def render_html_report(
    result: dict[str, Any],
    *,
    weekly: dict[str, Any] | None = None,
    cli_hint: str | None = None,
) -> str:
    """Render a standalone, offline, XSS-safe minimalist HTML report (zero raw text)."""
    metrics = result["metrics"]
    sec = result["security"]
    route = result["route"]
    is_render = route == "render"
    rule_name = result.get("rule", "daily-report")
    rule_title = RULES[rule_name].title if rule_name in RULES else rule_name

    risk_key = metrics.get("omission_risk", "high")
    risk_label, risk_kpi_cls, _ = _RISK_LABEL.get(risk_key, ("高", "kpi-vermilion", "pill-vermilion"))

    hit_pct = f"{metrics['cache_hit_rate'] * 100:.0f}%"
    verdict_cls = "verdict-jade" if is_render else "verdict-vermilion"
    verdict_pill_cls = "pill-jade" if is_render else "pill-vermilion"
    verdict_pill_text = "規則通過・零模型產出" if is_render else "轉人工覆核・不計省 Token"
    verdict_heading = "本次執行已完成驗證並產出報告" if is_render else "本次執行未通過自動產出條件，已安全轉人工覆核"

    if metrics["counted_as_saved"] and metrics["baseline_tokens_per_run"] is not None:
        token_kpi_val = _fmt_int(metrics["saved_tokens"])
        token_kpi_sub = f"本機模型消耗 0｜基準 {_fmt_int(metrics['baseline_tokens_per_run'])}"
        token_kpi_cls = "kpi-jade"
    elif metrics["counted_as_saved"]:
        token_kpi_val = "0"
        token_kpi_sub = "本機消耗 0（未設歷史基準，不做外推）"
        token_kpi_cls = "kpi-jade"
    else:
        token_kpi_val = "0"
        token_kpi_sub = "未通過或冷啟動，一律不計省 Token"
        token_kpi_cls = ""

    # Output or review panel
    if is_render:
        report_text = result.get("report", "")
        case_rows: list[str] = []
        for c in result.get("cases", []):
            dec_badge = (
                "<span class='pill pill-vermilion'>需裁示</span>"
                if c.get("decision")
                else "<span class='pill'>無需裁示</span>"
            )
            blocker_text = c.get("blocker", "無")
            blocker_html = (
                f"<span style='color:var(--vermilion);font-weight:500;'>{esc(blocker_text)}</span>"
                if blocker_text != "無"
                else "<span style='color:var(--ink-3);'>無</span>"
            )
            case_rows.append(
                "<tr>"
                f"<td style='font-weight:500;'>{esc(c['name'])}</td>"
                f"<td>{esc(c['stage'])}</td>"
                f"<td>{esc(c['done'])}</td>"
                f"<td>{blocker_html}</td>"
                f"<td>{esc(c['next'])}</td>"
                f"<td>{dec_badge}</td>"
                "</tr>"
            )

        cases_table = (
            "<div style='overflow-x:auto;margin-top:16px;'>"
            "<table><thead><tr>"
            "<th>案件</th><th>階段</th><th>完成事項</th><th>卡點</th><th>下一步</th><th>裁示</th>"
            "</tr></thead><tbody>"
            + "".join(case_rows)
            + "</tbody></table></div>"
            if case_rows
            else "<p class='empty-note'>本輪核對案件皆無異動、無卡點、無待裁示。</p>"
        )

        warnings_html = ""
        if result.get("warnings"):
            items = "；".join(esc(w) for w in result["warnings"])
            warnings_html = f"<div class='warn-banner'>提醒：{items}</div>"

        main_panel = f"""
        <section class="section">
          <div class="section-head">
            <h2 class="section-title">確定性產出報告</h2>
            <button type="button" class="btn" id="copy-report-btn">複製報告文字</button>
          </div>
          <pre class="report-box" id="report-text">{esc(report_text)}</pre>
          {warnings_html}
          {cases_table}
        </section>
        """
    else:
        pending_items: list[str] = []
        for item in result.get("pending", []):
            flags_html = ""
            if item.get("security_flags"):
                badges = " ".join(
                    f"<span class='pill pill-amber'>{esc(_FLAG_LABEL.get(f, f))}</span>"
                    for f in item["security_flags"]
                )
                flags_html = f"<div style='margin-top:6px;display:flex;gap:6px;flex-wrap:wrap;'>{badges}</div>"
            pending_items.append(
                "<li class='review-item'>"
                f"<div class='review-item-head'><span>{esc(item.get('source_name', '未命名來源'))}</span>"
                f"<span class='mono'>{esc(item.get('code', 'review'))}</span></div>"
                f"<div class='review-item-reason'>{esc(item.get('reason', '需人工核對'))}</div>"
                f"{flags_html}"
                "</li>"
            )
        main_panel = f"""
        <section class="section">
          <div class="section-head">
            <h2 class="section-title">待人工覆核清單（共 {len(pending_items)} 項）</h2>
            <span class="section-meta">原則：來源缺失、亂碼、超預算或未核對一律不輸出「無新事」</span>
          </div>
          <ul class="review-list">{''.join(pending_items)}</ul>
        </section>
        """

    # Evidence audit table
    ev_rows: list[str] = []
    for ev in result.get("evidence", []):
        status_code = ev.get("status", "needs_review")
        st_label, st_cls = _STATUS_LABEL.get(status_code, (status_code, "pill"))
        digest = ev.get("sha256")
        short_hash = f"{digest[:12]}…" if isinstance(digest, str) and len(digest) >= 12 else "—"
        flags = ev.get("security_flags", [])
        if flags:
            flag_html = " ".join(
                f"<span class='pill pill-amber'>{esc(_FLAG_LABEL.get(f, f))}</span>"
                for f in flags
            )
        else:
            flag_html = "<span style='color:var(--ink-3);'>正常</span>"
        filter_group = "hit" if status_code == "cache_hit" else "review"
        ev_rows.append(
            f"<tr data-status='{esc(filter_group)}'>"
            f"<td style='font-weight:500;'>{esc(ev.get('source_name', ''))}</td>"
            f"<td><span class='pill {st_cls}'>{esc(st_label)}</span></td>"
            f"<td class='num'>{esc(_fmt_bytes(int(ev.get('bytes', 0))))}</td>"
            f"<td class='mono'>{esc(short_hash)}</td>"
            f"<td>{flag_html}</td>"
            "</tr>"
        )

    evidence_table = (
        "<table><thead><tr>"
        "<th>來源名稱</th><th>狀態</th><th class='num'>讀取大小</th><th>SHA-256 指紋</th><th>安全檢核</th>"
        "</tr></thead><tbody id='evidence-body'>"
        + "".join(ev_rows)
        + "</tbody></table>"
        if ev_rows
        else "<p class='empty-note'>本輪無可讀取之來源檔案。</p>"
    )

    weekly_html = (
        _render_weekly_section(weekly)
        if weekly is not None
        else """
        <section class="section">
          <div class="section-head">
            <h2 class="section-title">每週省錢摘要</h2>
            <span class="section-meta">尚未啟用本機週紀錄</span>
          </div>
          <p class="empty-note">執行時加上 <span class="mono">--history runs.jsonl</span> 即可在本機累積零原文用量紀錄，並以 <span class="mono">tokentrim weekly --history runs.jsonl</span> 產生 7 日摘要。</p>
        </section>
        """
    )

    telemetry_json = safe_json_for_script(result["telemetry"])
    cli_hint_html = (
        f"<span class='mono'>{esc(cli_hint)}</span>"
        if cli_hint
        else "<span class='mono'>tokentrim run &lt;資料夾或檔案&gt; --rule daily-report --html report.html</span>"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{_CSP}">
  <title>TokenTrim 本機報告 — {esc(result['date'])}</title>
  <style>{_CSS}</style>
</head>
<body>
  <main class="page">
    <header class="header">
      <div class="brand">
        <div class="brand-row">
          <span class="mark" aria-hidden="true"></span>
          <h1 class="title">TokenTrim</h1>
          <span class="pill">{esc(rule_title)}</span>
          <span class="pill mono">{esc(result['date'])}</span>
        </div>
        <div class="subtitle">本機優先・規則先行・零原文上傳報告</div>
      </div>
      <div class="badges">
        <span class="pill {verdict_pill_cls}">{esc(verdict_pill_text)}</span>
        <span class="pill">離線檢視・零外部連線</span>
      </div>
    </header>

    <section class="steps" aria-label="三步使用流程">
      <div class="step">
        <span class="step-num">01</span>
        <div>
          <div class="step-label">指向資料夾或檔案</div>
          <div class="step-desc">限量本機讀取，自動計算 SHA-256</div>
        </div>
      </div>
      <div class="step">
        <span class="step-num">02</span>
        <div>
          <div class="step-label">套用規則與快取</div>
          <div class="step-desc">規則：{esc(rule_name)}（隔離日期＋內容＋版本）</div>
        </div>
      </div>
      <div class="step">
        <span class="step-num">03</span>
        <div>
          <div class="step-label">檢視本機報告</div>
          <div class="step-desc">漏報高風險自動轉人工，不誤報無新事</div>
        </div>
      </div>
    </section>

    <section class="verdict {verdict_cls}">
      <div>
        <div class="verdict-title">{esc(verdict_heading)}</div>
        <p class="verdict-reason">{esc(result['reason'])}</p>
      </div>
      <div class="mono">耗時 {metrics['seconds']:.4f}s｜{_fmt_bytes(metrics['bytes_read'])} / {_fmt_bytes(metrics['max_bytes'])}</div>
    </section>

    <section class="kpi-grid" aria-label="核心指標">
      <div class="kpi">
        <div class="kpi-label">模型呼叫</div>
        <div class="kpi-value">{_fmt_int(metrics['model_calls'])}</div>
        <div class="kpi-sub">確定性本機引擎</div>
      </div>
      <div class="kpi {token_kpi_cls}">
        <div class="kpi-label">實測節省 Token</div>
        <div class="kpi-value">{esc(token_kpi_val)}</div>
        <div class="kpi-sub">{esc(token_kpi_sub)}</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">快取命中</div>
        <div class="kpi-value">{metrics['cache_hits']} / {metrics['sources_total']}</div>
        <div class="kpi-sub">命中率 {esc(hit_pct)}</div>
      </div>
      <div class="kpi {'kpi-vermilion' if metrics['manual_rework'] > 0 else ''}">
        <div class="kpi-label">人工重工</div>
        <div class="kpi-value">{metrics['manual_rework']}</div>
        <div class="kpi-sub">待覆核來源數</div>
      </div>
      <div class="kpi {risk_kpi_cls}">
        <div class="kpi-label">漏報風險</div>
        <div class="kpi-value">{esc(risk_label)}</div>
        <div class="kpi-sub">{esc(metrics['omission_risk_reason'])}</div>
      </div>
    </section>

    {main_panel}

    <section class="section">
      <div class="section-head">
        <h2 class="section-title">來源指紋與安全稽核（不保存原文）</h2>
        <div class="filter-group" role="group" aria-label="來源篩選">
          <button type="button" class="btn active" data-filter="all">全部</button>
          <button type="button" class="btn" data-filter="hit">已命中</button>
          <button type="button" class="btn" data-filter="review">待覆核</button>
        </div>
      </div>
      <div style="overflow-x:auto;">
        {evidence_table}
      </div>
    </section>

    {weekly_html}

    <section class="security-strip">
      <div>
        安全聲明：原文未上傳・原文未落檔・密鑰未寫入・輸入一律視為純資料（已隔離疑似指令 {sec['instruction_like_count']} 份）
      </div>
      <button type="button" class="btn" id="toggle-telemetry-btn">檢視匿名用量統計 JSON</button>
    </section>
    <pre class="telemetry-box" id="telemetry-box"></pre>

    <footer class="footer">
      <div>重跑指令：{cli_hint_html}</div>
      <div>TokenTrim v{esc(result.get('version', 'extract-v1'))}・本機報告</div>
    </footer>
  </main>

  <script id="telemetry-data" type="application/json">{telemetry_json}</script>
  <script>
  (function () {{
    var copyBtn = document.getElementById("copy-report-btn");
    var reportEl = document.getElementById("report-text");
    if (copyBtn && reportEl) {{
      copyBtn.addEventListener("click", function () {{
        var text = reportEl.textContent || "";
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(text).then(function () {{
            copyBtn.textContent = "已複製";
            setTimeout(function () {{ copyBtn.textContent = "複製報告文字"; }}, 1600);
          }});
        }}
      }});
    }}

    var filterBtns = document.querySelectorAll("[data-filter]");
    var rows = document.querySelectorAll("#evidence-body tr");
    filterBtns.forEach(function (btn) {{
      btn.addEventListener("click", function () {{
        var mode = btn.getAttribute("data-filter");
        filterBtns.forEach(function (b) {{ b.classList.remove("active"); }});
        btn.classList.add("active");
        rows.forEach(function (row) {{
          var st = row.getAttribute("data-status");
          var show = mode === "all" || st === mode;
          row.classList.toggle("hidden", !show);
        }});
      }});
    }});

    var telBtn = document.getElementById("toggle-telemetry-btn");
    var telBox = document.getElementById("telemetry-box");
    var telData = document.getElementById("telemetry-data");
    if (telBtn && telBox && telData) {{
      telBox.textContent = telData.textContent || "";
      telBtn.addEventListener("click", function () {{
        var isOpen = telBox.classList.toggle("open");
        telBtn.textContent = isOpen ? "隱藏匿名用量統計 JSON" : "檢視匿名用量統計 JSON";
      }});
    }}
  }})();
  </script>
</body>
</html>
"""


def render_weekly_html(weekly: dict[str, Any]) -> str:
    """Render standalone offline HTML report for the 7-day weekly savings summary."""
    section = _render_weekly_section(weekly)
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{_CSP}">
  <title>TokenTrim 每週省錢摘要 — {esc(weekly['period_start'])} ~ {esc(weekly['period_end'])}</title>
  <style>{_CSS}</style>
</head>
<body>
  <main class="page">
    <header class="header">
      <div class="brand">
        <div class="brand-row">
          <span class="mark" aria-hidden="true"></span>
          <h1 class="title">TokenTrim</h1>
          <span class="pill">每週省錢摘要</span>
        </div>
        <div class="subtitle">本機離線彙整・僅計入已通過驗證的實際紀錄・零原文資料</div>
      </div>
      <div class="badges">
        <span class="pill mono">{esc(weekly['period_start'])} ～ {esc(weekly['period_end'])}</span>
      </div>
    </header>
    {section}
    <footer class="footer">
      <div>本機週摘要・所有資料均停留於本機</div>
      <div>TokenTrim</div>
    </footer>
  </main>
</body>
</html>
"""
