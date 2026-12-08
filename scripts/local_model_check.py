"""Generate short drafts with a local model through Ollama and report which signals fire.

This is a sanity check, not a detector benchmark. It asks a local model for a
handful of short news and feature drafts on made-up topics, runs prose-signals
on each, and prints a table of how often each signal was elevated, plus the
stock phrases it found. Generated text is kept in memory unless you pass
--save-dir (keep that outside the repo).

    uv run python scripts/local_model_check.py --model qwen3.5:9b -n 6

To compare against human writing, pass --human-dir with a folder of .txt files
(public-domain or licensed text you have the right to use; keep it outside the
repo). The table then gets a second column, plus the median variation score
for each group. --drafts-dir re-scores drafts saved by an earlier --save-dir
run instead of generating new ones.

Needs a running Ollama server (OLLAMA_HOST, default http://localhost:11434)
unless --drafts-dir is given.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from prose_signals import Report, analyze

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


# Short names for the per-file lines, matching the labels in the table.
SHORT = {
    "burstiness": "rhythm",
    "openers": "openers",
    "transitions": "stock phrases",
    "passive": "passive",
    "perplexity": "perplexity",
}


class Tally:
    """Counts how often each signal is elevated across a group of texts."""

    def __init__(self) -> None:
        self.n = 0
        self.elevated: Counter[str] = Counter()
        self.phrases: Counter[str] = Counter()
        self.variation: list[float] = []
        self.labels: dict[str, str] = {}

    def add(self, report: Report) -> str:
        self.n += 1
        levels = []
        for sig in report.signals:
            self.labels[sig.key] = sig.label
            if sig.level != "low":
                self.elevated[sig.key] += 1
            levels.append(f"{SHORT.get(sig.key, sig.key)}={sig.level}")
            if sig.key == "transitions":
                self.phrases.update(sig.details["counts"])
            if sig.key == "burstiness" and sig.measured:
                self.variation.append(sig.value)
        return " ".join(levels)

    def median_variation(self) -> str:
        return f"{statistics.median(self.variation):.2f}" if self.variation else "n/a"


def _txt_files(folder: Path, what: str) -> list[Path]:
    """The .txt files in ``folder``, or a plain error when there are none."""
    if not folder.is_dir():
        raise SystemExit(f"The {what} folder {folder} doesn't exist.")
    files = sorted(folder.glob("*.txt"))
    if not files:
        raise SystemExit(f"The {what} folder {folder} has no .txt files.")
    return files


def _plural(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default="qwen3.5:9b")
    ap.add_argument("-n", type=int, default=6, help=f"Number of drafts (max {len(PROMPTS)}).")
    ap.add_argument("--save-dir", type=Path, help="Optional folder for the generated drafts.")
    ap.add_argument("--drafts-dir", type=Path, help="Score saved drafts instead of generating.")
    ap.add_argument("--human-dir", type=Path, help="Folder of human-written .txt files to compare.")
    args = ap.parse_args()
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    if not host.startswith("http"):
        host = "http://" + host

    # Check folders before spending any model time.
    human_files = _txt_files(args.human_dir, "--human-dir") if args.human_dir else []
    model = Tally()
    if args.drafts_dir:
        for path in _txt_files(args.drafts_dir, "--drafts-dir"):
            levels = model.add(analyze(path.read_text(encoding="utf-8")))
            print(f"{path.name}: {levels}", file=sys.stderr)
    else:
        for i, prompt in enumerate(PROMPTS[: min(args.n, len(PROMPTS))], 1):
            try:
                text = generate(host, args.model, prompt)
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    print(
                        f"Ollama is running, but the model {args.model} isn't pulled. "
                        f"Try: ollama pull {args.model}",
                        file=sys.stderr,
                    )
                else:
                    print(f"Ollama returned an error ({exc.code}): {exc.reason}", file=sys.stderr)
                return 1
            except OSError as exc:
                print(f"Could not reach Ollama at {host}: {exc}", file=sys.stderr)
                return 1
            if args.save_dir:
                args.save_dir.mkdir(parents=True, exist_ok=True)
                (args.save_dir / f"draft-{i}.txt").write_text(text, encoding="utf-8")
            report = analyze(text)
            print(f"draft {i}: {report.word_count} words, {model.add(report)}", file=sys.stderr)

    human = Tally()
    if human_files:
        for path in human_files:
            levels = human.add(analyze(path.read_text(encoding="utf-8")))
            print(f"human {path.name}: {levels}", file=sys.stderr)

    source = args.drafts_dir.name if args.drafts_dir else args.model
    print(
        f"\n{_plural(model.n, 'draft')} from {source}"
        + (f", {_plural(human.n, 'human text')}" if human.n else "")
    )
    print()
    if human.n:
        print("| Signal | Model drafts elevated | Human texts elevated |")
        print("|---|---|---|")
        for key, label in model.labels.items():
            m, h = model.elevated[key], human.elevated[key]
            print(f"| {label} | {m} of {model.n} | {h} of {human.n} |")
        print(
            f"| Median variation score (rhythm) | {model.median_variation()} | "
            f"{human.median_variation()} |"
        )
    else:
        print("| Signal | Elevated (medium or high) |")
        print("|---|---|")
        for key, label in model.labels.items():
            print(f"| {label} | {model.elevated[key]} of {model.n} |")
        print(f"\nMedian variation score (rhythm): {model.median_variation()}")
    if model.phrases:
        top = ", ".join(f"{p} x{c}" for p, c in model.phrases.most_common(10))
        print(f"\nMost common stock phrases in the drafts: {top}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
