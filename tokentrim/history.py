"""Local zero-content run ledger and 7-day weekly savings summary."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any


def append_run_history(history_path: Path, result: dict[str, Any]) -> dict[str, Any]:
    """Append an anonymized run ledger record to a local JSONL file (zero raw text)."""
    m = result.get("metrics", {})
    sec = result.get("security", {})
    record = {
        "recorded_at_utc": result.get("run_at_utc"),
        "date": result["date"],
        "version": result.get("version"),
        "rule": result.get("rule"),
        "route": result.get("route"),
        "model_calls": int(m.get("model_calls", 0)),
        "model_tokens": int(m.get("model_tokens", 0)),
        "saved_tokens": int(m.get("saved_tokens", 0)),
        "counted_as_saved": bool(m.get("counted_as_saved", False)),
        "sources_total": int(m.get("sources_total", 0)),
        "cache_hits": int(m.get("cache_hits", 0)),
        "cache_hit_rate": float(m.get("cache_hit_rate", 0.0)),
        "manual_rework": int(m.get("manual_rework", 0)),
        "omission_risk": m.get("omission_risk", "high"),
        "bytes_read": int(m.get("bytes_read", 0)),
        "seconds": float(m.get("seconds", 0.0)),
        "instruction_like_count": int(sec.get("instruction_like_count", 0)),
        "secret_pattern_count": int(sec.get("secret_pattern_count", 0)),
        "contains_raw_content": False,
    }
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def summarize_weekly(
    history_path: Path,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Aggregate trailing 7-day savings metrics without extrapolating missing days."""
    if end_date is not None:
        end_day = dt.date.fromisoformat(end_date)
    else:
        end_day = dt.date.today()
    start_day = end_day - dt.timedelta(days=6)

    records: list[dict[str, Any]] = []
    corrupted_lines = 0

    if history_path.exists():
        for raw_line in history_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                entry_day = dt.date.fromisoformat(entry["date"])
            except (ValueError, KeyError, TypeError):
                corrupted_lines += 1
                continue
            if start_day <= entry_day <= end_day:
                records.append(entry)

    daily_map: dict[str, dict[str, Any]] = {}
    for offset in range(7):
        day = (start_day + dt.timedelta(days=offset)).isoformat()
        daily_map[day] = {
            "date": day,
            "runs": 0,
            "render_runs": 0,
            "review_runs": 0,
            "model_calls": 0,
            "model_tokens": 0,
            "saved_tokens": 0,
            "cache_hits": 0,
            "sources_total": 0,
            "manual_rework": 0,
            "high_risk_runs": 0,
        }

    for rec in records:
        day = rec["date"]
        bucket = daily_map[day]
        bucket["runs"] += 1
        is_render = rec.get("route") == "render"
        if is_render:
            bucket["render_runs"] += 1
        else:
            bucket["review_runs"] += 1
        bucket["model_calls"] += int(rec.get("model_calls", 0))
        bucket["model_tokens"] += int(rec.get("model_tokens", 0))
        # Strictly count saved tokens ONLY on verified render runs.
        if is_render and rec.get("counted_as_saved") is True:
            bucket["saved_tokens"] += int(rec.get("saved_tokens", 0))
        bucket["cache_hits"] += int(rec.get("cache_hits", 0))
        bucket["sources_total"] += int(rec.get("sources_total", 0))
        bucket["manual_rework"] += int(rec.get("manual_rework", 0))
        if rec.get("omission_risk") == "high":
            bucket["high_risk_runs"] += 1

    daily_list = [daily_map[k] for k in sorted(daily_map.keys())]
    active_days = sum(1 for d in daily_list if d["runs"] > 0)
    total_runs = sum(d["runs"] for d in daily_list)
    render_runs = sum(d["render_runs"] for d in daily_list)
    review_runs = sum(d["review_runs"] for d in daily_list)
    total_model_calls = sum(d["model_calls"] for d in daily_list)
    total_model_tokens = sum(d["model_tokens"] for d in daily_list)
    total_saved_tokens = sum(d["saved_tokens"] for d in daily_list)
    total_cache_hits = sum(d["cache_hits"] for d in daily_list)
    total_sources = sum(d["sources_total"] for d in daily_list)
    total_manual_rework = sum(d["manual_rework"] for d in daily_list)
    high_risk_runs = sum(d["high_risk_runs"] for d in daily_list)
    avg_hit_rate = round(total_cache_hits / total_sources, 4) if total_sources > 0 else 0.0

    if active_days < 5:
        honest_note = (
            f"近 7 日僅累積 {active_days} 天實測紀錄（尚未達 PRD 連續 5 天對外驗證門檻），"
            "數據僅呈現實際已發生紀錄，不進行外推。"
        )
    else:
        honest_note = (
            f"近 7 日已累積 {active_days} 天實測紀錄，所有失敗與轉人工執行均已排除在省 Token 計算外。"
        )

    return {
        "period_start": start_day.isoformat(),
        "period_end": end_day.isoformat(),
        "active_days": active_days,
        "total_runs": total_runs,
        "render_runs": render_runs,
        "review_runs": review_runs,
        "total_model_calls": total_model_calls,
        "total_model_tokens": total_model_tokens,
        "total_saved_tokens": total_saved_tokens,
        "avg_cache_hit_rate": avg_hit_rate,
        "total_manual_rework": total_manual_rework,
        "high_risk_runs": high_risk_runs,
        "corrupted_lines_skipped": corrupted_lines,
        "honest_note": honest_note,
        "daily": daily_list,
    }
