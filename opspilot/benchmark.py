"""Compare deterministic diagnosis to labels for 30 synthetic fault cases."""

import json

from .diagnosis import CAUSES, diagnose

CASES = [
    ("application_error", ["HTTP 500: internal server error"], {}),
    ("application_error", ["Traceback: KeyError in ticket handler"], {}),
    ("application_error", ["Exception while saving ticket"], {}),
    ("application_error", ["HTTP 500 from database adapter"], {}),
    ("application_error", ["ValueError parsing request body"], {}),
    ("application_error", ["Unhandled exception in API route"], {}),
    ("latency", ["request timeout after 4 seconds"], {}),
    ("latency", ["slow request exceeded target"], {}),
    ("latency", ["upstream timeout from ticket service"], {}),
    ("latency", ["p95 latency above threshold"], {"latency_ms": 2500}),
    ("latency", ["database query timeout"], {}),
    ("latency", ["request latency increased after traffic spike"], {}),
    ("memory_pressure", ["OOMKilled: container restarted"], {}),
    ("memory_pressure", ["out of memory allocating response"], {}),
    ("memory_pressure", ["memory pressure critical"], {}),
    ("memory_pressure", ["heap usage high"], {"memory_percent": 94}),
    ("memory_pressure", ["pod killed due to memory limit"], {}),
    ("memory_pressure", ["memory usage rising continuously"], {}),
    ("deployment_regression", ["new release 9af2 deployed"], {}),
    ("deployment_regression", ["deploy completed; errors increased"], {}),
    ("deployment_regression", ["image digest changed before alert"], {}),
    ("deployment_regression", ["rollback candidate is previous release"], {}),
    ("deployment_regression", ["new deployment followed by failing health checks"], {}),
    ("deployment_regression", ["release regression suspected"], {}),
    ("unknown", ["ticket count gauge updated"], {}),
    ("unknown", ["health check returned normal"], {}),
    ("unknown", ["customer opened ticket"], {}),
    ("unknown", ["network packet count changed"], {}),
    ("unknown", ["worker queue has pending items"], {}),
    ("unknown", ["background sync finished"], {}),
]


def evaluate() -> dict[str, object]:
    matrix = {expected: {actual: 0 for actual in CAUSES} for expected in CAUSES}
    misses = []
    for index, (expected, logs, metrics) in enumerate(CASES, 1):
        actual = diagnose(logs, metrics).cause
        matrix[expected][actual] += 1
        if actual != expected:
            misses.append({"case": index, "expected": expected, "predicted": actual, "log": logs[0]})
    correct = len(CASES) - len(misses)
    return {"cases": len(CASES), "correct": correct, "accuracy": correct / len(CASES),
            "confusion_matrix": matrix, "failures": misses}


def main() -> None:
    print(json.dumps(evaluate(), indent=2))


if __name__ == "__main__":
    main()
