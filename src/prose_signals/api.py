"""A small FastAPI app: one analysis endpoint plus the static demo page.

Run with ``prose-signals serve`` or ``uvicorn prose_signals.api:app``.
Submitted text is analyzed in memory and never stored or logged.
"""

from __future__ import annotations

import os
from importlib import resources
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__
from .analyzer import analyze, perplexity_available
from .samples import TITLES, list_samples, load_sample
from .signals.perplexity import PerplexityUnavailableError

MAX_CHARS = int(os.environ.get("PROSE_SIGNALS_MAX_CHARS", "50000"))


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_CHARS)
    perplexity: bool = False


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
        if "text" in loc:
            if err.get("type") == "string_too_long":
                detail = (
                    f"This demo takes up to {MAX_CHARS:,} characters "
                    f"(about {MAX_CHARS // 6:,} words). Try a shorter excerpt."
                )
            elif err.get("type") == "string_too_short":
                detail = "Text is empty."
            else:
                detail = "Send the text as a JSON string in the 'text' field."
            break
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> str:
    return resources.files("prose_signals.web").joinpath("index.html").read_text("utf-8")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": __version__,
        "max_chars": MAX_CHARS,
        "perplexity_available": perplexity_available(),
    }


@app.get("/api/samples")
def samples() -> list[dict[str, str]]:
    return [
        {"name": name, "title": TITLES[name], "description": desc, "text": load_sample(name)}
        for name, desc in list_samples().items()
    ]


@app.post("/api/analyze")
def analyze_text(req: AnalyzeRequest) -> dict[str, Any]:
    if not req.text.strip():
        raise HTTPException(status_code=422, detail="Text is empty.")
    try:
        report = analyze(req.text, use_perplexity=req.perplexity)
    except PerplexityUnavailableError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    return report.to_dict()
