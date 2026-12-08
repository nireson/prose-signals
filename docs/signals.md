# Signal reference

Each signal returns a level (low, medium or high), a plain explanation, a line of revision advice and the exact character spans behind it. The cut-offs below are constants at the top of each module in `src/prose_signals/signals/`. For a plain-language version with real example sentences, see [signals-for-editors.md](signals-for-editors.md).

| Signal | Module | What it measures | Medium / high when |
|---|---|---|---|
| **Sentence rhythm** | `burstiness.py` | Coefficient of variation of sentence word counts (the "variation score"), plus 5-sentence windows | Score under 0.40 / under 0.25. Two or more flat 5-sentence windows (every sentence within 20% of the window mean) raise it a step: to medium, or to high when the score is already under 0.40. A single flat window is highlighted only |
| **Sentence openers** | `openers.py` | Share of sentences in each opening bucket (subject-first, prepositional, connector, adverb, participle, conjunction, fronted phrase, quotation, number) and runs of the same first word | One bucket other than subject-first covers over 50% / 65% of a text with 10+ sentences, or 3+ sentences in a row open with the same word. For common words ("The", "It", "I", "He") a run of three is highlighted but it takes four in a row, or two runs, to raise the level. A subject-first majority is reported but never raises it |
| **Stock phrases** | `transitions.py` | Whole-phrase matches against a short list ("furthermore", "a testament to", "serves as a reminder"), four pattern rules ("not just X, but Y", "simple yet profound", a tacked-on ", ensuring that..." clause, "reminds us that") and any phrases you add | At least two hits and more than 3 / 6 per 1,000 words, or any phrase used twice. Plain scene words ("landscape", "vibrant", "bustling") are highlighted but count only alongside a stronger phrase |
| **Passive voice** | `passive.py` | A "to be" form followed by a past participle, with a stoplist for look-alikes ("often", "open") and state words ("tired", "closed") | Over 18% / 30% of sentences |
| **Predictability** (optional) | `perplexity.py` | GPT-2 (or server-scored) perplexity of each sentence of 6+ words | Over 30% / 50% of sentences score below 25 |

## Rules that apply to all of them

- **Too short.** Below 5 sentences or 80 words the report is marked too short. Anything that fired is shown as an early read, and a signal that found nothing shows "n/a" rather than "low".
- **No sentence breaks.** If a long text comes back as a few huge sentences (a pasted table, text in lowercase), the report says so rather than scoring it.
- **Headings and list items** are left out of rhythm and openers, since a "## Pricing" line is a title, not a two-word sentence. Passive voice still checks list items.
- **No total.** There is no combined "AI score". Each signal is reported on its own, because a single number reads as a verdict and none of these is one.

## Perplexity setup

It pulls in PyTorch and downloads GPT-2 (about 500 MB on first run):

```bash
uv sync --locked --extra perplexity
uv run prose-signals check --sample nasa-2021-osiris-rex --perplexity
```

Or point it at a server that returns log-probabilities for the prompt's own tokens through `/v1/completions` with `echo=true` (vLLM does):

```bash
PROSE_SIGNALS_PPL_URL=http://localhost:8001/v1 PROSE_SIGNALS_PPL_MODEL=your-model \
  uv run prose-signals check my-draft.txt --perplexity
```

Ollama can't be used for this: it only returns log-probabilities for tokens it generates, not for text you send it. Pointed at Ollama, the scorer recognizes the server and stops before sending any text. GPT-2 is old, and the 25 cut-off is a rough rule of thumb for it, not a calibrated threshold. If perplexity can't run, the other four signals are still reported and the exit status is 1.
