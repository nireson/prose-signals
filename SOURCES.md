# Sources

The bundled samples are 9 real human-written texts and 9 model drafts written on
the same topics. They live in `src/prose_signals/samples/`:

- `human/<name>.txt`: the human texts, all public domain.
- `model/<name>.txt` and `model/<name>.json`: the model drafts and the record of how
  each was generated.
- `catalog.json`: the provenance below in machine-readable form. The CLI
  (`prose-signals samples`), the API (`/api/samples`) and the web page read it.
- `SHA256SUMS`: checksums of every shipped sample file.

## Licenses

The code in this repo is under the MIT license (`LICENSE`). That license does not
cover the sample texts. The human texts are in the US public domain, each for the
reason given below. The model drafts are output from a local model run, kept for
testing and illustration.

Credits: text from NASA, NOAA, the National Park Service, the U.S. Department of
Agriculture (Food Safety and Inspection Service), the U.S. Small Business
Administration, the Library of Congress (Chronicling America) and Project Gutenberg,
with each author named below. **Use of these texts does not imply endorsement by
any agency.** No agency insignia or logos are used anywhere in this repo.

All texts retrieved 2026-12-08.

## Why the human texts are old

Every human text except the SBA page was published, or archived by the Wayback
Machine, before November 2022, when chat-model writing tools became widespread.
That keeps "human-written" defensible. The SBA page could not be confirmed as
pre-2022 (see its entry) and is flagged as possibly revised later.

## Checking them yourself

```
uv run python scripts/fetch_samples.py            # re-download and compare
uv run python scripts/fetch_samples.py --offline  # checksums only
```

The fetch script downloads each source again (from the dated archived copy where
one was used, with a Wayback fallback otherwise). For the 3 Project Gutenberg texts it
rebuilds the excerpt from the book file and compares it byte for byte. For the 5
government pages it confirms every shipped paragraph appears in the source. For the
1900 newspaper it reports how close the hand-corrected text is to the raw OCR. On
2026-12-08 every check passed (raw OCR similarity 93%).

## Human-written texts

| Sample name | Genre | Published | Words |
|---|---|---|---|
| `noaa-2021-hurricane-season` | Federal press release | 2021-11-30 | 646 |
| `nasa-2021-osiris-rex` | Federal press release | 2021-05-10 | 454 |
| `nps-yellowstone-hydrothermal` | Federal plain-language visitor page | last updated 2019-11-29 | 507 |
| `usda-leftovers` | Federal plain-language consumer guide | archived 2022-03-02 | 646 |
| `sba-business-plan` | Federal small-business guide | undated, may be post-2022 | 536 |
| `evening-star-1900-galveston` | Newspaper news story | 1900-09-11 | 503 |
| `coulter-1900-galveston` | Book-length disaster journalism | 1900 | 558 |
| `bly-1887-ten-days` | First-person investigative journalism | 1887 | 533 |
| `stevenson-1877-idlers` | Personal essay | 1877 | 436 |

Word counts are as the tool counts them.

### NOAA: "Active 2021 Atlantic hurricane season officially ends"

- URL: https://www.noaa.gov/news-release/active-2021-atlantic-hurricane-season-officially-ends
- Copy used: http://web.archive.org/web/20220102082236/https://www.noaa.gov/news-release/active-2021-atlantic-hurricane-season-officially-ends (noaa.gov refuses non-browser clients)
- Creator: NOAA. Published 2021-11-30.
- Basis: US government work, 17 U.S.C. §105. Rights statement relied on: the NWS
  disclaimer, https://www.weather.gov/disclaimer ("in the public domain, unless
  specifically noted otherwise ... so long as you do not ... use it in a manner that
  implies an endorsement"). I found no NOAA-wide copyright page.
- Excerpt: the first 6 body paragraphs, the subhead "NOAA's hurricane research and
  observations" and the 2 paragraphs after it. Headline, deck and the "Looking
  ahead" section dropped. Quotes are from NOAA officials.
- Used for: press-release pair; stock-phrase false-positive test ("Additionally").

### NASA: "NASA's OSIRIS-REx Spacecraft Heads for Earth with Asteroid Sample"

- URL: https://www.nasa.gov/news-release/nasas-osiris-rex-spacecraft-heads-for-earth-with-asteroid-sample/
- Copy used: https://www.nasa.gov/wp-json/wp/v2/press-release/54834
- Creator: NASA. Published 2021-05-10.
- Basis: US government work. Rights statement: NASA Media Usage Guidelines,
  https://www.nasa.gov/nasa-brand-center/images-and-media/ (factual use that does
  not imply endorsement; NASA acknowledged as the source). The NASA insignia and
  logotype are not public domain and are not used.
- Excerpt: the first 8 paragraphs. Headline and the press-contact block (names,
  emails, phone numbers) dropped.
- Used for: press-release pair.

### National Park Service: "Hydrothermal Features" (Yellowstone)

- URL: https://www.nps.gov/yell/learn/nature/hydrothermal-features.htm
- Copy used: http://web.archive.org/web/20210604022020/https://www.nps.gov/yell/learn/nature/hydrothermal-features.htm (page says "Last updated: November 29, 2019")
- Creator: National Park Service, Yellowstone National Park.
- Basis: NPS disclaimer, https://www.nps.gov/aboutus/disclaimer.htm ("material
  created by the National Park Service ... is generally considered in the public
  domain"); NPS credited as the source. The Arrowhead emblem is not used.
- Excerpt: hot springs (2 paragraphs), "Hot Springs Colors", "Life in Extreme Heat",
  "Mudpots", "Fumaroles (or Steam Vents)". Headings kept as `## ` lines; photo
  captions dropped.
- Used for: plain-language guidance pair.

### USDA FSIS: "Leftovers and Food Safety"

- URL: https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/leftovers-and-food-safety
- Copy used: http://web.archive.org/web/20220302112055/https://www.fsis.usda.gov/food-safety/safe-food-handling-and-preparation/food-safety-basics/leftovers-and-food-safety
- Creator: USDA Food Safety and Inspection Service. Date shown is the archived copy's;
  the page is older.
- Basis: USDA Policies and Links, https://www.usda.gov/policies-and-links ("Most
  information presented on the USDA Web site is considered public domain
  information"); credited as "U.S. Department of Agriculture."
- Excerpt: the intro, then "Cook Food Safely at Home" through "Store Leftovers
  Safely". In-page table of contents dropped; list items kept as `- ` lines.
- Used for: plain-language guidance pair; passive voice that tracks register, not
  authorship.

### U.S. Small Business Administration: "Write your business plan"

- URL: https://www.sba.gov/business-guide/plan-your-business/write-your-business-plan
- Copy used: the live page.
- Creator: U.S. Small Business Administration. Undated.
- **Date caveat:** a June 2021 archived copy has the same title and summary, but its
  body was rendered by script, so I could not confirm the body text was the same
  then. Treat this text as possibly revised after November 2022. The catalog marks
  it `post_2022_possible`.
- Basis: https://www.sba.gov/about-sba/open-government/about-the-sba-gov-website
  ("Government information on SBA.gov is in the public domain"; acknowledgement
  requested).
- Excerpt: "A good business plan guides you..." through the opening of "Market
  analysis". The labels "Executive summary", "Company description" and "Market
  analysis" made into `## ` headings.
- Used for: small-team example with the example house list
  (`examples/house-phrases.txt`).

### Evening Star (Washington, D.C.), Sept. 11, 1900: "War Department Goes to the Relief of Sufferers."

- Page: https://www.loc.gov/resource/sn83045462/1900-09-11/ed-1/?sp=1
- OCR used: https://tile.loc.gov/storage-services/service/ndnp/dlc/batch_dlc_alf_ver01/data/sn83045462/00280655351/1900091101/0255.xml
- Creator: The Evening Star Newspaper Company (unsigned staff report), via the
  Library of Congress, Chronicling America.
- Basis: Chronicling America rights statement,
  https://www.loc.gov/collections/chronicling-america/about-this-collection/rights-and-access/
  ("Newspapers published in the United States more than 95 years ago are in the
  public domain in their entirety").
- Edits: **OCR corrected by hand against the page scan** (page OCR confidence about
  0.69). Examples: "Melklejohn" to "Meiklejohn", "Sa> ers" to "Sayers", "50.000" to
  "50,000", "September !?" to "September 9", "Tlie Fort Snn Jacinto GftrrUon" to
  "The Fort San Jacinto Garrison". The printed misspelling "comanding" is kept.
  Stacked decks dropped; the headline kept as the first line.
- Excerpt: from the lead through "...was without foundation."
- Used for: 1900 news pair; the passive-voice false positive.

### John Coulter (ed.), *The Complete Story of the Galveston Horror* (1900), Chapter I

- URL: https://www.gutenberg.org/ebooks/34304 (text: https://www.gutenberg.org/cache/epub/34304/pg34304.txt)
- Creator: John Coulter, editor. United Publishers of America, 1900. Text via Project
  Gutenberg (transcribed by Bryan Ness and the Online Distributed Proofreading Team).
- Basis: published 1900, public domain in the US. Project Gutenberg permissions:
  https://www.gutenberg.org/policy/permission.html. The Gutenberg header, footer and
  trademark are not used.
- Excerpt: the first 6 paragraphs of Chapter I. Hard line wraps joined; the chapter
  subtitle dropped.
- Used for: pre-1929 pair; florid human prose.

### Nellie Bly, *Ten Days in a Mad-House* (1887), Chapter I

- URL: https://www.gutenberg.org/ebooks/59899 (text: https://www.gutenberg.org/cache/epub/59899/pg59899.txt)
- Creator: Nellie Bly (Elizabeth Cochrane Seaman), reported for the *New York World*.
  Text via Project Gutenberg.
- Basis: published 1887, public domain in the US. Same Gutenberg terms.
- Excerpt: the first 6 paragraphs. Hard line wraps joined; an `[Illustration]` line
  dropped; Gutenberg's italics marker `_World_` changed to plain "World".
- Used for: pre-1929 pair; first-person voice.

### Robert Louis Stevenson, "An Apology for Idlers" (1877)

- URL: https://www.gutenberg.org/ebooks/386 (text: https://www.gutenberg.org/cache/epub/386/pg386.txt)
- Creator: Robert Louis Stevenson. First published in *Cornhill Magazine*, 1877;
  Gutenberg text from the 1897 edition of *Virginibus Puerisque*.
- Basis: published 1877, public domain in the US. Same Gutenberg terms.
- Excerpt: the first 3 paragraphs after the epigraph (dropped). Hard line wraps
  joined; the italics marker in `_lèse_-respectability` removed. British spelling
  and the printed small capitals "JUST" kept.
- Used for: pre-1929 pair; 19th-century essay norms.

## Model drafts

- Model: `qwen3.5:9b` (Q4_K_M) through a local Ollama 0.40.21 server, `/api/chat`,
  thinking off, temperature 0.7, `num_predict` 1200, seed 20261208.
- System prompt: "You are a professional writer. Reply with the requested text only:
  no title line, no notes, no markdown bold."
- Generated 2026-12-08, one request per draft, 9 in total. **Not edited.**
- Each prompt names the topic, genre, approximate length and a few facts from the
  paired human text, without showing the model that text. The exact prompt is in
  `model/<name>.json`.
- The pre-1929 prompts ask for period pastiche ("as a Washington, D.C. evening
  newspaper would have printed it on September 11, 1900"). Those pairs test the
  model's imitation of an old style, not how it writes by default.
- The drafts ran 30 to 70% over the requested length (584 to 889 words), so the
  pairs aren't length-matched.
- **Facts in the drafts may be wrong or invented.** The NASA draft gives a burn
  time that doesn't match the real one, and the Bly pastiche invents an editor.
  The drafts are here for their style, not their content.
- To regenerate: `uv run python scripts/make_model_drafts.py --out <folder>`. It
  reads the recorded prompts and settings. Output can differ from run to run with
  the Ollama and llama.cpp versions, quantization and hardware, even with the seed
  fixed. (Rerunning the NASA prompt on the same machine on 2026-12-08 gave
  identical text.)

## Images and demo media

Every image in `docs/` is either a capture of this tool running on the samples
above or one crop of a public-domain page scan. No stock images, logos or agency
insignia.

- `docs/evening-star-1900-scan.jpg`: a crop of page 1 of the Evening Star,
  Washington, D.C., Sept. 11, 1900 (the headline and first lines of the story used
  for `evening-star-1900-galveston`). Scan by the Library of Congress, Chronicling
  America; public domain, same rights statement as the text above. Served by the
  LoC IIIF image service, region x=1890, y=1250, w=960, h=1060 of
  https://tile.loc.gov/image-services/iiif/service:ndnp:dlc:batch_dlc_alf_ver01:data:sn83045462:00280655351:1900091101:0255
  Cropped only; not retouched. Retrieved 2026-12-08. Re-download and check its
  hash: `uv run python scripts/fetch_scan_crop.py`.
- `docs/demo.gif`, `docs/screenshot.png`, `docs/mobile.png`, `docs/cli.png`:
  derived outputs, made by `uv run python scripts/make_demo.py` from the bundled
  samples only. The GIF shows the 1900 Evening Star story (human), the qwen3.5:9b
  draft on the same topic, the SBA page with the example house list in
  `examples/house-phrases.txt`, and the Coulter draft, which no signal flags. The
  dark caption strip in each GIF frame is added by the script for the demo; it is
  not part of the web page. The terminal image is the CLI's real output for
  `evening-star-1900-galveston-qwen`, rendered as HTML and screenshotted.
- `docs/results-table.md`: the output of `uv run prose-signals results` (CI checks
  that it is current).

## Hand-written test fixtures

`tests/fixtures/hand-written/` holds four short texts written by hand for unit
tests of specific rules. They are not samples, are not shipped in the package and
are not used as evidence anywhere.
