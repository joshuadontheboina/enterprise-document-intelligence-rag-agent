"""Run against a fresh sample-only demo, using Python's standard library."""

import json
from urllib.request import Request, urlopen

cases = [
    ("When should I submit travel receipts?", "14 calendar days"),
    ("What is the daily meal allowance?", "₹850"),
    ("When does the optics lab open?", "8 AM"),
    ("When should I reserve the spectrometer?", "48 hours"),
    ("How long do I have to file expense vouchers?", "14 calendar days"),
    ("What is the population of Tokyo?", None),
    ("How many moons orbit Jupiter?", None),
]

if __name__ == "__main__":
    passed = 0
    for question, expected in cases:
        request = Request(
            "http://127.0.0.1:8000/api/query",
            data=json.dumps({"question": question}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=120) as response:
            result = json.load(response)
        ok = (
            result["status"] == "insufficient_evidence"
            if expected is None
            else any(expected in s["quote"] for s in result["sources"])
        )
        passed += int(ok)
        print("PASS" if ok else "MISS", question, "→", result["answer"])
    print(f"{passed}/{len(cases)} expected evidence or abstentions")
