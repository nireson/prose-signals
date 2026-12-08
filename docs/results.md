# Results on real texts

On 9 public-domain human texts and 9 `qwen3.5:9b` drafts on the same topics, sentence rhythm and stock phrases fired more often on the drafts, and passive voice fired more often on the human texts. Nine pairs is far too few for an accuracy figure, and this is not one.

Every number on this page comes from one command, run on the shipped files with the current rules:

```bash
uv run prose-signals results          # Markdown, the same as results-table.md
uv run prose-signals results --json   # the numbers as JSON
```

The full per-text table is in [results-table.md](results-table.md). CI fails if that file and the command's output ever differ. Where each text came from, and how each draft was generated, is in [SOURCES.md](../SOURCES.md).

## Per group

| Signal | Elevated: human | Elevated: model | Median: human | Median: model |
|---|---|---|---|---|
| Rhythm (variation score) | 5 of 9 | 8 of 9 | 0.38 | 0.35 |
| Openers (subject-first share) | 0 of 9 | 1 of 9 | 0.64 | 0.68 |
| Stock phrases (per 1,000 words) | 1 of 9 | 5 of 9 | 0.00 | 4.29 |
| Passive (share of sentences) | 5 of 9 | 4 of 9 | 0.21 | 0.15 |
| Any signal | 7 of 9 | 8 of 9 | | |

"Elevated" means medium or high. In 7 of 9 pairs the draft had the more even rhythm of the two.

## What I take from it

- **Stock phrases separate the groups best here.** The median human text had none; the median draft had about 4 per 1,000 words. The draft on the 1900 Evening Star story has "a testament", "serves as a reminder" and "landscape" (as in "a landscape of ruin").
- **Rhythm leans the right way but fires on real writing too.** It flagged 8 of 9 drafts and 5 of 9 human texts. The medians, 0.35 and 0.38, are close.
- **Passive voice tracks register, not authorship.** Government releases and 1900 newspaper prose are passive-heavy by convention.
- **"Any signal" is nearly useless as a verdict.** 7 of 9 human texts tripped something. That's why the tool reports each signal separately and never adds them up.

## False positives worth reading

- **Passive voice, high, on the 1900 Evening Star story** (`evening-star-1900-galveston`): 9 of 26 sentences, 35%. "A conference of the officials was held with the result that orders were dispatched for the immediate shipment to Galveston of 855 tents and 50,000 rations." That's standard wire-era news style. I walk through reading and dismissing it in [signals-for-editors.md](signals-for-editors.md#a-worked-example-the-1900-story).
- **Passive voice, high, on USDA, Coulter and Stevenson.** Coulter's 1900 disaster book reaches 56%.
- **Stock phrases, medium, on the NOAA 2021 release**: "Additionally" and "ultimately", both in ordinary agency sentences.
- **Rhythm, medium, on 5 human texts**, including the NASA and NOAA releases.

## Misses worth reading

- **`coulter-1900-galveston-qwen` trips nothing.** Every signal is low, while the real Coulter text trips rhythm and passive. The draft still reads as pastiche to a person ("a date that would soon be etched into the collective memory of Galveston in blood and salt"), and nothing in the rules catches that.
- **`usda-leftovers-qwen` trips only rhythm.** The plain-language consumer genre gives the model little room for flourish.
- **`bly-1887-ten-days-qwen` and `stevenson-1877-idlers-qwen` have no stock phrases** by the built-in list. Period pastiche avoids modern filler.

## Limits of this comparison

- **Small n.** 9 pairs, one of each topic. Treat it as a check that the signals behave as documented.
- **One model.** Every draft is `qwen3.5:9b` at temperature 0.7 through Ollama. Other models write differently.
- **Genre prompts.** Each prompt named the genre, length and a few facts from the human text. Four of them asked for period pastiche (1877 to 1900), which tests imitation of an old style, not the model's default voice.
- **19th-century norms.** Long sentences and heavy passive were normal in 1900 news, so those texts are a hard case for the passive signal by design.
- **Length.** Drafts ran 30 to 70% over the requested length, so the pairs aren't length-matched.
- **Facts in the drafts may be wrong.** The NASA draft gives the wrong burn time, and the Bly draft invents an editor. The drafts are here for their style, not their content.
- **The SBA page is undated** and may have been revised after November 2022. Every other human text predates it.
