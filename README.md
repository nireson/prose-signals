# prose-signals

[![CI](https://github.com/nireson/prose-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/nireson/prose-signals/actions/workflows/ci.yml)

**prose-signals measures the stylistic signals AI-text detectors look for in a draft and highlights the passages that trip them, without rewriting a word.**

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshot.png">
  <img src="docs/demo.gif" alt="The web demo: a formulaic draft with stock phrases and openers highlighted in place, flat-rhythm stretches marked with a bar in the margin, and a card per signal explaining each one. The draft is then typed in and checked, a highlight is clicked, and a shop newsletter is checked with and without a brand-voice phrase list.">
</picture>

<sub>GIF not playing? [Still screenshot](docs/screenshot.png).</sub>

## Why I built this

I've worked as a journalist and editor for a long time. Over the last couple of years I've watched human writers get their work flagged as machine-written by editors running drafts through AI detectors.

The tools sold as the fix are "humanizers" that rewrite your prose for you, which defeats the point of having written it. I wanted the opposite: show the writer which measurable patterns are in the text (flat sentence rhythm, repetitive openers, stock connectors, heavy passive voice, very predictable sentences) and where they are, then get out of the way. This repo is a simplified, open version of a larger checker I built for working writers. It keeps the transparent heuristics and leaves the trained classifier out.

## What I found

I ran the signals over 8 drafts from a local model (`qwen3.5:9b`) and 10 human-written encyclopedia extracts on the same subjects:

- **Sentence rhythm is the signal that tells them apart.** It fired on 8 of 8 model drafts and 4 of 10 human texts (median variation score 0.31 against 0.45).
- **Passive voice and subject-first openers track register, not authorship.** Passive fired on 9 of the 10 human texts, and subject-first openers were more common in the human text than in the drafts (a median of 75% of sentences against 47%). So a subject-first majority is now reported but never raises the level on its own.
- **The stock-phrase list catches the obvious tells and misses plenty.** It's short on purpose, and you can add your own. A list of your own does most of the work on business copy (see [the shop newsletter below](#for-a-small-business-or-content-team)).

The full table, caveats and the command to reproduce it are under [Method](#method-what-it-catches-on-model-output-and-on-human-text).

### One real draft

I asked `qwen3.5:9b` for a 350-word blog post for a made-up family landscaping company. This is how it opens:

> There is a specific kind of magic in the air when the last frost finally gives way to the first true warmth of spring. For many homeowners, this transition from gray slumber to vibrant life feels like a fresh start. [...] At GreenLeaf Family Landscaping, we believe that spring is not just the time to plant; it is the ideal moment to design and build something truly unique for your property.

What the checker said about the full 483 words:

- **Rhythm: medium** (variation score 0.34). Most sentences run 16 to 26 words.
- **Stock phrases: high**, on "not just the time to plant; it is", "vibrant" and "landscape". The last one is a miss in the other direction: a landscaping company writing "keep your landscape healthy" means it literally.
- **Openers and passive: low.**
- **What it missed:** the scene-setting first sentence; tacked-on clauses such as ", making root penetration difficult", ", ensuring a cohesive look" and ", creating a living canvas"; and "We don't just dig a hole and drop in a plant; we consult...", a "not just" sentence that restarts with a plain verb the rule doesn't look for.

That's a fair picture of the tool: rhythm and the obvious tells land, and a careful reader still catches more. An earlier draft from the same model (a plumbing company's blog post) is where ", ensuring that", "a unique opportunity", "pays dividends" and "tirelessly" came from; I added those to the list after seeing it, which is why I generated a new draft for this example instead of showing that one.

Personal essays are the weakest genre. A 380-word reflective essay from the same model first came back with only rhythm (medium). It missed "palpable", "In a world that prizes speed", "the profound value of" and "it teaches resilience". I added "palpable" and "in a world that/where" afterwards, so that essay now also gets stock phrases at medium, but that's tuning on the example, not evidence. The other two phrases are ordinary enough that I left them out.

## Using this in a newsroom or team

The engine is small on purpose, so it's easy to bend to a particular desk:

- **A house phrase list.** Every publication has its own tired phrases. Paste them into "Add your own phrases" on the web page, put them in a text file for `--phrases house-list.txt`, or send them as `extra_phrases` to the HTTP API (or from Python). They get flagged and counted alongside the built-in list.
- **A pre-submission check.** Run `prose-signals check draft.txt --fail-on high` over a folder of drafts in a script (it exits with status 3 on a flagged draft), or call `POST /api/analyze` from a CMS plugin, so writers see the flags before an editor runs a detector on their copy.
- **Thresholds per genre.** Each signal's cut-offs are constants at the top of its module (`signals/burstiness.py`, `signals/passive.py` and so on). They aren't settable per request; a wire desk and a features desk want different numbers, and a fork for either is a few lines.
- **Your own model for perplexity.** Swap GPT-2 for a model you already run, through `scorer=` or an OpenAI-compatible server.

### For a small business or content team

The same pieces fit a business that publishes AI-assisted blog posts, product pages, newsletters or client emails and wants them to sound like the business rather than a template:

- **A brand-voice list.** The phrase file doubles as a banned-words list: the phrases your brand never uses, the competitor slogans you don't want to echo, the filler your team keeps reaching for. The built-in list is generic and misses most shop copy, so this is where the value is. The bundled `bakery-newsletter` sample (written by hand to sound like a template) shows the difference:

  ```bash
  uv run prose-signals check --sample bakery-newsletter
  #   Stock phrases: low. No stock phrases found.
  uv run prose-signals check --sample bakery-newsletter --phrases examples/brand-voice-phrases.txt
  #   Stock phrases: high. 9 stock phrases in 191 words, including "thrilled to share",
  #   "proud to unveil", "crafted with love", "means the world" and "our journey".
  ```

  [`examples/brand-voice-phrases.txt`](examples/brand-voice-phrases.txt) is a 10-line starting point. On the web page, open the "Shop newsletter" sample and click "Check again with a brand-voice list".
- **A check before anything goes out.** `POST /api/analyze` is one HTTP call that takes the draft and your phrase list together (`{"text": ..., "extra_phrases": [...]}`), so it can sit behind a WordPress pre-publish hook, a Google Docs add-on built with Apps Script, or a Zapier or Make step that checks drafts as they land in a folder.
- **Cut-offs per content type.** A product page and a founder's letter shouldn't be held to the same rhythm or passive-voice numbers. Each cut-off is a single constant, so separate settings per content type are a small change in a fork rather than an option today.

### Working with me on it

If you'd like a version of this adapted to your desk or your business, you can reach me through my [GitHub profile](https://github.com/nireson). From you I'd need your style guide, if you have one, and 10 to 20 pieces you've published or edited, ideally with a few before-and-after edits. From that I build a house phrase list, set the cut-offs for the kinds of copy you publish, and wire the check into the CMS, Google Docs or shared folder your team already uses, so it runs before anything goes out. I'll tell you plainly what it will and won't catch on your copy before you rely on it.

It stays a set of transparent heuristics. Nothing here is trained, so nothing here can be "tuned to beat" a particular detector, and I think that's the right line for a tool writers use on their own work.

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
uv run prose-signals check my-draft.txt --fail-on high   # exit status 3 if any signal is high
# --no-color (or NO_COLOR=1) marks phrases as [[ ]] and longer passages as << >>

# Tests + lint
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

Without uv, `pip install '.[api]'` from a clone works too (the `api` extra is needed for `serve`).

### On the command line

The CLI prints the same report: a level and a plain explanation per signal, the passages behind it, and (with `--highlight`) the text with each signal in its own color. With `--no-color` or `NO_COLOR=1`, phrases are marked `[[ ]]` and longer passages `<< >>`, each followed by its signal letters.

`--fail-on medium` or `--fail-on high` makes `check` exit with status 3 when any signal reaches that level, so a shell script or CI step can stop on a flagged draft without parsing JSON. A text too short for a fair read never trips it. If `--perplexity` can't run (the extra isn't installed, or the server can't score text), the other four signals are still reported, a one-line note on why goes to stderr, and the exit status is 1. When both apply, `--fail-on`'s 3 wins, so check stderr if you need to know perplexity was skipped. Signals are listed by level, highest first, and the verdict line names the ones that stand out.

<details>
<summary>Terminal output for the formulaic sample</summary>

![prose-signals check --sample stock-explainer --highlight, in a dark terminal: one block per signal with its level, explanation, advice and flagged passages, then the sample text with each signal colored.](docs/cli.png)

</details>

## How it works

```mermaid
flowchart LR
    A[Draft text] --> B[Sentence splitter<br/>keeps char offsets]
    B --> C1[Rhythm<br/>length variation]
    B --> C2[Openers<br/>pattern share + repeats]
    A --> C3[Stock phrases<br/>phrase list + pattern rules]
    B --> C4[Passive voice<br/>be + participle]
    B -.optional.-> C5[Perplexity<br/>GPT-2 per sentence]
    C1 & C2 & C3 & C4 & C5 --> D[Report<br/>level, explanation, spans]
    D --> E[Segments<br/>text tiled by which signals cover it]
    E --> F[CLI / API / web page]
```

Each signal returns a level (low / medium / high), a plain-language explanation, a short piece of revision advice, and the exact character spans that triggered it. Below 5 sentences or 80 words the whole report is marked too short: anything that did fire is shown as an "early read" rather than a red "high", and every signal that found nothing shows "n/a" instead of a reassuring "low." When a long text comes back as only a few huge sentences (a pasted table, text with no full stops, or sentences that start in lowercase), the report says it couldn't find sentence breaks, and why, rather than calling it short.

On the web page (light or dark, following your system setting), stock phrases and opener words get a tinted fill, passive and perplexity get underlines, and flat-rhythm stretches get a bar in the left margin so they don't bury the word-level marks. Clicking a highlight or a bar shades the whole passage the note describes.

Headings and list items are kept out of the rhythm and opener statistics. A pasted "## Pricing" or a bare "Access anywhere" line between paragraphs is a title, not a two-word sentence, and counting it as one would make a flat draft look varied. Passive voice still checks list items.

| Signal | What it measures | Fires when |
|---|---|---|
| **Sentence rhythm** | Coefficient of variation of sentence word counts (the "variation score"); also scans 5-sentence windows | The variation score is under 0.40, or two or more stretches of 5 sentences each sit within 20% of the same length. A single flat stretch in otherwise varied prose is highlighted but doesn't raise the level. When the score alone sets the level, the longest run of sentences in the typical length range is highlighted (three or more if there is one, otherwise two), so an elevated rhythm always has something to click |
| **Sentence openers** | Share of sentences in each opening bucket (subject-first, prepositional, connector, adverb, participle, conjunction, fronted phrase such as "Inside," or "Now", quotation, number); runs of the same first word | 3+ sentences in a row start with the same word (for common words such as "The", "It" or "She", one run of three is highlighted but it takes four in a row, or two separate runs, to raise the level), or, in texts of 10+ sentences, one bucket other than subject-first covers more than half. A subject-first majority is reported but never raises the level: it is the normal shape of English, and in testing it fired on human news and encyclopedia prose more often than on model drafts. Only the opening words are highlighted |
| **Stock phrases** | Whole-phrase matches against a short, editable list ("furthermore", "it's important to note", "delve", "peace of mind"), straight or curly apostrophes alike, plus four pattern rules for constructions ("not just X, but Y", "simple yet profound", a tacked-on ", proving that..." or ", ensuring that..." clause, "reminds us that") and any phrases you add | At least two hits, and more than one every 333 words (3 per 1,000) or any phrase used twice. Plain descriptive words ("vibrant", "bustling", "landscape") are highlighted but only counted when a stronger stock phrase is also there, so a travel writer using them literally isn't flagged |
| **Passive voice** | Regex for a "to be" form followed by a past participle, with a stoplist for false friends like "often" and "open" and for state-of-being words like "tired", "closed" and "excited" | More than 18% of sentences |
| **Perplexity** (optional) | GPT-2 (or server-scored) perplexity of each sentence of 6+ words | More than 30% of sentences fall below 25 |

<details>
<summary><strong>Optional: the perplexity signal</strong></summary>

It pulls in PyTorch and downloads GPT-2, about 500 MB on first run:

```bash
uv sync --locked --extra perplexity
uv run prose-signals check --sample field-notes --perplexity
```

Or point it at a local model server instead of loading GPT-2 in-process. The server has to return log-probabilities for the prompt's own tokens through `/v1/completions` with `echo=true` (vLLM does):

```bash
PROSE_SIGNALS_PPL_URL=http://localhost:8001/v1 PROSE_SIGNALS_PPL_MODEL=your-model \
  uv run prose-signals check my-draft.txt --perplexity
```

Ollama can't be used for this. I checked against Ollama 0.40 here: its APIs only return log-probabilities for tokens the model generates, not for text you send it, so there's no way to score an existing sentence. Point the scorer at Ollama and it recognizes the server and stops before sending any text, with a one-line explanation (I ran this; it takes well under a second). Any other server gets one short probe first, so one that can't echo log-probabilities fails in seconds rather than after a full run. I use Ollama for the generation check under [Method](#method-what-it-catches-on-model-output-and-on-human-text) instead.

</details>

There is no single "AI score." The tool reports each signal separately because a single number invites people to treat it as a verdict, and none of these signals is one.

The four bundled samples show the range. All four were written by hand for this repo.

| Sample | What it is | What fires |
|---|---|---|
| Human field notes (`field-notes`) | Fictional notes from a flooded town, uneven and specific | Nothing |
| Formulaic explainer (`stock-explainer`) | Written to be formulaic | All four: rhythm and stock phrases high, openers and passive medium |
| Dry agency memo (`agency-memo`) | A dull but entirely plausible human memo | Passive voice high. 91% of its sentences open with the subject, which the openers card reports without raising the level |
| Shop newsletter (`bakery-newsletter`) | Template-style small-business copy | Rhythm and passive medium; stock phrases low until the brand-voice list is added, then high |

The memo row is the point: human writing can carry these signals too, and the writer gets to decide whether that's a problem.

## Method: what it catches on model output, and on human text

The bundled samples were written by hand, so they only show the tool behaves as designed. To see what it does with real model output, `scripts/local_model_check.py` asks a local model (through Ollama) for short news and feature drafts on made-up topics, runs every signal over each one, and tallies the results. With `--human-dir` it runs the same signals over a folder of human-written text so the two can be compared. It doesn't save anything unless you ask it to.

One run in December 2026 (re-scored with the current rules): 8 drafts from `qwen3.5:9b` (321 to 394 words each) against 10 human-written Wikipedia article extracts of about 360 to 480 words on matching subjects (journalism, newspapers, bakeries, bridges, floods, public libraries, rail, minor-league baseball, robotics competitions, water purification). The Wikipedia text was fetched through the public MediaWiki API for this comparison only and isn't in the repo.

| Signal | Model drafts elevated | Human texts elevated |
|---|---|---|
| Sentence rhythm | 8 of 8 | 4 of 10 |
| Sentence openers | 0 of 8 | 2 of 10 |
| Stock phrases | 4 of 8 | 1 of 10 |
| Passive voice | 3 of 8 | 9 of 10 |
| Median variation score (rhythm) | 0.31 | 0.45 |

<details>
<summary>What I take from that, and how to reproduce it</summary>


- **Rhythm separates the two groups best.** Every model draft scored under 0.40, and the medians are well apart. It still fired on 4 of the 10 human texts, so a flag here is a reason to read the passage aloud, not a verdict. Under the earlier rule, where one flat 5-sentence stretch was enough to raise the level, rhythm fired on 5 of these 10 human texts. The level now follows the whole-text score, which is what the numbers support.
- **Passive voice and openers say more about register than authorship.** Encyclopedia prose is passive-heavy and subject-first by convention, so both fired more often on the Wikipedia text than on the model drafts. That's the agency-memo sample's lesson again, on real text. Under the first openers rule, where a subject-first majority could raise the level, openers fired on 5 of these 10 human texts. Then a single run of three "The" openers was enough, which also raised a 55-sentence public NASA news release to medium; with that run now highlighted but not counted, it's 2 of 10. I re-scored the same saved drafts and extracts for that comparison; no new text was generated.
- **The stock-phrase list is still the weakest signal.** It caught something in half the drafts, mostly through the "not just X, but Y" rule, and still misses a lot of model phrasing ("represents a fundamental shift", "groundbreaking"). It fired once on the human text, on a "not only... but" sentence and an "additionally".
- Wikipedia isn't news copy, and 18 texts is a small sample. Treat this as a sanity check that the signals behave the way the docs say, not as an accuracy figure.

Reproduce it (numbers will vary between runs and models; bring your own human text, kept outside the repo):

```bash
uv run python scripts/local_model_check.py --model qwen3.5:9b -n 8 --save-dir /tmp/drafts --human-dir /path/to/human-txt
# re-score saved drafts without generating new ones
uv run python scripts/local_model_check.py --drafts-dir /tmp/drafts --human-dir /path/to/human-txt
```

</details>

## Using it from code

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

<details>
<summary><strong>HTTP API</strong></summary>

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/analyze` | `{"text": "...", "perplexity": false, "extra_phrases": ["cash flow"]}` | word/sentence counts, per-signal results with character spans, and `segments` that tile the text for highlighting |
| `GET` | `/api/samples` | | bundled sample texts with titles and descriptions |
| `GET` | `/api/health` | | status, version, the character and phrase limits, and whether perplexity is available |
| `GET` | `/` | | the static demo page |

Only `text` is required. `extra_phrases` takes up to 200 phrases of up to 80 characters each, for that request only. Unknown fields are refused rather than ignored, so a typo comes back as an error. The report also carries `prose_sentence_count` (sentences outside headings and lists, which is what rhythm and openers measure), `too_short`, `no_sentence_breaks` and a plain `short_reason`.

Interactive docs are at `/docs` while the server runs. Text is analyzed in memory and never stored. Requests are capped at 50,000 characters (`PROSE_SIGNALS_MAX_CHARS`); errors come back as one plain sentence in `detail` and never echo the submitted text.

</details>

## Stack

<details>
<summary>Dependencies and layout</summary>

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
  make_demo.py       regenerates docs/demo.gif, docs/screenshot.png and docs/cli.png
  local_model_check.py  generates drafts with Ollama and tallies which signals fire
tests/               pytest suite (perplexity tested with a fake scorer and a mocked server)
examples/            brand-voice-phrases.txt, a starting phrase list for shop copy
```

To regenerate the demo GIF, the screenshot and the terminal image (needs ffmpeg; uses only the bundled samples):

```bash
uv run --with playwright==1.58.0 python scripts/make_demo.py
```

</details>

## Limitations

- These are heuristics. Every pattern flagged here also appears in good human writing; a flag means "reread this," not "a machine wrote this."
- The stock-phrase list is short on purpose and misses plenty of model phrasing ("represents a fundamental shift", "goes far beyond", "the profound value of", marketing filler such as "thrilled to share" unless you add it, scene-setting openers like "As the crisp air of autumn settles in", most tacked-on ", ...ing" clauses). The pattern rules catch some constructions, and they fire on human writing too ("not only... but" is ordinary English). The tacked-on clause rule only takes ", ensuring that/you/your..." and ", making it easier/harder/possible...", because ", ensuring the bill passes" is ordinary news syntax.
- Heading detection is a rule of thumb: markdown headings, list markers, and short lines with no closing punctuation that stand alone in their paragraph. A one-line paragraph without a full stop is treated as a title.
- The sentence splitter is regex-based. It handles common abbreviations and initials ("J.P. Morgan"), accented capitals ("Ángela", "Øresund"), "¿" and "¡", currency signs and brand names like "iPhone", but a sentence that starts with an ordinary lowercase word is merged into the one before it, and it will occasionally split or merge oddly on unusual punctuation.
- The passive-voice check is a pattern match, not a parse. It misses some passives, and although common state words ("was tired", "is closed") are skipped, other adjectives that look like participles still count.
- The openers check buckets sentences by their first word, plus whether a comma follows it. A capitalized first word that isn't on one of its short lists counts as subject-first, which is usually right ("Analysts said...") but not always.
- Thresholds are general rules of thumb for English editorial prose, not tuned against a detector. Fiction, poetry, legal text and technical docs have different norms.
- GPT-2 is old. Text from current models is often only moderately predictable to it, so treat the perplexity signal as weak on its own; the 25 cut-off is a rough rule of thumb for GPT-2, not a calibrated threshold, and a different scoring model needs a different cut-off.
- English only.
- It does not include a trained classifier, so it cannot tell you what any particular commercial detector will say.

## License

MIT, copyright 2026 Nelson Ireson. See [LICENSE](LICENSE).
