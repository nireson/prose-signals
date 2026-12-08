# prose-signals

<!-- TODO(demo): record docs/demo.gif. Run `uv run prose-signals serve`, open
http://127.0.0.1:8000, click the "stock-explainer" sample, then click each signal
card on the right to filter highlights. Capture ~15 seconds at 1280x800 with a
screen recorder (e.g. Kap or LICEcap), keep it under 1 MB, save as docs/demo.gif. -->
<!-- Uncomment once docs/demo.gif exists:
![prose-signals demo: a draft with flagged passages highlighted and signal cards alongside](docs/demo.gif) -->

[![CI](https://github.com/nireson/prose-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/nireson/prose-signals/actions/workflows/ci.yml)

**prose-signals measures the stylistic signals AI-text detectors look for in a draft and highlights the passages that trip them, without rewriting a word.**

## Why I built this

I've worked as a journalist and editor for a long time, and over the last couple of years I've watched human writers get their work flagged as machine-written by editors running drafts through AI detectors. The tools sold as the fix are "humanizers" that rewrite your prose for you, which defeats the point of having written it. I wanted something that does the opposite: show the writer which measurable patterns are in the text (flat sentence rhythm, repetitive openers, stock connectors, heavy passive voice, very predictable sentences) and where they are, then get out of the way. This repo is a simplified, open version of a larger checker I built for working writers. It keeps the transparent heuristics and leaves the trained classifier out.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/) (it will fetch Python 3.12 if needed).

```bash
git clone https://github.com/nireson/prose-signals.git
cd prose-signals
uv sync --locked

# Web demo: paste text or click a sample, see highlights
uv run prose-signals serve            # http://127.0.0.1:8000

# CLI
uv run prose-signals samples
uv run prose-signals check --sample stock-explainer --highlight
uv run prose-signals check my-draft.txt --json

# Tests + lint
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Optional perplexity signal (pulls in PyTorch and downloads GPT-2, about 500 MB on first run):

```bash
uv sync --locked --extra perplexity
uv run prose-signals check --sample field-notes --perplexity
```

Without uv, install from a clone with pip (the `api` extra is needed for `serve`):

```bash
pip install '.[api]'
```

### As a library

```python
from prose_signals import analyze

report = analyze(open("draft.txt").read())
for signal in report.elevated:
    print(signal.label, signal.level, signal.explanation)
    for span in signal.spans:
        print("  ", report.text[span.start:span.end], "->", span.note)
```

Pass `scorer=` with any `Callable[[str], float]` that returns a perplexity to use a different language model.

### HTTP API

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/analyze` | `{"text": "...", "perplexity": false}` | word/sentence counts, per-signal results with character spans, and `segments` that tile the text for highlighting |
| `GET` | `/api/samples` | | bundled sample texts |
| `GET` | `/api/health` | | `{"status": "ok"}` |
| `GET` | `/` | | the static demo page |

Interactive docs are at `/docs` while the server runs. Text is analyzed in memory and never stored.

## How it works

```mermaid
flowchart LR
    A[Draft text] --> B[Sentence splitter<br/>keeps char offsets]
    B --> C1[Rhythm<br/>length variation]
    B --> C2[Openers<br/>pattern share + repeats]
    A --> C3[Stock transitions<br/>phrase list]
    B --> C4[Passive voice<br/>be + participle]
    B -.optional.-> C5[Perplexity<br/>GPT-2 per sentence]
    C1 & C2 & C3 & C4 & C5 --> D[Report<br/>level, explanation, spans]
    D --> E[Segments<br/>text tiled by which signals cover it]
    E --> F[CLI / API / web page]
```

Each signal returns a level (low / medium / high), a plain-language explanation, a short piece of revision advice, and the exact character spans that triggered it.

| Signal | What it measures | Fires when |
|---|---|---|
| **Sentence rhythm** | Coefficient of variation of sentence word counts; also scans 5-sentence windows | The whole text is metronomic (CV under 0.40), or 5 sentences in a row sit within 20% of the same length |
| **Sentence openers** | Share of sentences in each opening bucket (subject-first, prepositional, connector, adverb, participle, conjunction); runs of the same first word | One bucket dominates (subject-first gets a higher bar because it is the English default), or 3+ sentences in a row start with the same word |
| **Stock transitions** | Whole-phrase matches against a short, editable list ("furthermore", "it's important to note", "delve", "tapestry") | More than 3 per 1,000 words, or any phrase used twice |
| **Passive voice** | Regex for a "to be" form followed by a past participle, with a stoplist for false friends like "often" and "open" | More than 18% of sentences |
| **Perplexity** (optional) | GPT-2 perplexity of each sentence of 6+ words | More than 30% of sentences fall below 25 |

There is no single "AI score." The tool reports each signal separately because a single number invites people to treat it as a verdict, and none of these signals is one.

The three bundled samples show the range: `field-notes` (fictional field notes about a made-up town, written for this repo) trips nothing; `stock-explainer` (written to be formulaic) trips everything; `agency-memo` (a dry but entirely plausible human memo) trips passive voice and openers. That last one is the point: human writing can carry these signals too, and the writer gets to decide whether that's a problem.

## Stack

- Python 3.12, standard library only for the core analyzer (no NLP dependencies)
- FastAPI + Uvicorn for the HTTP API (`api` extra, included in the dev environment)
- A single static HTML page with vanilla JavaScript for the demo, served by the API
- Optional: PyTorch + Hugging Face Transformers with GPT-2 for perplexity (`perplexity` extra)
- uv for dependency management (pinned in `uv.lock`), pytest, ruff, GitHub Actions

```
src/prose_signals/
  text.py            sentence + word tokenizer with character offsets
  models.py          Span, SignalResult, Report, segment builder
  analyzer.py        analyze(): runs every signal
  signals/           one module per signal
  samples/           sample texts written for this project
  cli.py             prose-signals command
  api.py             FastAPI app
  web/index.html     demo page
tests/               pytest suite (perplexity tested with a fake scorer)
```

## Limitations

- These are heuristics. Every pattern flagged here also appears in good human writing; a flag means "reread this," not "a machine wrote this."
- The sentence splitter is regex-based. It handles common abbreviations and initials but will occasionally split or merge oddly on unusual punctuation.
- The passive-voice check is a pattern match, not a parse. It misses some passives and counts some adjectives ("was tired") as passive.
- The openers check buckets sentences by their first word. Any capitalized first word that is not a known connector, adverb or preposition counts as subject-first, so openers like "No contaminants were found" or "Questions about..." land in that bucket too.
- Thresholds are general rules of thumb for English editorial prose, not tuned against a detector. Fiction, poetry, legal text and technical docs have different norms.
- GPT-2 is old. Text from current models is often only moderately predictable to it, so the perplexity signal is weak on its own: on the bundled `stock-explainer` sample only a quarter of sentences fall below the cut-off.
- English only.
- It does not include a trained classifier, so it cannot tell you what any particular commercial detector will say.

## License

MIT, copyright 2026 Nelson Ireson. See [LICENSE](LICENSE).
