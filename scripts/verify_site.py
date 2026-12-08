"""Static & local-HTTP self-check for TokenTrim docs/ site before publishing."""

from __future__ import annotations

import functools
import hashlib
import http.server
import re
import threading
import urllib.request
from pathlib import Path

REQUIRED_PAGES = (
    "index.html",
    "pricing.html",
    "privacy.html",
    "terms.html",
    "refund.html",
    "support.html",
    "downloads/tokentrim.pyz",
    "downloads/README.md",
    "examples/report.html",
    "examples/report_review.html",
    "examples/weekly.html",
    "assets/style.css",
)

FORBIDDEN_SUBSTRINGS = (
    "{{",
    "}}",
    "http://",
    "https://",
    "purple",
    "#7c3aed",
    "#8b5cf6",
    "#a855f7",
    "#9333ea",
    "google-analytics",
    "gtag(",
    "plausible",
    "mixpanel",
    "clarity.ms",
    "utm_",
)


def verify(project_root: Path) -> None:
    docs = project_root / "docs"
    errors: list[str] = []

    for rel in REQUIRED_PAGES:
        p = docs / rel
        if not p.is_file():
            errors.append(f"缺少檔案：{rel}")

    # Verify tokentrim.pyz checksum matches root QA-verified build
    root_pyz = project_root / "tokentrim.pyz"
    site_pyz = docs / "downloads" / "tokentrim.pyz"
    expected_sha256 = ""
    if root_pyz.is_file() and site_pyz.is_file():
        h1 = hashlib.sha256(root_pyz.read_bytes()).hexdigest()
        h2 = hashlib.sha256(site_pyz.read_bytes()).hexdigest()
        expected_sha256 = h1
        if h1 != h2:
            errors.append("docs/downloads/tokentrim.pyz 與根目錄 tokentrim.pyz SHA-256 不一致")

    # Scan HTML & CSS for forbidden tokens, broken local refs, and required disclosures
    link_re = re.compile(r"""(?:href|src)=["']([^"'#]+)(?:#[^"']*)?["']""")
    for path in sorted(docs.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".html", ".css"):
            continue
        text = path.read_text(encoding="utf-8")
        lower = text.lower()
        rel_path = path.relative_to(docs)

        for bad in FORBIDDEN_SUBSTRINGS:
            if bad in lower:
                errors.append(f"{rel_path} 包含禁止字串：{bad!r}")

        if path.suffix.lower() == ".html":
            for match in link_re.finditer(text):
                target = match.group(1)
                if target.startswith("mailto:") or target.startswith("data:"):
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.is_file():
                    errors.append(f"{rel_path} 內有斷裂連結：{target}")

    # Check specific content constraints
    pricing_txt = (docs / "pricing.html").read_text(encoding="utf-8")
    if "定價待公布" not in pricing_txt:
        errors.append("pricing.html 缺少「定價待公布」")
    if re.search(r"(?:NT\$|\$|USD|每月\s*\d+)", pricing_txt):
        errors.append("pricing.html 不可出現假價格數字")

    index_txt = (docs / "index.html").read_text(encoding="utf-8")
    if "連續 5 天" not in index_txt:
        errors.append("index.html 缺少 5 天真實日報驗證誠實聲明")
    if "測試版 v0.1" not in index_txt:
        errors.append("index.html 須標示「測試版 v0.1」")
    if "暫未開放" in index_txt:
        errors.append("index.html 不可殘留「暫未開放」字樣")
    if "downloads/tokentrim.pyz" not in index_txt:
        errors.append("index.html 缺少 tokentrim.pyz 下載連結")
    if expected_sha256 and expected_sha256 not in index_txt:
        errors.append("index.html 缺少完整 SHA-256 校驗指紋")

    support_txt = (docs / "support.html").read_text(encoding="utf-8")
    if "測試版 v0.1" not in support_txt:
        errors.append("support.html 須標示「測試版 v0.1」")
    if "暫未開放" in support_txt:
        errors.append("support.html 不可殘留「暫未開放」字樣")
    if "downloads/tokentrim.pyz" not in support_txt:
        errors.append("support.html 缺少 tokentrim.pyz 下載連結")
    if expected_sha256 and expected_sha256 not in support_txt:
        errors.append("support.html 缺少完整 SHA-256 校驗指紋")

    refund_txt = (docs / "refund.html").read_text(encoding="utf-8")
    if "7 日內（草案）" not in refund_txt:
        errors.append("refund.html 缺少 7 日退費草案標註")

    for legal_page in ("privacy.html", "terms.html", "refund.html", "support.html"):
        txt = (docs / legal_page).read_text(encoding="utf-8")
        if "Yen-Che Lin" not in txt or "novacraftlabs.tw@gmail.com" not in txt:
            errors.append(f"{legal_page} 缺少署名或聯絡信箱")

    # Local HTTP server 200 verification
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(docs))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for rel in ("",) + REQUIRED_PAGES:
            url = f"http://127.0.0.1:{port}/{rel}"
            try:
                with urllib.request.urlopen(url, timeout=5) as resp:
                    if resp.status != 200:
                        errors.append(f"本機 HTTP 非 200：{url} -> {resp.status}")
            except Exception as exc:
                errors.append(f"本機 HTTP 失敗：{url} -> {exc}")
    finally:
        server.shutdown()
        server.server_close()

    if errors:
        print("SITE VERIFICATION FAILED:")
        for e in errors:
            print(" -", e)
        raise SystemExit(1)

    print(f"SITE VERIFICATION PASSED: {len(REQUIRED_PAGES)} assets, 0 external links, 0 placeholders, 0 broken links, all HTTP 200.")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent.parent)
