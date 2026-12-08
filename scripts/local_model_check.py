"""Generate short drafts with a local model through Ollama and report which signals fire.

This is a sanity check, not a detector benchmark. It asks a local model for a
handful of short news and feature drafts on made-up topics, runs prose-signals
on each, and prints a table of how often each signal was elevated, plus the
stock phrases it found. Generated text is kept in memory unless you pass
--save-dir (keep that outside the repo).

    uv run python scripts/local_model_check.py --model qwen3.5:9b -n 6

Needs a running Ollama server (OLLAMA_HOST, default http://localhost:11434).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from prose_signals import analyze

PROMPTS = [
    "Write a 250-word local news story about a small town council approving a new library "
    "budget. Invent the names.",
    "Write a 250-word feature lede about a family-run bakery that has stayed open for 60 "
    "years. Invent the details.",
    "Write a 250-word explainer on why regional newspapers are switching to paid " "subscriptions.",
    "Write a 250-word news story about a county road closing for bridge repairs. Invent the "
    "names and dates.",
    "Write a 250-word profile opening about a high school robotics coach. Invent the details.",
    "Write a 250-word explainer about how city water quality is tested each year.",
    "Write a 250-word news story about a minor-league baseball team getting a new stadium "
    "lease. Invent the details.",
    "Write a 250-word feature about volunteers restoring a historic train depot. Invent the "
    "details.",
]
SYSTEM = "You are a staff writer. Reply with the article text only: no headline, no notes."


def generate(host: str, model: str, prompt: str) -> str:
    body = {
        "model": model,
        "stream": False,
        "think": False,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "options": {"temperature": 0.7, "num_predict": 600},
    }
    req = urllib.request.Request(
        f"{host.rstrip('/')}/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.load(resp)["message"]["content"].strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default="qwen3.5:9b")
    ap.add_argument("-n", type=int, default=6, help=f"Number of drafts (max {len(PROMPTS)}).")
    ap.add_argument("--save-dir", type=Path, help="Optional folder for the generated drafts.")
    args = ap.parse_args()
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    if not host.startswith("http"):
        host = "http://" + host

    elevated: Counter[str] = Counter()
    phrases: Counter[str] = Counter()
    labels: dict[str, str] = {}
    n = min(args.n, len(PROMPTS))
    for i, prompt in enumerate(PROMPTS[:n], 1):
        try:
            text = generate(host, args.model, prompt)
        except OSError as exc:
            print(f"Could not reach Ollama at {host}: {exc}", file=sys.stderr)
            return 1
        if args.save_dir:
            args.save_dir.mkdir(parents=True, exist_ok=True)
            (args.save_dir / f"draft-{i}.txt").write_text(text, encoding="utf-8")
        report = analyze(text)
        levels = []
        for sig in report.signals:
            labels[sig.key] = sig.label
            if sig.level != "low":
                elevated[sig.key] += 1
            levels.append(f"{sig.key}={sig.level}")
            if sig.key == "transitions":
                phrases.update(sig.details["counts"])
        print(f"draft {i}: {report.word_count} words, {' '.join(levels)}", file=sys.stderr)

    print(f"\n{n} drafts from {args.model}\n")
    print("| Signal | Elevated (medium or high) |")
    print("|---|---|")
    for key, label in labels.items():
        print(f"| {label} | {elevated[key]} of {n} |")
    if phrases:
        top = ", ".join(f'"{p}" x{c}' for p, c in phrases.most_common(10))
        print(f"\nMost common stock phrases: {top}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
