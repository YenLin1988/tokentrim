"""TokenTrim: Local-first, rule-first, zero-raw-egress token-saving engine."""

from __future__ import annotations

__version__ = "0.1.0"
PIPELINE_VERSION = "extract-v1"

from .pipeline import run
from .rules import RULES, validate_and_render
from .history import append_run_history, summarize_weekly
from .html_report import render_html_report, render_weekly_html

__all__ = [
    "__version__",
    "PIPELINE_VERSION",
    "RULES",
    "run",
    "validate_and_render",
    "append_run_history",
    "summarize_weekly",
    "render_html_report",
    "render_weekly_html",
]
