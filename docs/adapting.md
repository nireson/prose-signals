# Adapting it for your team

Most of the value for a particular publication or business comes from three changes: your own phrase list, cut-offs that fit your kind of copy, and a check that runs before anything goes out. All three are small.

## 1. A house phrase list

The built-in list lives in `PHRASES` in `src/prose_signals/signals/transitions.py`. You don't need to edit it: put your own phrases in a text file, one per line (lines starting with `#` are ignored), and pass it in.

```bash
uv run prose-signals check page.txt --phrases examples/house-phrases.txt
```

[`examples/house-phrases.txt`](../examples/house-phrases.txt) is a 13-phrase example of business jargon a team might agree to cut. On the real SBA "Write your business plan" page it moves stock phrases from low to medium ("comprehensive" twice, "roadmap"). On the `qwen3.5:9b` draft on the same topic it moves them from medium (4 phrases) to high (12). On the web page, open either SBA sample and click "Check again with an example house list", or paste your lines into "Add your own phrases". Over the API, send them as `extra_phrases`.

## 2. Cut-offs for your kind of copy

Each signal's cut-offs are named constants at the top of its module in `src/prose_signals/signals/`:

| Signal | Constants |
|---|---|
| Rhythm | `CV_MEDIUM = 0.40`, `CV_HIGH = 0.25`, `WINDOW`, `BAND` in `burstiness.py` |
| Openers | `THRESHOLDS`, `DEFAULT_THRESHOLDS`, `COMMON_RUN_LENGTH` in `openers.py` |
| Stock phrases | `RATE_MEDIUM = 3.0`, `RATE_HIGH = 6.0` (per 1,000 words) in `transitions.py` |
| Passive voice | `DENSITY_MEDIUM = 0.18`, `DENSITY_HIGH = 0.30` in `passive.py` |

They aren't settable per request. A science desk that writes "was measured" all day might raise the passive cut-offs in a fork. To see what a change does, run `uv run prose-signals results` before and after on your own copy; [`scripts/rule_variants.py`](../scripts/rule_variants.py) shows the pattern for comparing rule versions.

## 3. A check before publishing

`--fail-on` makes the CLI exit with status 3 when any signal reaches a level, so a script or CI job can stop on a flagged draft:

```yaml
# .github/workflows/copy-check.yml
on: pull_request
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv tool install git+https://github.com/nireson/prose-signals
      - run: |
          for f in posts/*.md; do
            prose-signals check "$f" --phrases house-phrases.txt --fail-on high || exit 1
          done
```

For a CMS or a Google Docs add-on, `POST /api/analyze` takes the draft and your phrase list in one call and returns the flagged spans ([api.md](api.md)).

Whatever you set up, keep the output in front of the writer as a reason to reread. It shouldn't be a gate an editor uses to accuse anyone.

If you'd rather have this set up for you, [Tidemill](https://tidemillworks.com) does AI and automation for small teams. That covers a house list built from your style guide, cut-offs tuned on your own past copy, and the check wired into the CMS or Google Docs your team already uses.
