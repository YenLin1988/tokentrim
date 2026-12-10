"""Bounded source ingestion, content-addressed cache replay, and fail-closed routing."""

from __future__ import annotations

import datetime as dt
import errno
import hashlib
import re
import uuid
from pathlib import Path
from time import perf_counter
from typing import Any, Iterable

from .cache import lookup_verified_entry, make_cache_key
from .rules import RULES, validate_and_render
from .security import redact_secrets, sanitize_source_label, scan_untrusted_text

APP_VERSION = "0.1.0"
TELEMETRY_SCHEMA_VERSION = "1.0.0"
PIPELINE_VERSION = "extract-v1"
DEFAULT_MAX_BYTES = 65_536
DEFAULT_MAX_FILES = 100
DEFAULT_EXTENSIONS: tuple[str, ...] = (".md", ".txt", ".json", ".log", ".csv")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TELEMETRY_ID_RE = re.compile(r"^[a-z0-9_\-]{1,48}$")
_VALID_PLATFORMS = frozenset({"cli", "local_web", "webhook"})
_VALID_PLAN_TIERS = frozenset({"free", "trial", "pro_monthly", "pro_annual", "lifetime"})
_VALID_RUN_KINDS = frozenset({"daily_digest", "ad_hoc", "qa_benchmark"})


def validate_iso_date(date_str: str) -> str:
    """Validate strict YYYY-MM-DD calendar date across Python 3.9+ and 3.11+."""
    if not isinstance(date_str, str) or not _ISO_DATE_RE.fullmatch(date_str):
        raise ValueError("日期格式必須為 YYYY-MM-DD（例如 2026-12-09）")
    try:
        parsed = dt.date.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError(f"無效的日期「{date_str}」，請使用 YYYY-MM-DD 格式") from exc
    return parsed.isoformat()


def _resolve_symlink_in_dir(target: Path, root: Path) -> tuple[bool, str]:
    """Verify symlink resolves cleanly inside root without loops or escapes.

    Returns (is_safe, error_reason).
    """
    try:
        resolved_target = target.resolve(strict=True)
        resolved_root = root.resolve(strict=True)
    except RuntimeError:
        return False, "安全限制：偵測到循環符號連結（Symlink Loop），已拒絕讀取並轉人工覆核"
    except OSError:
        return False, "安全限制：偵測到無效或斷裂的符號連結，已拒絕讀取並轉人工覆核"

    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        return False, "安全限制：偵測到指向資料夾外部的符號連結，已拒絕讀取並轉人工覆核"
    return True, ""


def discover_sources(
    inputs: Iterable[str | Path],
    *,
    extensions: tuple[str, ...] = DEFAULT_EXTENSIONS,
    max_files: int = DEFAULT_MAX_FILES,
) -> tuple[list[Path], list[dict[str, Any]]]:
    """Expand files and directories deterministically with fail-closed error tracking."""
    files: list[Path] = []
    seen: set[Path] = set()
    errors: list[dict[str, Any]] = []
    ext_set = {e.lower() for e in extensions} if extensions else set()

    for raw_input in inputs:
        original = Path(raw_input)

        # Check symlink loop / broken symlink explicitly before exists()
        try:
            if original.is_symlink():
                try:
                    original.resolve(strict=True)
                except RuntimeError:
                    errors.append(
                        {
                            "source": redact_secrets(str(original)),
                            "source_name": sanitize_source_label(original),
                            "code": "unsafe_symlink",
                            "reason": "安全限制：偵測到循環符號連結（Symlink Loop），已拒絕讀取並轉人工覆核",
                            "security_flags": ["unsafe_symlink"],
                            "raw_text_omitted": True,
                        }
                    )
                    continue
                except OSError as exc:
                    if exc.errno == errno.ELOOP:
                        errors.append(
                            {
                                "source": redact_secrets(str(original)),
                                "source_name": sanitize_source_label(original),
                                "code": "unsafe_symlink",
                                "reason": "安全限制：偵測到循環符號連結（Symlink Loop），已拒絕讀取並轉人工覆核",
                                "security_flags": ["unsafe_symlink"],
                                "raw_text_omitted": True,
                            }
                        )
                        continue
                    errors.append(
                        {
                            "source": redact_secrets(str(original)),
                            "source_name": sanitize_source_label(original),
                            "code": "missing_source",
                            "reason": "找不到符號連結指向的來源檔案，請確認路徑是否正確",
                            "security_flags": ["unsafe_symlink"],
                            "raw_text_omitted": True,
                        }
                    )
                    continue

            exists = original.exists()
        except (RuntimeError, OSError):
            errors.append(
                {
                    "source": redact_secrets(str(original)),
                    "source_name": sanitize_source_label(original),
                    "code": "unsafe_symlink",
                    "reason": "安全限制：來源路徑無法解析（疑似循環符號連結或權限異常），已轉人工覆核",
                    "security_flags": ["unsafe_symlink"],
                    "raw_text_omitted": True,
                }
            )
            continue

        if not exists:
            errors.append(
                {
                    "source": redact_secrets(str(original)),
                    "source_name": sanitize_source_label(original),
                    "code": "missing_source",
                    "reason": "找不到指定的來源檔案或資料夾，請確認路徑是否正確",
                    "security_flags": [],
                    "raw_text_omitted": True,
                }
            )
            continue

        if original.is_file():
            try:
                resolved = original.resolve(strict=True)
            except (RuntimeError, OSError):
                errors.append(
                    {
                        "source": redact_secrets(str(original)),
                        "source_name": sanitize_source_label(original),
                        "code": "unsafe_symlink",
                        "reason": "安全限制：來源檔案路徑解析失敗（疑似循環符號連結），已轉人工覆核",
                        "security_flags": ["unsafe_symlink"],
                        "raw_text_omitted": True,
                    }
                )
                continue
            if resolved not in seen:
                if len(files) >= max_files:
                    errors.append(
                        {
                            "source": redact_secrets(str(resolved)),
                            "source_name": sanitize_source_label(resolved),
                            "code": "too_many_files",
                            "reason": f"來源檔案數量超過本輪上限（{max_files} 檔），已中止並轉人工覆核",
                            "security_flags": [],
                            "raw_text_omitted": True,
                        }
                    )
                    continue
                seen.add(resolved)
                files.append(resolved)
            continue

        if original.is_dir():
            try:
                root = original.resolve(strict=True)
                candidates = sorted(root.rglob("*"), key=lambda p: str(p.relative_to(root)))
            except (RuntimeError, OSError) as exc:
                errors.append(
                    {
                        "source": redact_secrets(str(original)),
                        "source_name": sanitize_source_label(original),
                        "code": "read_error",
                        "reason": f"資料夾掃描失敗：{redact_secrets(str(exc))}",
                        "security_flags": [],
                        "raw_text_omitted": True,
                    }
                )
                continue

            matched_in_dir = 0
            dir_had_errors = False
            for candidate in candidates:
                rel_parts = candidate.relative_to(root).parts
                if any(part.startswith(".") or part == "__pycache__" for part in rel_parts):
                    continue

                if candidate.is_symlink():
                    is_safe, sym_reason = _resolve_symlink_in_dir(candidate, root)
                    if not is_safe:
                        dir_had_errors = True
                        errors.append(
                            {
                                "source": redact_secrets(str(candidate)),
                                "source_name": sanitize_source_label(candidate),
                                "code": "unsafe_symlink",
                                "reason": sym_reason,
                                "security_flags": ["unsafe_symlink"],
                                "raw_text_omitted": True,
                            }
                        )
                        continue

                try:
                    if not candidate.is_file():
                        continue
                except (RuntimeError, OSError):
                    dir_had_errors = True
                    errors.append(
                        {
                            "source": redact_secrets(str(candidate)),
                            "source_name": sanitize_source_label(candidate),
                            "code": "unsafe_symlink",
                            "reason": "安全限制：無法判定檔案型態（疑似循環符號連結），已轉人工覆核",
                            "security_flags": ["unsafe_symlink"],
                            "raw_text_omitted": True,
                        }
                    )
                    continue

                if ext_set and candidate.suffix.lower() not in ext_set:
                    continue

                try:
                    resolved = candidate.resolve(strict=True)
                except (RuntimeError, OSError):
                    dir_had_errors = True
                    errors.append(
                        {
                            "source": redact_secrets(str(candidate)),
                            "source_name": sanitize_source_label(candidate),
                            "code": "unsafe_symlink",
                            "reason": "安全限制：偵測到無法解析的符號連結或循環連結，已拒絕讀取並轉人工覆核",
                            "security_flags": ["unsafe_symlink"],
                            "raw_text_omitted": True,
                        }
                    )
                    continue

                if resolved in seen:
                    continue
                if len(files) >= max_files:
                    dir_had_errors = True
                    errors.append(
                        {
                            "source": redact_secrets(str(resolved)),
                            "source_name": sanitize_source_label(resolved),
                            "code": "too_many_files",
                            "reason": f"資料夾內來源檔案數超過本輪上限（{max_files} 檔），已中止並轉人工覆核",
                            "security_flags": [],
                            "raw_text_omitted": True,
                        }
                    )
                    break
                seen.add(resolved)
                files.append(resolved)
                matched_in_dir += 1

            if matched_in_dir == 0 and not dir_had_errors:
                errors.append(
                    {
                        "source": redact_secrets(str(root)),
                        "source_name": sanitize_source_label(root),
                        "code": "empty_directory",
                        "reason": "資料夾內找不到符合條件的可讀來源檔案，已轉人工覆核（不可視為無新事）",
                        "security_flags": [],
                        "raw_text_omitted": True,
                    }
                )
            continue

        errors.append(
            {
                "source": redact_secrets(str(original)),
                "source_name": sanitize_source_label(original),
                "code": "unsupported_source_type",
                "reason": "不支援的來源類型（僅支援一般檔案或資料夾）",
                "security_flags": [],
                "raw_text_omitted": True,
            }
        )

    return files, errors


def _format_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"


def _coerce_uuid(value: str | None) -> str:
    if isinstance(value, str):
        try:
            return str(uuid.UUID(value))
        except ValueError:
            pass
    return str(uuid.uuid4())


def _coerce_optional_slug(value: str | None) -> str | None:
    if isinstance(value, str) and _TELEMETRY_ID_RE.fullmatch(value):
        return value
    return None


def run(
    sources: Iterable[str | Path],
    cache: dict[str, Any] | None,
    date: str,
    *,
    rule: str = "daily-report",
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_files: int = DEFAULT_MAX_FILES,
    baseline_tokens: int | None = None,
    cache_load_error: str | None = None,
    extensions: tuple[str, ...] = DEFAULT_EXTENSIONS,
    install_id: str | None = None,
    platform: str = "cli",
    plan_tier: str = "free",
    is_sandbox: bool = False,
    run_kind: str | None = None,
    is_first_report: bool = False,
    is_baseline_run: bool = False,
    baseline_cost_usd: float = 0.0,
    experiment_id: str | None = None,
    variant_id: str | None = None,
) -> dict[str, Any]:
    """Run bounded local ingestion, cache lookup, security scan, and deterministic render.

    Guarantees:
    - Zero network requests and zero raw content upload.
    - Raw source text is NEVER stored in evidence, pending, telemetry, or logs.
    - Fail-closed on missing sources, encoding errors, oversized files, cross-day cache,
      invalid payloads, symlink loops/escapes, secrets, or any validation failure.
    """
    started = perf_counter()
    clean_date = validate_iso_date(date)
    if max_bytes < 1:
        raise ValueError("讀取上限 max_bytes 必須為正整數")
    if max_files < 1:
        raise ValueError("檔案數量上限 max_files 必須為正整數")
    if baseline_tokens is not None and baseline_tokens < 0:
        raise ValueError("基準 Token 數 baseline_tokens 不可為負數")

    source_inputs = list(sources)
    safe_cache = cache if isinstance(cache, dict) else {}

    evidence: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    bytes_read = 0
    hits = 0
    instruction_like_count = 0
    secret_pattern_count = 0
    missing_count = 0
    oversized_count = 0
    garbled_count = 0

    if rule not in RULES:
        pending.append(
            {
                "source": "<rule>",
                "source_name": rule,
                "code": "unknown_rule",
                "reason": f"找不到規則「{rule}」，請先執行 tokentrim rules 查看可用規則",
                "security_flags": [],
                "raw_text_omitted": True,
            }
        )

    if cache_load_error:
        pending.append(
            {
                "source": "<cache>",
                "source_name": "cache",
                "code": "cache_corrupted",
                "reason": cache_load_error,
                "security_flags": [],
                "raw_text_omitted": True,
            }
        )

    discovered, discovery_errors = discover_sources(
        source_inputs, extensions=extensions, max_files=max_files
    )
    for err in discovery_errors:
        if err["code"] in ("missing_source", "empty_directory"):
            missing_count += 1
        pending.append(err)

    if not source_inputs:
        missing_count += 1
        pending.append(
            {
                "source": "<none>",
                "source_name": "未提供來源",
                "code": "no_sources",
                "reason": "未指定任何來源檔案或資料夾，已轉人工覆核（不可視為無新事）",
                "security_flags": [],
                "raw_text_omitted": True,
            }
        )

    for path in discovered:
        label = sanitize_source_label(path)
        resolved_str = str(path)
        safe_path_str = redact_secrets(resolved_str)
        remaining = max_bytes - bytes_read

        if remaining <= 0:
            oversized_count += 1
            reason = f"已達本輪讀取上限（{_format_bytes(max_bytes)}），無法再讀取此檔案，已轉人工覆核"
            evidence.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": None,
                    "bytes": 0,
                    "cache_key": None,
                    "status": "oversized",
                    "security_flags": [],
                }
            )
            pending.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "code": "oversized",
                    "reason": reason,
                    "security_flags": [],
                    "raw_text_omitted": True,
                }
            )
            continue

        try:
            with path.open("rb") as stream:
                raw = stream.read(remaining + 1)
        except OSError as exc:
            missing_count += 1
            reason = f"檔案無法讀取：{redact_secrets(str(exc))}"
            evidence.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": None,
                    "bytes": 0,
                    "cache_key": None,
                    "status": "read_error",
                    "security_flags": [],
                }
            )
            pending.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "code": "read_error",
                    "reason": reason,
                    "security_flags": [],
                    "raw_text_omitted": True,
                }
            )
            continue

        if len(raw) > remaining:
            oversized_count += 1
            bytes_read += remaining
            reason = (
                f"檔案大小超過本輪剩餘讀取上限（剩餘 {_format_bytes(remaining)}，"
                f"總上限 {_format_bytes(max_bytes)}），已中止讀取並轉人工覆核"
            )
            evidence.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": None,
                    "bytes": len(raw),
                    "cache_key": None,
                    "status": "oversized",
                    "security_flags": [],
                }
            )
            pending.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "code": "oversized",
                    "reason": reason,
                    "security_flags": [],
                    "raw_text_omitted": True,
                }
            )
            continue

        bytes_read += len(raw)
        digest = hashlib.sha256(raw).hexdigest()
        key = make_cache_key(PIPELINE_VERSION, rule, clean_date, resolved_str, digest)

        # Reject binary NUL bytes or invalid UTF-8 strictly (fail-closed).
        if b"\x00" in raw:
            garbled_count += 1
            reason = "檔案包含二進位空位元組（NUL）或非純文字內容，已轉人工覆核"
            evidence.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": digest,
                    "bytes": len(raw),
                    "cache_key": key,
                    "status": "garbled_encoding",
                    "security_flags": ["binary_nul_bytes"],
                }
            )
            pending.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": digest,
                    "bytes": len(raw),
                    "cache_key": key,
                    "code": "garbled_encoding",
                    "reason": reason,
                    "security_flags": ["binary_nul_bytes"],
                    "raw_text_omitted": True,
                }
            )
            continue

        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            garbled_count += 1
            reason = "檔案非有效 UTF-8 編碼（疑似亂碼或損毀），已轉人工覆核"
            evidence.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": digest,
                    "bytes": len(raw),
                    "cache_key": key,
                    "status": "garbled_encoding",
                    "security_flags": ["invalid_utf8"],
                }
            )
            pending.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": digest,
                    "bytes": len(raw),
                    "cache_key": key,
                    "code": "garbled_encoding",
                    "reason": reason,
                    "security_flags": ["invalid_utf8"],
                    "raw_text_omitted": True,
                }
            )
            continue

        # Treat content strictly as untrusted data: only compute symbolic flags, never execute/save text.
        sec_flags = scan_untrusted_text(content)
        if "instruction_like_text" in sec_flags:
            instruction_like_count += 1
        if "possible_secret" in sec_flags:
            secret_pattern_count += 1

        payload, cache_reject_reason = lookup_verified_entry(
            safe_cache,
            version=PIPELINE_VERSION,
            rule=rule,
            date=clean_date,
            resolved_path=resolved_str,
            digest=digest,
        )
        if payload is not None:
            hits += 1
            records.extend(payload["cases"])
            evidence.append(
                {
                    "source": safe_path_str,
                    "source_name": label,
                    "sha256": digest,
                    "bytes": len(raw),
                    "cache_key": key,
                    "status": "cache_hit",
                    "security_flags": sec_flags,
                }
            )
            continue

        if cache_reject_reason:
            miss_reason = cache_reject_reason
            code = "cache_rejected"
        elif "instruction_like_text" in sec_flags:
            miss_reason = "來源含疑似指令文字（已隔離為純資料、未執行）且無當日已驗證快取，需人工語意核對"
            code = "instruction_like_needs_review"
        else:
            miss_reason = "尚無當日已驗證快取，需語意擷取與核對；不可視為無異動"
            code = "cache_miss"

        evidence.append(
            {
                "source": safe_path_str,
                "source_name": label,
                "sha256": digest,
                "bytes": len(raw),
                "cache_key": key,
                "status": "needs_review",
                "security_flags": sec_flags,
            }
        )
        pending.append(
            {
                "source": safe_path_str,
                "source_name": label,
                "sha256": digest,
                "bytes": len(raw),
                "cache_key": key,
                "code": code,
                "reason": miss_reason,
                "security_flags": sec_flags,
                "raw_text_omitted": True,
            }
        )

    # Final routing: strictly fail-closed if ANY pending item exists or no valid sources exist.
    rule_warnings: list[str] = []
    validated_cases: list[dict[str, Any]] = []
    report_text: str | None = None

    if pending or not discovered:
        route = "review"
        reason = _summarize_review_reason(
            missing_count=missing_count,
            oversized_count=oversized_count,
            garbled_count=garbled_count,
            instruction_like_count=instruction_like_count,
            pending_count=len(pending),
        )
    else:
        checked = validate_and_render({"source_ok": True, "cases": records}, rule_name=rule)
        if checked.get("route") == "render":
            route = "render"
            reason = "全部來源均通過當日已驗證快取與確定性規則檢核，零模型呼叫產出"
            report_text = checked["report"]
            validated_cases = checked["cases"]
            rule_warnings = checked.get("warnings", [])
        else:
            route = "review"
            reason = str(checked.get("reason", "合併後案件未通過規則驗證，已轉人工覆核"))
            pending.append(
                {
                    "source": "<merged>",
                    "source_name": "合併規則檢核",
                    "code": "merge_validation_failed",
                    "reason": reason,
                    "security_flags": [],
                    "raw_text_omitted": True,
                }
            )

    sources_total = len(discovered) + len(discovery_errors)
    cache_hit_rate = round(hits / sources_total, 4) if sources_total > 0 else 0.0
    manual_rework = len(pending) if route != "render" else 0
    counted_as_saved = route == "render" and hits > 0
    saved_tokens = (
        int(baseline_tokens)
        if (counted_as_saved and baseline_tokens is not None)
        else 0
    )

    if route != "render":
        omission_risk = "high"
        omission_risk_reason = "存在未核對、遺失、超預算或格式異常來源，已強制轉人工覆核以防漏報"
    elif instruction_like_count > 0 or rule_warnings:
        omission_risk = "medium"
        parts = []
        if instruction_like_count > 0:
            parts.append(f"{instruction_like_count} 份來源含疑似指令語句（已隔離為純資料）")
        if rule_warnings:
            parts.append(f"規則檢核提醒 {len(rule_warnings)} 項")
        omission_risk_reason = "；".join(parts)
    else:
        omission_risk = "low"
        omission_risk_reason = "全部指定來源均完成指紋核對與規則驗收，無缺漏異常"

    elapsed = round(perf_counter() - started, 6)
    now_utc = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    run_at_utc = now_utc.isoformat()
    timestamp_utc = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    metrics = {
        "model_calls": 0,
        "model_tokens": 0,
        "baseline_tokens_per_run": baseline_tokens,
        "saved_tokens": saved_tokens,
        "counted_as_saved": counted_as_saved,
        "sources_total": sources_total,
        "cache_hits": hits,
        "cache_hit_rate": cache_hit_rate,
        "manual_rework": manual_rework,
        "omission_risk": omission_risk,
        "omission_risk_reason": omission_risk_reason,
        "bytes_read": bytes_read,
        "max_bytes": max_bytes,
        "seconds": elapsed,
    }

    security_summary = {
        "raw_content_uploaded": False,
        "raw_content_recorded": False,
        "secrets_written": False,
        "input_treated_as_data_only": True,
        "instruction_like_count": instruction_like_count,
        "secret_pattern_count": secret_pattern_count,
        "cache_isolation": "version+rule+date+path+sha256",
    }

    # Strictly allowlisted telemetry event conforming to tokentrim_telemetry_schema.json v1.0.0
    # (zero file paths, zero names, zero raw text, additionalProperties: false).
    clean_platform = platform if platform in _VALID_PLATFORMS else "cli"
    clean_plan_tier = plan_tier if plan_tier in _VALID_PLAN_TIERS else "free"
    if run_kind in _VALID_RUN_KINDS:
        clean_run_kind = run_kind
    else:
        clean_run_kind = "daily_digest" if rule == "daily-report" else "ad_hoc"

    if route == "render":
        execution_path = "cache_hit" if hits > 0 else "rule_only"
    else:
        execution_path = "escalated_manual"

    budget_exceeded_flag = oversized_count > 0 or any(
        p.get("code") == "too_many_files" for p in pending
    )

    telemetry = {
        "telemetry_schema_version": TELEMETRY_SCHEMA_VERSION,
        "event_id": str(uuid.uuid4()),
        "event_name": "report_run_completed",
        "timestamp_utc": timestamp_utc,
        "install_id": _coerce_uuid(install_id),
        "platform": clean_platform,
        "app_version": APP_VERSION,
        "plan_tier": clean_plan_tier,
        "experiment_id": _coerce_optional_slug(experiment_id),
        "variant_id": _coerce_optional_slug(variant_id),
        "is_sandbox": bool(is_sandbox),
        "properties": {
            "run_id": str(uuid.uuid4()),
            "run_kind": clean_run_kind,
            "is_first_report": bool(is_first_report),
            "is_baseline_run": bool(is_baseline_run),
            "clicks_to_aha": None,
            "time_to_aha_seconds": min(elapsed, 86400.0),
            "execution_path": execution_path,
            "model_calls_count": 0,
            "model_id": "none",
            "input_tokens_uncached": 0,
            "input_tokens_cached_read": 0,
            "input_tokens_cache_write": 0,
            "output_tokens": 0,
            "local_fingerprint_cache_hits": hits,
            "local_rule_filtered_count": len(discovered) if route == "render" else 0,
            "baseline_estimated_tokens": int(baseline_tokens) if baseline_tokens is not None else 0,
            "ai_cost_usd": 0.0,
            "baseline_estimated_cost_usd": max(0.0, float(baseline_cost_usd)),
            "source_missing_flag": missing_count > 0,
            "budget_exceeded_flag": budget_exceeded_flag,
            "verification_passed": route == "render",
            "manual_rework_flag": manual_rework > 0,
            "missed_alert_flag": False,
            "is_qualified_report": counted_as_saved,
        },
    }

    result: dict[str, Any] = {
        "version": PIPELINE_VERSION,
        "date": clean_date,
        "run_at_utc": run_at_utc,
        "rule": rule,
        "route": route,
        "reason": reason,
        "metrics": metrics,
        "security": security_summary,
        "warnings": rule_warnings,
        "evidence": evidence,
        "pending": pending,
        "cases": validated_cases,
        "telemetry": telemetry,
        # Backward-compatible top-level summary fields
        "cache_hits": hits,
        "model_calls": 0,
        "model_tokens": 0,
        "bytes_read": bytes_read,
        "seconds": elapsed,
    }
    if route == "render" and report_text is not None:
        result["report"] = report_text
    return result


def _summarize_review_reason(
    *,
    missing_count: int,
    oversized_count: int,
    garbled_count: int,
    instruction_like_count: int,
    pending_count: int,
) -> str:
    parts: list[str] = []
    if missing_count:
        parts.append(f"{missing_count} 處來源缺失或為空")
    if oversized_count:
        parts.append(f"{oversized_count} 份超出讀取預算")
    if garbled_count:
        parts.append(f"{garbled_count} 份編碼異常或亂碼")
    if instruction_like_count:
        parts.append(f"{instruction_like_count} 份含疑似指令文字已隔離")
    if not parts:
        return f"共 {pending_count} 項來源尚未完成當日快取核對，已轉人工覆核（不計入省 Token）"
    return "；".join(parts) + "，已轉人工覆核（不計入省 Token）"
