# prose-signals

[![CI](https://github.com/nireson/prose-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/nireson/prose-signals/actions/workflows/ci.yml)

**prose-signals measures the stylistic signals AI-text detectors look for in a draft and highlights the passages that trip them, without rewriting a word.**

![The web demo with the formulaic-explainer sample loaded: stock phrases tinted orange, flat-rhythm stretches tinted blue, repeated "The" openers in purple, passive sentences underlined in green, and a card for each signal on the right](docs/demo.gif)

## Why I built this

I've worked as a journalist and editor for a long time. Over the last couple of years I've watched human writers get their work flagged as machine-written by editors running drafts through AI detectors.

The tools sold as the fix are "humanizers" that rewrite your prose for you, which defeats the point of having written it. I wanted the opposite: show the writer which measurable patterns are in the text (flat sentence rhythm, repetitive openers, stock connectors, heavy passive voice, very predictable sentences) and where they are, then get out of the way. This repo is a simplified, open version of a larger checker I built for working writers. It keeps the transparent heuristics and leaves the trained classifier out.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/) (it will fetch Python 3.12 if needed).

```bash
git clone https://github.com/nireson/prose-signals.git
cd prose-signals
uv sync --locked

# Web demo: paste text or open a sample, see highlights
uv run prose-signals serve            # http://127.0.0.1:8000
# (busy port? uv run prose-signals serve --port 8001)

# CLI
uv run prose-signals samples
uv run prose-signals check --sample stock-explainer --highlight
uv run prose-signals check my-draft.txt --json
uv run prose-signals check my-draft.txt --phrases house-list.txt   # add your own phrases

# Tests + lint
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Optional perplexity signal (pulls in PyTorch and downloads GPT-2, about 500 MB on first run):

```bash
uv sync --locked --extra perplexity
uv run prose-signals check --sample field-notes --perplexity
```

Or point it at a local model server instead of loading GPT-2 in-process. The server has to return log-probabilities for the prompt's own tokens through `/v1/completions` with `echo=true` (vLLM does):

```bash
PROSE_SIGNALS_PPL_URL=http://localhost:8001/v1 PROSE_SIGNALS_PPL_MODEL=your-model \
  uv run prose-signals check my-draft.txt --perplexity
```

Ollama can't be used for this. I checked against Ollama 0.40 here: its APIs only return log-probabilities for tokens the model generates, not for text you send it, so there's no way to score an existing sentence. The scorer says so plainly if you point it at a server like that. I use Ollama for the generation check under [What it catches on model output](#what-it-catches-on-model-output) instead.

To regenerate the demo GIF and screenshot (needs ffmpeg; uses only the bundled samples):

```bash
uv run --with playwright==1.58.0 python scripts/make_demo.py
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

Pass `scorer=` with any `Callable[[str], float]` that returns a perplexity to use a different language model (`perplexity.OpenAICompatScorer` covers OpenAI-style servers), and `extra_phrases=[...]` to add your own stock phrases.

### HTTP API

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/analyze` | `{"text": "...", "perplexity": false}` | word/sentence counts, per-signal results with character spans, and `segments` that tile the text for highlighting |
| `GET` | `/api/samples` | | bundled sample texts with titles and descriptions |
| `GET` | `/api/health` | | status, version, the character limit, and whether perplexity is available |
| `GET` | `/` | | the static demo page |

Interactive docs are at `/docs` while the server runs. Text is analyzed in memory and never stored. Requests are capped at 50,000 characters (`PROSE_SIGNALS_MAX_CHARS`); errors come back as one plain sentence in `detail` and never echo the submitted text.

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

Each signal returns a level (low / medium / high), a plain-language explanation, a short piece of revision advice, and the exact character spans that triggered it. When a text is too short for a signal to mean anything, the signal is marked as not measured and the page says "not enough text" instead of showing a reassuring "low."

| Signal | What it measures | Fires when |
|---|---|---|
| **Sentence rhythm** | Coefficient of variation of sentence word counts; also scans 5-sentence windows | The whole text is metronomic (CV under 0.40), or 5 sentences in a row sit within 20% of the same length |
| **Sentence openers** | Share of sentences in each opening bucket (subject-first, prepositional, connector, adverb, participle, conjunction, fronted phrase such as "Inside," or "Now"); runs of the same first word | In texts of 10+ sentences, one bucket dominates (subject-first needs over 80% and on its own never goes above medium, because it is the English default); or 3+ sentences in a row start with the same word. Only the opening words are highlighted |
| **Stock transitions** | Whole-phrase matches against a short, editable list ("furthermore", "it's important to note", "delve", "paving the way") plus any phrases you add | More than 3 per 1,000 words, or any phrase used twice |
| **Passive voice** | Regex for a "to be" form followed by a past participle, with a stoplist for false friends like "often" and "open" and for state-of-being words like "tired", "closed" and "excited" | More than 18% of sentences |
| **Perplexity** (optional) | GPT-2 (or server-scored) perplexity of each sentence of 6+ words | More than 30% of sentences fall below 25 |

There is no single "AI score." The tool reports each signal separately because a single number invites people to treat it as a verdict, and none of these signals is one.

The three bundled samples show the range. All three were written for this repo.

| Sample | What it is | What fires |
|---|---|---|
| Human field notes (`field-notes`) | Fictional notes from a flooded town, uneven and specific | Nothing |
| Formulaic explainer (`stock-explainer`) | Written to be formulaic | All four: rhythm and stock phrases high, openers and passive medium |
| Dry agency memo (`agency-memo`) | A dull but entirely plausible human memo | Passive voice high, openers medium |

That last row is the point: human writing can carry these signals too, and the writer gets to decide whether that's a problem.

## What it catches on model output

The bundled samples were written by hand, so they only show the tool behaves as designed. To see what it does with real model output, `scripts/local_model_check.py` asks a local model (through Ollama) for short news and feature drafts on made-up topics, runs every signal over each one, and tallies the results. It doesn't save the drafts unless you ask it to.

One run in December 2026, with `qwen3.5:9b`, 8 drafts of 330 to 375 words each:

| Signal | Elevated (medium or high) |
|---|---|
| Sentence rhythm | 7 of 8 |
| Passive voice | 3 of 8 |
| Sentence openers | 2 of 8 |
| Stock transitions | 1 of 8 |

What I take from that: flat rhythm is the most reliable of these signals on this model's output, which matches what editors notice by ear. The stock-phrase list is the weakest. It found only 9 phrases across all eight drafts ("in an era of", "furthermore", "paramount", "a testament to" and a few others) and missed plenty of model-typical phrasing, such as "represents a fundamental shift". One draft out of eight tripped nothing at all. That's the honest picture: these signals point at passages worth rereading. They aren't a reliable way to tell who wrote something, and the field-notes and agency-memo samples show human writing landing on both sides.

Reproduce it (numbers will vary between runs and models):

```bash
uv run python scripts/local_model_check.py --model qwen3.5:9b -n 8
```

## Using this in a newsroom or team

The engine is small on purpose, so it's easy to bend to a particular desk:

- **A house phrase list.** Every publication has its own tired phrases. Put them in a text file, one per line, and pass `--phrases house-list.txt` (or `extra_phrases=` from Python). They get flagged and counted alongside the built-in list.
- **A pre-submission check.** Run `prose-signals check draft.txt --json` in a script over a folder of drafts, or call `POST /api/analyze` from a CMS plugin, so writers see the flags before an editor runs a detector on their copy.
- **Thresholds per genre.** Each signal's cut-offs are constants at the top of its module (`signals/burstiness.py`, `signals/passive.py` and so on). A wire desk and a features desk want different numbers, and a fork for either is a few lines.
- **Your own model for perplexity.** Swap GPT-2 for a model you already run, through `scorer=` or an OpenAI-compatible server.

It stays a set of transparent heuristics. Nothing here is trained, so nothing here can be "tuned to beat" a particular detector, and I think that's the right line for a tool writers use on their own work.

## Stack

- Python 3.12, standard library only for the core analyzer (no NLP dependencies; the server-based perplexity scorer uses `urllib`)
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
scripts/
  make_demo.py       regenerates docs/demo.gif and docs/screenshot.png
  local_model_check.py  generates drafts with Ollama and tallies which signals fire
tests/               pytest suite (perplexity tested with a fake scorer and a mocked server)
```

## Limitations

- These are heuristics. Every pattern flagged here also appears in good human writing; a flag means "reread this," not "a machine wrote this."
- The sentence splitter is regex-based. It handles common abbreviations and initials ("J.P. Morgan") but will occasionally split or merge oddly on unusual punctuation.
- The passive-voice check is a pattern match, not a parse. It misses some passives, and although common state words ("was tired", "is closed") are skipped, other adjectives that look like participles still count.
- The openers check buckets sentences by their first word, plus whether a comma follows it. A capitalized first word that isn't on one of its short lists counts as subject-first, which is usually right ("Analysts said...") but not always.
- Thresholds are general rules of thumb for English editorial prose, not tuned against a detector. Fiction, poetry, legal text and technical docs have different norms.
- GPT-2 is old. Text from current models is often only moderately predictable to it, so treat the perplexity signal as weak on its own; the 25 cut-off is a rough rule of thumb for GPT-2, not a calibrated threshold, and a different scoring model needs a different cut-off.
- English only.
- It does not include a trained classifier, so it cannot tell you what any particular commercial detector will say.

## License

MIT, copyright 2026 Nelson Ireson. See [LICENSE](LICENSE).
