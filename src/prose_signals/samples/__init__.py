"""Sample texts written for this project, used by the CLI, the web demo and the tests."""

from __future__ import annotations

from importlib import resources

DESCRIPTIONS: dict[str, str] = {
    "field-notes": "A reporter's notes from a flooded town: uneven, specific, human rhythm.",
    "stock-explainer": "A deliberately formulaic explainer that trips most signals.",
    "agency-memo": "A dry institutional memo: human, but heavy on passive voice.",
    "bakery-newsletter": (
        "A template-style shop newsletter. Try it with the brand-voice phrase list."
    ),
}


TITLES: dict[str, str] = {
    "field-notes": "Human field notes",
    "stock-explainer": "Formulaic explainer",
    "agency-memo": "Dry agency memo",
    "bakery-newsletter": "Shop newsletter",
}


# A phrase list that goes with a sample, to show what a house list adds. The file
# is a copy of examples/brand-voice-phrases.txt (a test keeps the two in step).
PHRASE_LISTS: dict[str, str] = {"bakery-newsletter": "brand-voice-phrases.txt"}


def suggested_phrases(name: str) -> list[str]:
    """The phrase list paired with a sample, or [] when it has none."""
    if name not in PHRASE_LISTS:
        return []
    raw = resources.files(__package__).joinpath(PHRASE_LISTS[name]).read_text(encoding="utf-8")
    lines = (line.strip() for line in raw.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def list_samples() -> dict[str, str]:
    return dict(DESCRIPTIONS)


def load_sample(name: str) -> str:
    if name not in DESCRIPTIONS:
        raise KeyError(f"Unknown sample {name!r}. Choose from: {', '.join(DESCRIPTIONS)}")
    return resources.files(__package__).joinpath(f"{name}.txt").read_text(encoding="utf-8")
