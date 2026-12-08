# prose-signals

[![CI](https://github.com/nireson/prose-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/nireson/prose-signals/actions/workflows/ci.yml)

**prose-signals shows writers and editors which passages in a draft trip the patterns AI-text detectors look for, and why, without rewriting a word.**

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshot.png">
  <img src="docs/demo.gif" alt="The prose-signals web page on a 1900 Evening Star news story (public domain, Library of Congress): passive voice flags high, a false positive. Then the qwen3.5:9b draft on the same topic, the SBA business-plan guide with a house phrase list, and a model draft nothing flags.">
</picture>

<sub>A real 1900 news story from the Evening Star (Library of Congress, Chronicling America), then an unedited `qwen3.5:9b` draft on the same topic. Captions are added by [`scripts/make_demo.py`](scripts/make_demo.py). [Still screenshot](docs/screenshot.png) · [390px view](docs/mobile.png).</sub>

```bash
git clone https://github.com/nireson/prose-signals.git && cd prose-signals
uv sync --locked
uv run prose-signals serve    # http://127.0.0.1:8000, opens on a real sample
```

**Results on 9 public-domain texts and 9 model drafts: [docs/results.md](docs/results.md).**

## Why I built this

Human writers are getting their work flagged as machine-made by editors who run drafts through AI detectors. I've worked as a journalist and editor for a long time, and I've watched it happen.

The tools sold as the fix are "humanizers" that rewrite your prose, which defeats the point of having written it. I wanted the opposite: show the writer which measurable patterns are in the text and where, then get out of the way. This is a simplified, open version of a larger checker I built for working writers. It keeps the transparent heuristics and leaves out the trained classifier.

## Results on real texts

On real texts, the signals lean toward model drafts but fire on human writing too. I ran them over 9 public-domain human texts (NOAA, NASA, NPS, USDA and SBA pages, a 1900 newspaper story, and Coulter, Bly and Stevenson) and 9 `qwen3.5:9b` drafts on the same topics.

| Signal | Human elevated | Model elevated |
|---|---|---|
| Rhythm | 5 of 9 | 8 of 9 |
| Stock phrases | 1 of 9 | 5 of 9 |
| Passive voice | 5 of 9 | 4 of 9 |
| Openers | 0 of 9 | 1 of 9 |
| Any signal | 7 of 9 | 8 of 9 |

Nine pairs is too small for an accuracy figure, and this isn't one. The clearest miss is a pastiche of Coulter's 1900 disaster book: the draft trips nothing. `uv run prose-signals results` reproduces every number. See the [write-up](docs/results.md), the [per-text table](docs/results-table.md) and [where each text came from](SOURCES.md).

Want this for your team? [Tidemill](https://tidemillworks.com), my practice, does AI and automation for small teams. That can mean a house phrase list, a pre-publish check in your CMS or Google Docs, or cut-offs tuned on your own past copy.

## How an editor would use it

Run it on a draft before filing, or on a flagged piece before taking it back to the writer, and read what it highlights.

The web page opens on the 1900 Evening Star story. Passive voice is high: 9 of 26 sentences, such as "A conference of the officials was held with the result that orders were dispatched..." Read them and the actor is either unknown or beside the point, which is ordinary news style. Rhythm is varied and there's one stock phrase. I'd dismiss the flag. The model draft on the same story is also passive-heavy, but rhythm and three stock phrases line up with it. That's worth a closer look.

There's no single "AI score." A number reads as a verdict, and none of these signals is one. [The signals in plain language](docs/signals-for-editors.md) has a real example sentence for each.

## For small teams

A team's own phrase list does most of the work on business copy.

```bash
uv run prose-signals check --sample sba-business-plan --phrases examples/house-phrases.txt
uv run prose-signals check post.txt --fail-on high    # exit status 3 if any signal is high
```

On the real SBA business-plan guide, the example list in [`examples/house-phrases.txt`](examples/house-phrases.txt) moves stock phrases from low to medium ("comprehensive" twice, "roadmap"). On the model draft it goes from medium to high, with 12 hits. [Adapting it](docs/adapting.md) covers the phrase list, the cut-offs and a CI check.

## How it works

Four checks run on every draft, and each reports a level, a plain explanation and the exact passages:

- **Rhythm:** how much sentence lengths vary.
- **Openers:** the same first word, or one kind of opening, repeated.
- **Stock phrases:** a short editable list plus a few pattern rules ("not just X, but Y").
- **Passive voice:** the share of passive sentences.

An optional fifth scores predictability with GPT-2. Nothing is trained, and text is analyzed in memory and never stored. [Method and tuning](docs/method.md) · [Signal reference](docs/signals.md) · [CLI, Python and HTTP API](docs/api.md).

## Limitations

These are heuristics, so a flag means "reread this," not "a machine wrote this."

- **Small, narrow comparison.** 9 pairs, one model, drafts prompted by genre. Four drafts are period pastiche (1877 to 1900), which tests the model's imitation of an old style, not its default voice.
- **Old norms.** 19th-century prose is long-sentenced and passive-heavy, so those texts are hard cases for the passive check.
- **Model drafts state wrong facts.** The NASA draft gives the wrong burn time and the Bly draft invents an editor. They're here for style, not content.
- **Dates.** Every human text except the SBA page predates November 2022, when chat-model writing became common. The SBA page is undated.
- **Rules of thumb.** The phrase list is short and misses plenty. Passive is a pattern match, not a parse. Thresholds suit English editorial prose; fiction, legal and technical text have other norms.
- **No detector prediction.** There's no trained classifier, so it can't tell you what a commercial detector will say. English only.

## Sources and license

The code is MIT ([LICENSE](LICENSE)). The sample texts aren't covered by it. The human texts are public domain, credited to NOAA, NASA, the National Park Service, USDA FSIS, the SBA, the Library of Congress and Project Gutenberg, and their use doesn't imply endorsement by any agency. [SOURCES.md](SOURCES.md) has each text's source, license basis, edits and re-download script.

Built by Nelson Ireson. Want this for your team? [tidemillworks.com](https://tidemillworks.com), or hire me on [Upwork](https://www.upwork.com/freelancers/~013b6b47ed435118a5).
