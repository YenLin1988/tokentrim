"""Deterministic rule profiles and structured report validator/renderer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .security import (
    has_control_chars,
    has_instruction_like_text,
    payload_contains_secret,
    redact_secrets,
)

REQUIRED_CASE_FIELDS: tuple[str, ...] = ("name", "stage", "done", "blocker", "next")


@dataclass(frozen=True)
class RuleSpec:
    name: str
    title: str
    description: str
    max_lines: int
    require_quote: bool = False
    reject_instruction_fields: bool = False
    blocker_first: bool = False
    warn_on_unrecorded: bool = False


RULES: dict[str, RuleSpec] = {
    "daily-report": RuleSpec(
        name="daily-report",
        title="每日案件日報",
        description="預設規則：上限 10 行，保留所有異動、卡點與待裁示；無異動自動收斂為「無新事」。",
        max_lines=10,
        require_quote=False,
        reject_instruction_fields=False,
        blocker_first=False,
        warn_on_unrecorded=False,
    ),
    "strict-audit": RuleSpec(
        name="strict-audit",
        title="嚴格稽核模式",
        description="上限 5 行，強制每案附來源引句（quote），且攔截欄位中的疑似指令文字。",
        max_lines=5,
        require_quote=True,
        reject_instruction_fields=True,
        blocker_first=True,
        warn_on_unrecorded=True,
    ),
    "blocker-first": RuleSpec(
        name="blocker-first",
        title="卡點與待裁示優先",
        description="上限 10 行，優先置頂「需裁示」與有卡點案件，並針對「未載」欄位標示漏報提醒。",
        max_lines=10,
        require_quote=False,
        reject_instruction_fields=False,
        blocker_first=True,
        warn_on_unrecorded=True,
    ),
}


def list_rules() -> list[dict[str, Any]]:
    """Return serializable metadata for all supported rule profiles."""
    return [
        {
            "name": spec.name,
            "title": spec.title,
            "description": spec.description,
            "max_lines": spec.max_lines,
            "require_quote": spec.require_quote,
            "reject_instruction_fields": spec.reject_instruction_fields,
            "blocker_first": spec.blocker_first,
        }
        for spec in RULES.values()
    ]


def _is_valid_field_text(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    if not stripped:
        return False
    if any(ch in value for ch in "\r\n｜"):
        return False
    if has_control_chars(value):
        return False
    return True


def validate_and_render(data: Any, rule_name: str = "daily-report") -> dict[str, Any]:
    """Validate structured case records and render deterministically with 0 model calls."""
    if rule_name not in RULES:
        return {
            "route": "review",
            "reason": f"找不到規則「{rule_name}」，請使用 tokentrim rules 查看可用規則",
            "model_calls": 0,
        }
    spec = RULES[rule_name]

    if not isinstance(data, dict) or data.get("source_ok") is not True:
        return {
            "route": "review",
            "reason": "來源讀取失敗或尚未確認完整（source_ok 非 true）",
            "model_calls": 0,
        }

    # Fail-closed if any part of the structured payload contains API keys or credentials.
    if payload_contains_secret(data):
        return {
            "route": "review",
            "reason": "安全攔截：結構化資料疑似包含 API 金鑰或敏感憑證，已拒絕輸出與落檔並轉人工覆核",
            "model_calls": 0,
        }

    cases = data.get("cases")
    if not isinstance(cases, list):
        return {
            "route": "review",
            "reason": "缺少案件清單（cases 必須為陣列）",
            "model_calls": 0,
        }

    active_items: list[tuple[int, int, str, dict[str, Any]]] = []
    unchanged_names: list[str] = []
    normalized_cases: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_names: set[str] = set()

    for idx, case in enumerate(cases):
        if not isinstance(case, dict):
            return {
                "route": "review",
                "reason": f"第 {idx + 1} 筆案件格式錯誤（必須為物件）",
                "model_calls": 0,
            }

        for field in REQUIRED_CASE_FIELDS:
            if not _is_valid_field_text(case.get(field)):
                return {
                    "route": "review",
                    "reason": f"第 {idx + 1} 筆案件的「{field}」欄位缺漏或含非法換行／分隔符號",
                    "model_calls": 0,
                }

        name = case["name"].strip()
        safe_name = redact_secrets(name)
        if name in seen_names:
            return {
                "route": "review",
                "reason": f"案件名稱重複：「{safe_name}」，請先去重後再產出",
                "model_calls": 0,
            }
        if type(case.get("changed")) is not bool or type(case.get("decision")) is not bool:
            return {
                "route": "review",
                "reason": f"案件「{safe_name}」的異動或裁示狀態必須為明確布林值（true/false）",
                "model_calls": 0,
            }

        quote = case.get("quote")
        if spec.require_quote:
            if not _is_valid_field_text(quote):
                return {
                    "route": "review",
                    "reason": f"嚴格稽核模式要求案件「{safe_name}」附有效來源引句（quote）",
                    "model_calls": 0,
                }

        field_values = [case[f].strip() for f in REQUIRED_CASE_FIELDS]
        if isinstance(quote, str) and quote.strip():
            field_values.append(quote.strip())

        if any(has_instruction_like_text(val) for val in field_values):
            if spec.reject_instruction_fields:
                return {
                    "route": "review",
                    "reason": f"案件「{safe_name}」欄位含疑似指令文字，嚴格稽核模式已攔截並轉人工覆核",
                    "model_calls": 0,
                }
            warnings.append(f"案件「{safe_name}」欄位含疑似指令語句，已視為純文字呈現")

        seen_names.add(name)
        stage = case["stage"].strip()
        done = case["done"].strip()
        blocker = case["blocker"].strip()
        next_step = case["next"].strip()
        changed = case["changed"]
        decision = case["decision"]

        if spec.warn_on_unrecorded and ("未載" in blocker or "未載" in next_step):
            warnings.append(f"案件「{safe_name}」含「未載」欄位，建議複核是否缺漏原始回執")

        has_blocker = blocker != "無"
        is_active = changed or decision or has_blocker

        normalized_case: dict[str, Any] = {
            "name": name,
            "stage": stage,
            "done": done,
            "blocker": blocker,
            "next": next_step,
            "changed": changed,
            "decision": decision,
            "active": is_active,
        }
        if isinstance(quote, str) and quote.strip():
            normalized_case["quote"] = quote.strip()
        normalized_cases.append(normalized_case)

        if is_active:
            decision_label = "需裁示" if decision else "無需裁示"
            line = f"{name}｜{stage}｜{done}｜{blocker}｜{next_step}｜{decision_label}"
            # Priority bucket: 0 = decision required, 1 = blocker present, 2 = changed only
            priority = 0 if decision else (1 if has_blocker else 2)
            active_items.append((priority, idx, line, normalized_case))
        else:
            unchanged_names.append(name)

    if spec.blocker_first:
        active_items.sort(key=lambda item: (item[0], item[1]))

    lines = [item[2] for item in active_items]
    if lines and unchanged_names:
        lines.append("其餘無新事：" + "、".join(unchanged_names))

    if len(lines) > spec.max_lines:
        return {
            "route": "review",
            "reason": f"報告共 {len(lines)} 行，超過「{spec.title}」上限（{spec.max_lines} 行），請人工整理後交付",
            "model_calls": 0,
        }

    report_text = "\n".join(lines) if lines else "無新事"
    return {
        "route": "render",
        "rule": rule_name,
        "report": report_text,
        "cases": normalized_cases,
        "line_count": len(lines) if lines else 1,
        "warnings": warnings,
        "model_calls": 0,
    }
