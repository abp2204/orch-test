# orch-test

A small terminal program built entirely by [orch](https://github.com/abp2204/orchestration-engine), my Claude Code agent orchestrator. It exists to show what orch produces on a real repository, start to finish.

```
$ python3 ascii_art.py
Word: orch
```

The word is drawn in a hand-made 5-row font and then ripples in a travelling wave until you press Ctrl-C, which leaves the flat word on screen.

## The two runs

| PR | Task | What orch delivered |
|---|---|---|
| [#1](https://github.com/abp2204/orch-test/pull/1) | Print a word as ASCII art | `ascii_art.py` with its font, input validation and tests, 728 lines |
| [#2](https://github.com/abp2204/orch-test/pull/2) | Animate the art as a wave | QA-written acceptance tests including a small terminal emulator, then the animation, 1,569 lines. The reviewer passed it on the first round |

Each PR opens with orch's reviewer guide, lists every acceptance criterion with the tests that cover it, and carries the independent reviewer's report. Read PR #2 top to bottom to see the whole flow, from the approved task in `docs/tasks/` to the merge.

## Run it

```bash
python3 ascii_art.py
python3 -m pytest -q      # 256 tests, 1,530 subtests
```

Standard library only, Python 3.12 or newer.

## Next improvements

These are left as the next tasks to hand to orch.

- **Colour gradients** across the wave, switched off when stdout is not a terminal.
- **More characters** in the font, starting with lowercase and punctuation.
- **A `--word` flag** so the animation can start without the prompt, for use in scripts.
