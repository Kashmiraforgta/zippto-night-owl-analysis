"""
eval_ask.py – automated evaluation of ask.py against known answers.

Run:
    python eval_ask.py

Reads .streamlit/secrets.toml if LLM_API_KEY is not in the environment.
Retries on 429 (handled inside ask.py already, but we also pause between questions).
Prints every question, the answer, whether it passed, and a final score.
Failures are shown in full — nothing is hidden.
"""
from __future__ import annotations

import re
import time

# ------------------------------------------------------------------
# Test cases: (question, check_fn_or_string)
# check_fn: callable(answer_str) -> bool
# string: the answer must contain this substring (case-insensitive)
# ------------------------------------------------------------------

def _has(pattern: str):
    """Return a checker that passes if the answer contains the pattern (regex)."""
    def _check(ans: str) -> bool:
        return bool(re.search(pattern, ans, re.IGNORECASE))
    _check.__doc__ = f"contains /{pattern}/"
    return _check

CASES: list[tuple[str, object]] = [
    (
        "How many delivered orders are there after cleaning?",
        _has(r"316[,.]?981"),
    ),
    (
        "What is the contribution margin per order for night orders since launch?",
        _has(r"-\s*₹?\s*21\.5[0-9]"),
    ),
    (
        "What is the contribution margin per order for day orders since launch?",
        _has(r"₹?\s*97\.1[0-9]"),
    ),
    (
        "What is the night repeat rate — of customers with at least one night order since launch, what % placed 2 or more?",
        _has(r"85\.7[0-9]"),
    ),
    (
        "Which city has the most negative contribution margin per night order since launch?",
        _has(r"hyderabad|hyd"),
    ),
    (
        "What is the % lift in night orders per user for the free-delivery group vs control?",
        _has(r"14\.8[0-9]"),
    ),
    (
        "What is the on-time delivery % for night orders and day orders since launch?",
        _has(r"80\.3[0-9]"),   # night on-time
    ),
    (
        "What is the net GMV by city since launch, ranked highest to lowest?",
        _has(r"bengaluru"),
    ),
]

# ------------------------------------------------------------------

def run_eval():
    from ask import ask  # import here so secrets load before evaluation

    passed = 0
    total  = len(CASES)

    print(f"\n{'='*70}")
    print(f"  eval_ask.py  –  {total} questions")
    print(f"{'='*70}\n")

    for i, (question, checker) in enumerate(CASES, 1):
        print(f"[{i}/{total}] {question}")
        try:
            answer = ask(question)
        except Exception as exc:
            print(f"  ERROR: {exc}")
            print(f"  FAIL\n")
            continue

        # Evaluate
        if callable(checker):
            ok = checker(answer)
            criterion = checker.__doc__ or "custom check"
        else:
            ok = checker.lower() in answer.lower()
            criterion = f"contains '{checker}'"

        status = "PASS" if ok else "FAIL"
        passed += ok

        print(f"  Criterion : {criterion}")
        print(f"  Answer    : {answer[:400]}{'…' if len(answer) > 400 else ''}")
        print(f"  {status}\n")

        # Be gentle with the rate limit between questions
        time.sleep(1.5)

    print(f"{'='*70}")
    print(f"  Score: {passed}/{total}  ({'%.0f' % (100*passed/total)}%)")
    print(f"{'='*70}\n")

    return passed, total


if __name__ == "__main__":
    run_eval()
