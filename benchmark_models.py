"""Offline baseline model-router evaluation. No paid providers or user data."""
import json
import tempfile
import time
from pathlib import Path
from model_router import invoke_provider


def evaluate():
    cases = [
        ("offline_echo", {"kind":"echo"}, "hello", "hello"),
        ("offline_echo", {"kind":"echo"}, "مرحبا", "مرحبا"),
        ("offline_words", {"kind":"words"}, "one two three", "3"),
        ("offline_words", {"kind":"words"}, "a\nb\tc", "3"),
    ]
    rows = []
    for name, config, prompt, expected in cases:
        start = time.perf_counter()
        actual = invoke_provider(config,prompt)
        rows.append({"provider":name,"expected":expected,"actual":actual,
                     "passed":actual==expected,"elapsed_ms":round((time.perf_counter()-start)*1000,3)})
    return {"kind":"offline deterministic baseline, not LLM quality",
            "passed":sum(r["passed"] for r in rows),"total":len(rows),"cases":rows}


if __name__ == "__main__":
    result=evaluate()
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result["passed"]==result["total"] else 1)
