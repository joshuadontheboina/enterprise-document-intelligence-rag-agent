"""Run against a fresh sample-only demo, using an isolated cookie jar."""

import os
from pathlib import Path

import httpx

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
    with httpx.Client(
        trust_env=False,
        base_url="http://127.0.0.1:8000/api/",
        timeout=120,
        headers={"X-Atlas-Code": os.getenv("ATLAS_PASSCODE", "")},
    ) as client:
        for name in ("Travel-policy.txt", "Lab-handbook.md"):
            client.post(
                "documents", files={"file": (name, Path("examples", name).read_bytes())}
            ).raise_for_status()
        for question, expected in cases:
            result = (
                client.post("query", json={"question": question})
                .raise_for_status()
                .json()
            )
            ok = (
                result["status"] == "insufficient_evidence"
                if expected is None
                else any(expected in s["quote"] for s in result["sources"])
            )
            passed += int(ok)
            print("PASS" if ok else "MISS", question, "→", result["answer"])
        client.delete("documents").raise_for_status()
    print(f"{passed}/{len(cases)} expected evidence or abstentions")
