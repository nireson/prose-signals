"""Sample texts written for this project, used by the CLI, the web demo and the tests."""

from __future__ import annotations

from importlib import resources

DESCRIPTIONS: dict[str, str] = {
    "field-notes": "A reporter's notes from a flooded town: uneven, specific, human rhythm.",
    "stock-explainer": "A deliberately formulaic explainer that trips most signals.",
    "agency-memo": "A dry institutional memo: human, but heavy on passives and repetitive openers.",
}


TITLES: dict[str, str] = {
    "field-notes": "Human field notes",
    "stock-explainer": "Formulaic explainer",
    "agency-memo": "Dry agency memo",
}


def list_samples() -> dict[str, str]:
    return dict(DESCRIPTIONS)


def load_sample(name: str) -> str:
    if name not in DESCRIPTIONS:
        raise KeyError(f"Unknown sample {name!r}. Choose from: {', '.join(DESCRIPTIONS)}")
    return resources.files(__package__).joinpath(f"{name}.txt").read_text(encoding="utf-8")
