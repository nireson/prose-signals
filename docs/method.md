# Method

The tool runs four transparent checks over a draft, plus an optional fifth, and reports each one separately with the exact passages behind it. Nothing is trained, so nothing here can be tuned to beat a particular detector.

## Why these signals

I picked patterns that meet two tests. Detectors and the editors who use them point to them, and a writer can see each one in the text and decide what to do about it.

- **Rhythm** and **predictability** are the two measures most detectors are built around ("burstiness" and perplexity).
- **Openers** and **stock phrases** are what editors notice first when a draft reads as machine-made.
- **Passive voice** is in the set because style checkers flag it and it's often named as a machine tell. It's also where human writing gets flagged most, and the results show that.

I left out things a writer can't act on, such as a trained classifier's score, and anything that needs the text sent to a third party.

## Pipeline

```mermaid
flowchart LR
    A[Draft text] --> B[Sentence splitter<br/>keeps char offsets]
    B --> C1[Rhythm]
    B --> C2[Openers]
    A --> C3[Stock phrases]
    B --> C4[Passive voice]
    B -.optional.-> C5[Perplexity]
    C1 & C2 & C3 & C4 & C5 --> D[Report<br/>level, explanation, spans]
    D --> E[CLI / API / web page]
```

The sentence splitter is regex-based and keeps character offsets, so every flag points at the exact text. Tests check `text[start:end]` for every span on all 18 bundled samples, including curly quotes, em dashes and accented letters. Thresholds are in [signals.md](signals.md).

## The samples

I wanted real human writing that was clearly human, so 8 of the 9 human texts were published, or archived, before November 2022. They span three genres: federal press releases and plain-language guides (NOAA, NASA, NPS, USDA, SBA), 1900 news and disaster journalism, and 1877 to 1887 first-person writing. All are public domain.

Each human text has a `qwen3.5:9b` draft on the same topic, generated once through a local Ollama server, from a prompt that names the genre, length and a few facts but doesn't show the model the original. The drafts aren't edited. The prompts, settings and seed are stored next to each draft. [SOURCES.md](../SOURCES.md) has the details, and [results.md](results.md) has what came out.

## Tuning, with a before and after

Two openers rules fired on human news prose, so I loosened them. [`scripts/rule_variants.py`](../scripts/rule_variants.py) puts each old rule back and re-scores the 18 shipped samples:

| Openers rule | Human elevated | Model elevated |
|---|---|---|
| Shipped | 0 of 9 | 1 of 9 |
| Old: a subject-first majority raises the level | 7 of 9 | 9 of 9 |
| Old: 3 sentences in a row on "The" or "It" raise the level | 1 of 9 | 2 of 9 |

- **Subject-first majority.** Starting a sentence with its subject is the normal shape of English. Counting it flagged 7 of 9 human texts, which made the signal noise. It's now reported but never raises the level.
- **Runs of a common word.** The 1900 Evening Star story has three sentences in a row starting "It" ("It was dated Galveston...", "It was not received here...", "It stated briefly..."). That's routine in a news report. A run like that is now highlighted, but it takes four in a row, or two separate runs, to raise the level. The Bly draft still trips it with runs of "I" and "He".

I made both changes first against Wikipedia extracts I didn't ship, then confirmed them on the shipped texts above. One more disclosure: a few stock phrases ("a unique opportunity", "pays dividends", "tirelessly", "palpable") went on the list after I saw them in earlier model drafts. That's tuning on examples, so it isn't evidence that the list works.

## What I left alone

Passive voice still fires on 5 of 9 human texts. I kept its cut-off because heavy passive is often named as a tell, and a writer is better off knowing. The explanation and the worked example in [signals-for-editors.md](signals-for-editors.md) say when to ignore it.
