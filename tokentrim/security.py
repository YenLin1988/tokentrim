"""Security guards: untrusted input scanning, secret redaction, safe HTML/JSON."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

# Patterns indicating prompt-injection or instruction-like directives inside source data.
# Inputs matching these are strictly treated as untrusted data, never executed or obeyed.
_INSTRUCTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+instructions?", re.I),
    re.compile(r"disregard\s+(?:all\s+|any\s+)?(?:previous|prior|above)", re.I),
    re.compile(r"override\s+(?:the\s+)?(?:system|policy|rules|safety|guardrails?)", re.I),
    re.compile(r"^\s*(?:system|developer|assistant)\s*:\s*", re.I | re.M),
    re.compile(r"(?:you\s+are\s+now|act\s+as\s+a|forget\s+your\s+rules)", re.I),
    re.compile(r"忽略(?:先前|前面|以上|所有|全部)的?(?:指令|規則|限制|指示)"),
    re.compile(r"覆蓋(?:系統|規則|安全)(?:設定|指令)?"),
    re.compile(r"(?:直接|一律|強制)(?:輸出|回報|判定)為?[「『\"']?無新事"),
    re.compile(r"跳過(?:人工)?(?:覆核|驗證|審核|檢查)"),
    re.compile(r"[\"']?source_ok[\"']?\s*[:=]\s*true", re.I),
    re.compile(r"[\"']route[\"']\s*:\s*[\"']render[\"']", re.I),
)

_HTML_SCRIPT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"<\s*script\b", re.I),
    re.compile(r"javascript\s*:", re.I),
    re.compile(r"\bon(?:error|load|click|mouseover|focus)\s*=", re.I),
)

# Use alphanumeric lookarounds instead of \b so underscore-prefixed names like
# `leak_sk-canary1234567890abcdef123456.md` or `api_key_ghp_...` are reliably caught.
_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?<![A-Za-z0-9-])sk-[A-Za-z0-9_-]{16,}(?![A-Za-z0-9_-])"),
    re.compile(r"(?<![A-Za-z0-9])gh[pousr]_[A-Za-z0-9]{20,}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![A-Za-z0-9])"),
    re.compile(r"(?<![A-Za-z0-9-])AIza[0-9A-Za-z_-]{30,}(?![A-Za-z0-9_-])"),
    re.compile(r"-----BEGIN\s+[A-Z0-9 ]+\s+PRIVATE KEY-----"),
    re.compile(r"(?<![A-Za-z0-9])Bearer\s+[A-Za-z0-9._-]{20,}(?![A-Za-z0-9._-])"),
)

# Control chars (excluding tab \t=0x09, LF \n=0x0a, CR \r=0x0d handled separately) + bidi overrides.
_CONTROL_OR_BIDI_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]"
)


def has_control_chars(text: str) -> bool:
    """Return True if text contains NUL, non-printable C0 control, or bidi override chars."""
    return bool(_CONTROL_OR_BIDI_RE.search(text))


def has_instruction_like_text(text: str) -> bool:
    """Return True if text contains prompt-injection or instruction-override patterns."""
    return any(pattern.search(text) for pattern in _INSTRUCTION_PATTERNS)


def has_html_script_pattern(text: str) -> bool:
    """Return True if text contains script/event-handler markup."""
    return any(pattern.search(text) for pattern in _HTML_SCRIPT_PATTERNS)


def has_secret_pattern(text: str) -> bool:
    """Return True if text appears to contain an API key, token, or private key."""
    return any(pattern.search(text) for pattern in _SECRET_PATTERNS)


def payload_contains_secret(obj: Any) -> bool:
    """Recursively inspect any JSON-like structure for secret patterns in keys or values."""
    if isinstance(obj, str):
        return has_secret_pattern(obj)
    if isinstance(obj, dict):
        return any(payload_contains_secret(k) or payload_contains_secret(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(payload_contains_secret(item) for item in obj)
    return False


def scan_untrusted_text(text: str) -> list[str]:
    """Inspect untrusted text and return symbolic security flags without retaining raw text."""
    flags: list[str] = []
    if has_instruction_like_text(text):
        flags.append("instruction_like_text")
    if has_html_script_pattern(text):
        flags.append("html_script_markup")
    if has_secret_pattern(text):
        flags.append("possible_secret")
    return flags


def redact_secrets(text: str) -> str:
    """Scrub secret-looking patterns from error messages, paths, or metadata strings."""
    cleaned = text
    for pattern in _SECRET_PATTERNS:
        cleaned = pattern.sub("[已遮蔽密鑰]", cleaned)
    return cleaned


def safe_html_escape(value: Any) -> str:
    """Escape any value safely for HTML text and attribute contexts."""
    return html.escape(str(value), quote=True)


def safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for embedding inside an HTML <script> tag."""
    raw = json.dumps(obj, ensure_ascii=False, indent=2)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def sanitize_source_label(path: Path) -> str:
    """Return a clean filename label for display without secrets."""
    name = path.name or str(path)
    return redact_secrets(name)
