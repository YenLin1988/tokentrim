"""Content-, date-, version-, and rule-isolated verified extraction cache."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .rules import validate_and_render
from .security import payload_contains_secret, redact_secrets


def make_cache_key(
    version: str,
    rule: str,
    date: str,
    resolved_path: str,
    digest: str,
) -> str:
    """Build an isolated SHA-256 cache key bound to version, rule, date, path, and content."""
    raw = f"{version}:{rule}:{date}:{resolved_path}:{digest}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def make_legacy_cache_key(
    version: str,
    date: str,
    resolved_path: str,
    digest: str,
) -> str:
    """Backward-compatible v1 key used by token_workbench (daily-report only)."""
    raw = f"{version}:{date}:{resolved_path}:{digest}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_cache(cache_path: Path | None) -> tuple[dict[str, Any], str | None]:
    """Load cache JSON fail-closed. Missing file is cold start; corrupt JSON flags error."""
    if cache_path is None:
        return {}, None
    if not cache_path.exists():
        return {}, None
    try:
        raw_text = cache_path.read_text(encoding="utf-8")
        parsed = json.loads(raw_text)
    except (OSError, UnicodeError, ValueError):
        return {}, "快取檔案損毀或格式錯誤，已停用快取並轉人工覆核"
    if not isinstance(parsed, dict):
        return {}, "快取檔案頂層格式必須為 JSON 物件，已停用快取並轉人工覆核"
    return parsed, None


def lookup_verified_entry(
    cache: dict[str, Any],
    *,
    version: str,
    rule: str,
    date: str,
    resolved_path: str,
    digest: str,
) -> tuple[dict[str, Any] | None, str | None]:
    """Return validated payload only when entry is verified and matches all isolation axes."""
    if not isinstance(cache, dict):
        return None, "快取資料結構異常"

    primary_key = make_cache_key(version, rule, date, resolved_path, digest)
    entry = cache.get(primary_key)

    # Support existing token_workbench verified_cache.json only for default daily-report rule.
    if entry is None and rule == "daily-report":
        legacy_key = make_legacy_cache_key(version, date, resolved_path, digest)
        entry = cache.get(legacy_key)

    if entry is None:
        return None, None

    if not isinstance(entry, dict) or entry.get("verified") is not True:
        return None, "快取項目未標記為已驗證（verified!=true），不可信任"

    # Cross-day / cross-version / cross-rule / content-tamper metadata defense-in-depth.
    expected_meta = {
        "date": date,
        "version": version,
        "rule": rule,
        "sha256": digest,
    }
    for meta_key, expected_val in expected_meta.items():
        if meta_key in entry and entry[meta_key] != expected_val:
            return None, f"快取隔離欄位（{meta_key}）與本次條件不符，已拒絕重用"
    if "source" in entry and entry["source"] not in (resolved_path, redact_secrets(resolved_path)):
        return None, "快取隔離欄位（source）與本次條件不符，已拒絕重用"

    payload = entry.get("payload")
    if payload_contains_secret(payload):
        return None, "快取項目含疑似敏感金鑰，已拒絕重用並轉人工覆核"

    checked = validate_and_render(payload, rule_name=rule)
    if checked.get("route") != "render":
        return None, f"快取內容未通過規則驗證：{checked.get('reason', '格式錯誤')}"

    return payload, None


def save_verified_entry(
    cache_path: Path,
    *,
    version: str,
    rule: str,
    date: str,
    resolved_path: str,
    digest: str,
    payload: dict[str, Any],
) -> str:
    """Validate and atomically store a verified extraction entry (zero raw source text, zero secrets)."""
    if payload_contains_secret(payload):
        raise ValueError("安全攔截：結構化資料疑似包含 API 金鑰或敏感憑證，拒絕寫入快取")

    checked = validate_and_render(payload, rule_name=rule)
    if checked.get("route") != "render":
        raise ValueError(f"結構化資料未通過規則驗證，拒絕寫入快取：{checked.get('reason')}")

    existing, err = load_cache(cache_path)
    if err is not None:
        raise ValueError(err)

    key = make_cache_key(version, rule, date, resolved_path, digest)
    updated = dict(existing)
    updated[key] = {
        "verified": True,
        "version": version,
        "rule": rule,
        "date": date,
        "source": redact_secrets(resolved_path),
        "sha256": digest,
        "payload": payload,
    }

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tokentrim-cache-", dir=str(cache_path.parent))
    try:
        os.chmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(updated, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_name, cache_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    return key
