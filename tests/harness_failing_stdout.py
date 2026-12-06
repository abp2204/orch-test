"""Run ascii_art.main() with a stdout that fails once in the middle of the animation.

Used by test_animation.py in a separate process, so a script that hangs or
keeps animating cannot hang the test run. Usage:

    python harness_failing_stdout.py WORD

Types WORD at the prompt. Once the cursor has been hidden and a couple of
frames' worth of output has been written, the next write to stdout raises
RuntimeError(FAILURE). Everything else written goes to the real stdout. A
summary line "exploded=<bool> outcome=<...>" is written to stderr at the end.
"""

import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ascii_art  # noqa: E402

HIDE_CURSOR = "\x1b[?25l"
FAILURE = "simulated unexpected failure while drawing"


class FailingStdout(io.TextIOBase):
    def __init__(self, real, word: str) -> None:
        self.real = real
        width = len(ascii_art.render(word).split("\n")[0])
        self.frame_chars = 9 * (width + 1)  # one 9-row frame
        self.text = ""
        self.exploded = False
        self.length_at_explosion = 0

    def writable(self) -> bool:
        return True

    def isatty(self) -> bool:
        return False

    def write(self, s: str) -> int:
        if not self.exploded:
            hide = self.text.find(HIDE_CURSOR)
            if hide != -1 and len(self.text) - hide > 2 * self.frame_chars:
                self.exploded = True
                self.length_at_explosion = len(self.text)
                raise RuntimeError(FAILURE)
        elif len(self.text) - self.length_at_explosion > 20 * self.frame_chars:
            self.real.flush()
            sys.__stderr__.write("exploded=True outcome=kept-animating-after-the-error\n")
            sys.__stderr__.flush()
            os._exit(3)
        self.text += s
        self.real.write(s)
        return len(s)

    def flush(self) -> None:
        self.real.flush()


def main() -> None:
    word = sys.argv[1]
    out = FailingStdout(sys.stdout, word)
    sys.stdout = out
    sys.stdin = io.StringIO(word + "\n")
    try:
        outcome = f"returned-{ascii_art.main()}"
    except Exception as exc:  # the failure itself, or whatever main() turned it into
        outcome = f"raised-{type(exc).__name__}"
    sys.__stdout__.flush()
    sys.__stderr__.write(f"exploded={out.exploded} outcome={outcome}\n")


if __name__ == "__main__":
    main()
