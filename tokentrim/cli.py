"""Unified single-entry CLI for TokenTrim (local-first, plain-Chinese errors)."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import http.server
import json
import sys
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Sequence

from . import __version__
from .cache import load_cache, save_verified_entry
from .history import append_run_history, summarize_weekly
from .html_report import render_html_report, render_weekly_html
from .pipeline import (
    DEFAULT_EXTENSIONS,
    DEFAULT_MAX_BYTES,
    DEFAULT_MAX_FILES,
    PIPELINE_VERSION,
    run as run_pipeline,
    validate_iso_date,
)
from .rules import RULES, list_rules, validate_and_render
from .security import redact_secrets

_SERVE_CSP = (
    "default-src 'none'; "
    "style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; "
    "img-src 'self' data:; "
    "base-uri 'none'; "
    "form-action 'none';"
)


class PlainChineseArgumentParser(argparse.ArgumentParser):
    """ArgumentParser with concise Traditional Chinese error output."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(f"參數錯誤：{message}", file=sys.stderr)
        raise SystemExit(1)


def _write_text_file(target: Path, content: str) -> None:
    if target.exists() and target.is_dir():
        raise IsADirectoryError(f"目標路徑為資料夾而非檔案：{target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _print_io_error(label: str, target: Path, exc: OSError) -> int:
    safe_path = redact_secrets(str(target))
    safe_msg = redact_secrets(str(exc))
    print(f"無法寫入{label}「{safe_path}」：{safe_msg}", file=sys.stderr)
    return 1


def make_single_report_handler(report_path: Path) -> type[http.server.BaseHTTPRequestHandler]:
    """Build a strict HTTP handler serving ONLY the single target HTML report file.

    Blocks directory listing, sibling files (e.g. `.env`), path traversal (`..`),
    and attaches `X-Content-Type-Options: nosniff` + offline CSP headers.
    """
    resolved_report = report_path.resolve(strict=True)
    allowed_paths = frozenset({"/", f"/{resolved_report.name}"})

    class SingleReportHandler(http.server.BaseHTTPRequestHandler):
        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", _SERVE_CSP)

        def _handle_request(self, send_body: bool) -> None:
            raw_path = urllib.parse.urlsplit(self.path).path
            decoded_path = urllib.parse.unquote(raw_path)

            if (
                ".." in raw_path
                or ".." in decoded_path
                or "\\" in raw_path
                or "\\" in decoded_path
                or raw_path not in allowed_paths
                or decoded_path not in allowed_paths
            ):
                body = b"Not Found\n"
                self.send_response(404)
                self._send_security_headers()
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if send_body:
                    self.wfile.write(body)
                return

            try:
                content = resolved_report.read_bytes()
            except OSError:
                body = b"Not Found\n"
                self.send_response(404)
                self._send_security_headers()
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if send_body:
                    self.wfile.write(body)
                return

            self.send_response(200)
            self._send_security_headers()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            if send_body:
                self.wfile.write(content)

        def do_GET(self) -> None:
            self._handle_request(send_body=True)

        def do_HEAD(self) -> None:
            self._handle_request(send_body=False)

        def log_message(self, format: str, *args: object) -> None:
            # Keep server output minimal and avoid leaking query/path noise.
            return

    return SingleReportHandler


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        date_str = validate_iso_date(args.date)
    except ValueError as exc:
        print(f"日期錯誤：{exc}", file=sys.stderr)
        return 1

    if args.max_bytes < 1:
        print("參數錯誤：--max-bytes 必須為正整數。", file=sys.stderr)
        return 1
    if args.max_files < 1:
        print("參數錯誤：--max-files 必須為正整數。", file=sys.stderr)
        return 1
    if args.baseline_tokens is not None and args.baseline_tokens < 0:
        print("參數錯誤：--baseline-tokens 不可為負數。", file=sys.stderr)
        return 1

    if args.baseline_cost_usd < 0:
        print("參數錯誤：--baseline-cost-usd 不可為負數。", file=sys.stderr)
        return 1

    if args.include_all:
        extensions: tuple[str, ...] = ()
    elif args.ext:
        extensions = tuple(
            e if e.startswith(".") else f".{e}"
            for e in (part.strip() for part in args.ext.split(","))
            if e
        )
    else:
        extensions = DEFAULT_EXTENSIONS

    cache_data, cache_err = load_cache(args.cache)
    result = run_pipeline(
        args.sources,
        cache_data,
        date_str,
        rule=args.rule,
        max_bytes=args.max_bytes,
        max_files=args.max_files,
        baseline_tokens=args.baseline_tokens,
        cache_load_error=cache_err,
        extensions=extensions,
        install_id=args.install_id,
        is_sandbox=args.sandbox,
        run_kind=args.run_kind,
        is_first_report=args.first_report,
        is_baseline_run=args.baseline_run,
        baseline_cost_usd=args.baseline_cost_usd,
    )

    weekly_summary = None
    if args.history is not None:
        try:
            append_run_history(args.history, result)
            weekly_summary = summarize_weekly(args.history, end_date=date_str)
        except OSError as exc:
            return _print_io_error("本機紀錄檔（--history）", args.history, exc)

    if args.json_out is not None:
        try:
            _write_text_file(
                args.json_out,
                json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            )
        except OSError as exc:
            return _print_io_error("執行結果 JSON（--json-out）", args.json_out, exc)

    if args.telemetry_out is not None:
        try:
            _write_text_file(
                args.telemetry_out,
                json.dumps(result["telemetry"], ensure_ascii=False, indent=2) + "\n",
            )
        except OSError as exc:
            return _print_io_error("匿名統計 JSON（--telemetry-out）", args.telemetry_out, exc)

    if args.html is not None:
        try:
            hint = f"tokentrim run <來源> --date {date_str} --rule {args.rule} --html {args.html.name}"
            html_doc = render_html_report(result, weekly=weekly_summary, cli_hint=hint)
            _write_text_file(args.html, html_doc)
            if args.open_browser:
                webbrowser.open(args.html.resolve().as_uri())
        except OSError as exc:
            return _print_io_error("HTML 報告（--html）", args.html, exc)

    if args.quiet:
        m = result["metrics"]
        print(
            f"[{result['route'].upper()}] {result['date']} | 規則={result['rule']} | "
            f"快取={m['cache_hits']}/{m['sources_total']} | 人工重工={m['manual_rework']} | "
            f"漏報風險={m['omission_risk']} | {result['reason']}"
        )
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))

    return 0 if result["route"] == "render" else 2


def _cmd_report(args: argparse.Namespace) -> int:
    try:
        raw_text = args.input.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeError, ValueError):
        out = {
            "route": "review",
            "reason": "來源 JSON 檔案無法讀取或格式錯誤，已轉人工覆核",
            "model_calls": 0,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 2

    out = validate_and_render(data, rule_name=args.rule)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["route"] == "render" else 2


def _cmd_cache_put(args: argparse.Namespace) -> int:
    if not args.verified:
        print("安全限制：寫入快取必須明確加上 --verified，確認該結構化資料已完成核對。", file=sys.stderr)
        return 1
    try:
        date_str = validate_iso_date(args.date)
    except ValueError as exc:
        print(f"日期錯誤：{exc}", file=sys.stderr)
        return 1

    source_path: Path = args.source
    try:
        is_file = source_path.is_file()
    except (OSError, RuntimeError):
        is_file = False
    if not is_file:
        print(f"找不到來源檔案：{redact_secrets(str(source_path))}", file=sys.stderr)
        return 1

    try:
        raw = source_path.read_bytes()
        if b"\x00" in raw:
            print("安全限制：來源檔含二進位空位元組，不可建立文字快取。", file=sys.stderr)
            return 1
        raw.decode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        payload = json.loads(args.payload.read_text(encoding="utf-8"))
        key = save_verified_entry(
            args.cache,
            version=PIPELINE_VERSION,
            rule=args.rule,
            date=date_str,
            resolved_path=str(source_path.resolve(strict=True)),
            digest=digest,
            payload=payload,
        )
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        print(f"寫入快取失敗：{redact_secrets(str(exc))}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            {
                "status": "saved",
                "cache_key": key,
                "date": date_str,
                "rule": args.rule,
                "sha256": digest,
                "raw_content_recorded": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def _cmd_weekly(args: argparse.Namespace) -> int:
    try:
        end_date = validate_iso_date(args.end_date) if args.end_date else None
    except ValueError as exc:
        print(f"日期錯誤：{exc}", file=sys.stderr)
        return 1

    try:
        summary = summarize_weekly(args.history, end_date=end_date)
    except OSError as exc:
        safe_path = redact_secrets(str(args.history))
        print(f"無法讀取本機紀錄檔「{safe_path}」：{redact_secrets(str(exc))}", file=sys.stderr)
        return 1

    if args.html is not None:
        try:
            _write_text_file(args.html, render_weekly_html(summary))
            if args.open_browser:
                webbrowser.open(args.html.resolve().as_uri())
        except OSError as exc:
            return _print_io_error("每週摘要 HTML（--html）", args.html, exc)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _cmd_rules(_args: argparse.Namespace) -> int:
    print(json.dumps(list_rules(), ensure_ascii=False, indent=2))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        report_path = args.report.resolve(strict=True)
        if not report_path.is_file():
            print(f"找不到報告檔案：{redact_secrets(str(args.report))}", file=sys.stderr)
            return 1
        handler = make_single_report_handler(report_path)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except (OSError, RuntimeError) as exc:
        print(f"啟動本機報告伺服器失敗：{redact_secrets(str(exc))}", file=sys.stderr)
        return 1

    url = f"http://127.0.0.1:{server.server_address[1]}/{report_path.name}"
    print(f"TokenTrim 本機報告伺服器已啟動（僅限本機單檔預覽，不開放目錄瀏覽）：{url}", file=sys.stderr)
    if args.open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = PlainChineseArgumentParser(
        prog="tokentrim",
        description="TokenTrim — 本機優先、規則先行、零原文上傳的省 Token CLI 工具",
    )
    parser.add_argument("--version", action="version", version=f"TokenTrim {__version__} ({PIPELINE_VERSION})")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="步驟 1→3：掃描來源、核對快取與規則、輸出本機報告")
    p_run.add_argument("sources", nargs="+", help="來源檔案或資料夾路徑（可多個）")
    p_run.add_argument(
        "--date",
        default=dt.date.today().isoformat(),
        help="報告日期 YYYY-MM-DD（預設為今日）",
    )
    p_run.add_argument(
        "--rule",
        default="daily-report",
        choices=sorted(RULES.keys()),
        help="套用的規則名稱（預設 daily-report）",
    )
    p_run.add_argument("--cache", type=Path, help="已驗證快取 JSON 路徑")
    p_run.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES, help="單輪最大讀取位元組（預設 65536）")
    p_run.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES, help="單輪最大來源檔案數（預設 100）")
    p_run.add_argument("--baseline-tokens", type=int, help="歷史每輪基準 Token 數（僅在驗證通過時計算實測節省）")
    p_run.add_argument("--ext", help="資料夾掃描副檔名，以逗號分隔（預設 .md,.txt,.json,.log,.csv）")
    p_run.add_argument("--include-all", action="store_true", help="資料夾掃描所有副檔名（仍略過隱藏檔）")
    p_run.add_argument("--history", type=Path, help="本機零原文執行紀錄 JSONL 路徑（用於每週摘要）")
    p_run.add_argument("--html", type=Path, help="輸出離線簡約網頁報告（.html）路徑")
    p_run.add_argument("--json-out", type=Path, help="另存執行結果 JSON 路徑")
    p_run.add_argument("--telemetry-out", type=Path, help="另存零原文匿名用量統計 JSON 路徑")
    p_run.add_argument(
        "--run-kind",
        choices=("daily_digest", "ad_hoc", "qa_benchmark"),
        help="Telemetry 執行類型（預設依規則自動判斷）",
    )
    p_run.add_argument("--install-id", help="本機隨機 UUIDv4 安裝識別碼（未指定時自動產生）")
    p_run.add_argument("--sandbox", action="store_true", help="標記為測試/沙盒執行（is_sandbox=true）")
    p_run.add_argument("--baseline-run", action="store_true", help="標記為基準線執行（is_baseline_run=true）")
    p_run.add_argument("--first-report", action="store_true", help="標記為首次報告（is_first_report=true）")
    p_run.add_argument("--baseline-cost-usd", type=float, default=0.0, help="基準線估算成本（美元，預設 0.0）")
    p_run.add_argument("--open", dest="open_browser", action="store_true", help="產生 HTML 後以預設瀏覽器開啟")
    p_run.add_argument("--quiet", action="store_true", help="終端只輸出單行摘要")
    p_run.set_defaults(func=_cmd_run)

    p_rep = sub.add_parser("report", help="直接驗證並渲染結構化案件 JSON")
    p_rep.add_argument("input", type=Path, help="結構化 JSON 檔案路徑")
    p_rep.add_argument("--rule", default="daily-report", choices=sorted(RULES.keys()))
    p_rep.set_defaults(func=_cmd_report)

    p_put = sub.add_parser("cache-put", help="將已完成人工核對的結構化結果寫入隔離快取")
    p_put.add_argument("--source", type=Path, required=True, help="原始來源檔案路徑")
    p_put.add_argument("--date", required=True, help="核對日期 YYYY-MM-DD")
    p_put.add_argument("--rule", default="daily-report", choices=sorted(RULES.keys()))
    p_put.add_argument("--payload", type=Path, required=True, help="已驗證結構化案件 JSON 路徑")
    p_put.add_argument("--cache", type=Path, required=True, help="快取檔案路徑")
    p_put.add_argument("--verified", action="store_true", help="明確聲明此結構化結果已完成核對")
    p_put.set_defaults(func=_cmd_cache_put)

    p_week = sub.add_parser("weekly", help="彙整近 7 日省錢摘要（不外推、不計失敗執行）")
    p_week.add_argument("--history", type=Path, required=True, help="本機紀錄 JSONL 路徑")
    p_week.add_argument("--end-date", help="統計結束日期 YYYY-MM-DD（預設為今日）")
    p_week.add_argument("--html", type=Path, help="輸出離線每週摘要 HTML 路徑")
    p_week.add_argument("--open", dest="open_browser", action="store_true", help="產生 HTML 後以預設瀏覽器開啟")
    p_week.set_defaults(func=_cmd_weekly)

    p_rules = sub.add_parser("rules", help="列出內建規則清單")
    p_rules.set_defaults(func=_cmd_rules)

    p_serve = sub.add_parser("serve", help="以本機 127.0.0.1 預覽單一網頁報告（僅限本機，不開放目錄）")
    p_serve.add_argument("report", type=Path, help="要預覽的 HTML 報告檔案")
    p_serve.add_argument("--port", type=int, default=8765, help="本機監聽埠號（預設 8765）")
    p_serve.add_argument("--open", dest="open_browser", action="store_true", help="啟動後自動開啟瀏覽器")
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


def entrypoint() -> None:
    """Exit-code-preserving entrypoint for zipapp and console_scripts."""
    raise SystemExit(main())


if __name__ == "__main__":
    entrypoint()
