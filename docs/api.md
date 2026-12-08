# CLI, Python and HTTP API

The same analyzer sits behind the command line, a Python function and a small HTTP API. Text is analyzed in memory and never stored.

## Command line

```bash
uv run prose-signals samples                                   # the 18 bundled samples, labeled human or MODEL
uv run prose-signals check --sample evening-star-1900-galveston --highlight
uv run prose-signals check my-draft.txt --json
pbpaste | uv run prose-signals check -                         # from standard input
uv run prose-signals check my-draft.txt --phrases house-list.txt
uv run prose-signals check my-draft.txt --fail-on high         # exit status 3 if any signal is high
uv run prose-signals results                                   # the results table on every sample
uv run prose-signals serve --port 8001                         # web page and API
```

- `check --sample` prints a provenance line first (human or model output, credit, source link), except with `--json`.
- `--highlight` prints the text with each signal's passages colored. With `--no-color` or `NO_COLOR=1`, phrases are marked `[[ ]]` and longer passages `<< >>`.
- `--fail-on medium|high` exits with status 3 when any signal reaches that level, so a script can stop on a flagged draft without parsing JSON. A text too short for a fair read never trips it.
- Errors are one plain sentence with exit status 1: an empty file, a file that isn't UTF-8 text, an unknown sample name, or input over the size cap (50,000 characters by default, `PROSE_SIGNALS_MAX_CHARS`, shared with the API).

![prose-signals check on the qwen3.5:9b draft about the 1900 Galveston relief, in a dark terminal: a MODEL OUTPUT provenance banner, then one block per signal with its level, explanation, advice and flagged passages.](cli.png)

## Python

```python
from prose_signals import analyze

report = analyze(open("draft.txt").read(), extra_phrases=["roadmap", "best-in-class"])
for signal in report.elevated:
    print(signal.label, signal.level, signal.explanation)
    for span in signal.spans:
        print("  ", report.text[span.start:span.end], "->", span.note)
```

Pass `scorer=` with any `Callable[[str], float]` that returns a perplexity to use a different language model (`perplexity.OpenAICompatScorer` covers OpenAI-style servers).

## HTTP API

Run `uv run prose-signals serve`; interactive docs are at `/docs`.

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/analyze` | `{"text": "...", "perplexity": false, "extra_phrases": ["roadmap"]}` | word and sentence counts, per-signal results with character spans, and `segments` that tile the text for highlighting |
| `GET` | `/api/samples` | | every bundled sample with kind (human or model), pair, title, source, provenance or generation record, and text |
| `GET` | `/api/health` | | status, version, the character and phrase limits, and whether perplexity is available |
| `GET` | `/` | | the web page |

Only `text` is required. `extra_phrases` takes up to 200 phrases of up to 80 characters each, for that request only. Unknown fields are refused, so a typo comes back as an error rather than being ignored. Requests are capped at 50,000 characters. Errors come back as one plain sentence in `detail` and never echo the submitted text.

## Layout

```
src/prose_signals/
  text.py           sentence and word splitter with character offsets
  analyzer.py       analyze(): runs every signal
  signals/          one module per signal, cut-offs at the top of each
  samples/          9 public-domain human texts, 9 qwen3.5:9b drafts, catalog.json
  results.py        the results table
  cli.py, api.py    command line and FastAPI app
  web/index.html    the web page (vanilla JavaScript)
scripts/
  fetch_samples.py      re-download the human texts and check them
  make_model_drafts.py  regenerate the drafts from the recorded prompts
  rule_variants.py      before/after for the tuned openers rules
  make_demo.py          regenerate the GIF and screenshots
  fetch_scan_crop.py    re-download the 1900 newspaper scan crop
examples/house-phrases.txt  an example house phrase list
```

The core analyzer uses only the Python standard library. FastAPI and Uvicorn are in the `api` extra (included in the dev environment). Dependencies are pinned in `uv.lock`.
