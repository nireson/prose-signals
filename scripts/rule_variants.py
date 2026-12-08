"""Before and after for two openers rules, on the bundled samples.

Both rules were loosened after they fired on human text. This script re-runs the
18 bundled samples with each older rule put back, one at a time, and prints how
many texts the openers signal elevates (medium or high) in each group. Nothing is
generated; it only re-scores the shipped files.

    uv run python scripts/rule_variants.py
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager

from prose_signals import analyze
from prose_signals.samples import all_samples, load_sample
from prose_signals.signals import openers


def openers_elevated() -> dict[str, list[str]]:
    """Names of the samples whose openers signal is medium or high, by group."""
    out: dict[str, list[str]] = {"human": [], "model": []}
    for info in all_samples():
        report = analyze(load_sample(info.name))
        level = next(s.level for s in report.signals if s.key == "openers")
        if level != "low":
            out[info.kind].append(info.name)
    return out


@contextmanager
def _patched(**values):
    old = {k: getattr(openers, k) for k in values}
    for k, v in values.items():
        setattr(openers, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(openers, k, v)


VARIANTS: dict[str, Callable[[], object]] = {
    "shipped rules": lambda: _patched(),
    "old rule: a subject-first majority raises the level": lambda: _patched(
        NEUTRAL=frozenset(), THRESHOLDS={}
    ),
    "old rule: 3 sentences in a row on 'The'/'It' raise the level": lambda: _patched(
        COMMON_RUN_LENGTH=openers.RUN_LENGTH
    ),
}


def run() -> dict[str, dict[str, list[str]]]:
    results = {}
    for label, patch in VARIANTS.items():
        with patch():
            results[label] = openers_elevated()
    return results


def main() -> int:
    print("Openers elevated (medium or high), 9 human texts and 9 qwen3.5:9b drafts\n")
    print("| Rules | Human | Model |")
    print("|---|---|---|")
    for label, got in run().items():
        print(f"| {label} | {len(got['human'])} of 9 | {len(got['model'])} of 9 |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
