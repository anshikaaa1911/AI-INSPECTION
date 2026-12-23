"""Deterministic diagnosis baseline over normalized, scrubbed evidence."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable


CAUSES = ("application_error", "latency", "memory_pressure", "deployment_regression", "unknown")
FIXES = ("restart", "scale", "rollback")

_SECRET_PATTERNS = (
    (re.compile(r"(?i)\b(authorization\s*:\s*bearer)\s+[^\s,;]+"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|password|token)\s*[:=]\s*[^\s,;]+"), r"\1=[REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL REDACTED]"),
    (re.compile(r"(?<!\d)(?:\+?\d[\d .()-]{7,}\d)(?!\d)"), "[PHONE REDACTED]"),
)


def scrub_evidence(value: str) -> str:
    """Strip common secrets and personal identifiers before model use."""
    cleaned = value[:20_000]
    for pattern, replacement in _SECRET_PATTERNS:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


@dataclass(frozen=True)
class Diagnosis:
    cause: str
    confidence: float
    suggested_fix: str
    evidence: tuple[str, ...]
    source: str = "rules"


def diagnose(logs: Iterable[str], metrics: dict[str, float] | None = None) -> Diagnosis:
    """Pick a likely cause using simple, inspectable signals."""
    lines = [scrub_evidence(str(line)) for line in logs]
    text = "\n".join(lines).lower()
    metrics = metrics or {}
    evidence: list[str] = []
    if metrics.get("memory_percent", 0) >= 85 or any(s in text for s in ("out of memory", "oomkilled", "memory pressure", "memory limit", "memory usage")):
        cause, confidence, fix = "memory_pressure", 0.9, "scale"
        evidence.extend([line for line in lines if any(s in line.lower() for s in ("memory", "oom"))])
    elif metrics.get("latency_ms", 0) >= 2000 or any(s in text for s in ("timeout", "latency", "slow request")):
        cause, confidence, fix = "latency", 0.82, "scale"
        evidence.extend([line for line in lines if any(s in line.lower() for s in ("timeout", "latency", "slow"))])
    elif any(s in text for s in ("rollback", "new release", "deploy", "image digest", "release regression")):
        cause, confidence, fix = "deployment_regression", 0.78, "rollback"
        evidence.extend([line for line in lines if any(s in line.lower() for s in ("rollback", "release", "deploy", "image digest"))])
    elif any(s in text for s in ("exception", "traceback", "http 500", "internal server error", "valueerror", "keyerror")):
        cause, confidence, fix = "application_error", 0.78, "restart"
        evidence.extend([line for line in lines if any(s in line.lower() for s in ("exception", "traceback", "500", "error"))])
    else:
        cause, confidence, fix = "unknown", 0.3, "restart"
        evidence.extend(lines[:3])
    safe_evidence = tuple(evidence[:5])
    return Diagnosis(cause, confidence, fix, safe_evidence)
