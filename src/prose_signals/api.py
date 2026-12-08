"""A small FastAPI app: one analysis endpoint plus the static demo page.

Run with ``prose-signals serve`` or ``uvicorn prose_signals.api:app``.
Submitted text is analyzed in memory and never stored or logged.
"""

from __future__ import annotations

import os
from importlib import resources
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import __version__
from .analyzer import analyze, perplexity_available
from .samples import TITLES, list_samples, load_sample, suggested_phrases
from .signals.perplexity import PerplexityUnavailableError

MAX_CHARS = int(os.environ.get("PROSE_SIGNALS_MAX_CHARS", "50000"))


MAX_PHRASES = 200
MAX_PHRASE_CHARS = 80

Phrase = Annotated[str, StringConstraints(max_length=MAX_PHRASE_CHARS)]


class AnalyzeRequest(BaseModel):
    # Unknown fields are refused, so a typo ("extra_phrase") comes back as a plain
    # error instead of being silently ignored.
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_CHARS)
    perplexity: bool = False
    # Your own stock phrases (a house list or brand-voice banned words), added to
    # the built-in list for this request only.
    extra_phrases: list[Phrase] = Field(default_factory=list, max_length=MAX_PHRASES)


app = FastAPI(
    title="prose-signals",
    version=__version__,
    description="Measure the stylistic signals AI-text detectors use. Never rewrites text.",
)


@app.exception_handler(RequestValidationError)
async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return one plain sentence instead of Pydantic's error list, and never echo the text."""
    detail = "The request was not valid."
    for err in exc.errors():
        loc = err.get("loc", ())
        if err.get("type") == "extra_forbidden":
            name = str(loc[-1])[:40] if loc else "?"
            detail = (
                f"Unknown field '{name}'. The fields are 'text', 'perplexity' and "
                "'extra_phrases'."
            )
            break
        if "extra_phrases" in loc:
            detail = (
                f"'extra_phrases' takes a list of up to {MAX_PHRASES} phrases of up to "
                f"{MAX_PHRASE_CHARS} characters each."
            )
            break
        if "text" in loc:
            if err.get("type") == "string_too_long":
                detail = (
                    f"This demo takes up to {MAX_CHARS:,} characters "
                    f"(about {_round_words(MAX_CHARS // 6):,} words). Try a shorter excerpt."
                )
            elif err.get("type") == "string_too_short":
                detail = "Text is empty."
            else:
                detail = "Send the text as a JSON string in the 'text' field."
            break
    return JSONResponse(status_code=422, content={"detail": detail})


def _round_words(n: int) -> int:
    """8,333 reads as false precision; say "about 8,000"."""
    return max(1000, round(n, -3)) if n >= 1000 else n


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> str:
    return resources.files("prose_signals.web").joinpath("index.html").read_text("utf-8")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": __version__,
        "max_chars": MAX_CHARS,
        "max_phrases": MAX_PHRASES,
        "perplexity_available": perplexity_available(),
    }


@app.get("/api/samples")
def samples() -> list[dict[str, Any]]:
    return [
        {
            "name": name,
            "title": TITLES[name],
            "description": desc,
            "text": load_sample(name),
            "phrases": suggested_phrases(name),
        }
        for name, desc in list_samples().items()
    ]


@app.post("/api/analyze")
def analyze_text(req: AnalyzeRequest) -> dict[str, Any]:
    if not req.text.strip():
        raise HTTPException(status_code=422, detail="Text is empty.")
    try:
        report = analyze(req.text, use_perplexity=req.perplexity, extra_phrases=req.extra_phrases)
    except PerplexityUnavailableError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    return report.to_dict()
