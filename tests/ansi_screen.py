"""A small terminal emulator, so tests can check what the animation looks like.

The animation writes text and ANSI escape sequences to stdout. Feeding that
output to `Screen` replays it the way a terminal would, so tests can assert on
what ends up on screen (frames drawn in place, the flat art left behind at the
end, the cursor visible or hidden) without caring which of several equivalent
escape sequences the script chose.

Supported, because an in-place redraw may use any of them:

* plain text, "\\n" (start of the next line, as a terminal does with the
  default ONLCR output setting), "\\r" and "\\b";
* cursor movement relative to the cursor: CSI n A/B/C/D (up/down/right/left),
  CSI n E/F (next/previous line), CSI n G (column), ESC M (reverse index),
  ESC D (index) and ESC E (next line);
* erasing: CSI n K (in line) and CSI n J (in display; modes 2 and 3 clear the
  whole screen and are recorded in `whole_screen_cleared`), ESC c (full reset,
  also recorded as a whole-screen clear);
* saving and restoring the cursor: ESC 7 / ESC 8 and CSI s / CSI u;
* cursor hide/show: CSI ?25l / CSI ?25h;
* SGR (CSI ... m) is accepted and ignored: it does not move anything.

Anything else raises `UnsupportedSequence`, naming the sequence. In
particular absolute cursor positioning (CSI H/f/d) is refused: when stdout is
a pipe or a file the script cannot know where on the screen the animation
area is, so it has to move the cursor relative to where it is.

The screen has no fixed size: it grows downward and rightward as needed and
never wraps or scrolls. The cursor stops at the top row and the left column.
"""

from __future__ import annotations

import re

HIDE_CURSOR = "\x1b[?25l"
SHOW_CURSOR = "\x1b[?25h"

_CSI = re.compile(r"\x1b\[([0-?]*)([ -/]*)([@-~])")
_PARTIAL_CSI = re.compile(r"\x1b\[[0-?]*[ -/]*")
_ALTERNATE_SCREEN_MODES = {"47", "1047", "1049"}


class UnsupportedSequence(AssertionError):
    """Raised for output the emulator cannot interpret."""


class Screen:
    def __init__(self) -> None:
        self.lines: list[list[str]] = []
        self.row = 0
        self.col = 0
        self.cursor_visible = True
        self.saved = (0, 0)
        self.whole_screen_cleared = False
        self.upward_moves = 0
        # (screen text, cursor visible) captured just before every upward
        # cursor movement: the moment a redraw starts going back over the
        # frame it has just finished drawing.
        self.snapshots: list[tuple[tuple[str, ...], bool]] = []

    # ------------------------------------------------------------------ text

    def text(self) -> tuple[str, ...]:
        """The screen as lines, trailing spaces removed."""
        return tuple("".join(line).rstrip() for line in self.lines)

    def snapshot(self) -> tuple[tuple[str, ...], bool]:
        return self.text(), self.cursor_visible

    # --------------------------------------------------------------- parsing

    def feed(self, text: str) -> None:
        """Interpret `text`. An escape sequence cut off at the very end of
        `text` is ignored, so partial output can be fed while it arrives."""
        i, n = 0, len(text)
        while i < n:
            ch = text[i]
            if ch == "\x1b":
                if i + 1 >= n:
                    return
                nxt = text[i + 1]
                if nxt == "[":
                    m = _CSI.match(text, i)
                    if m is None:
                        if _PARTIAL_CSI.fullmatch(text, i):
                            return
                        raise UnsupportedSequence(
                            f"malformed CSI sequence {text[i:i + 12]!r}")
                    self._csi(m.group(1), m.group(2), m.group(3), m.group(0))
                    i = m.end()
                    continue
                self._esc(nxt)
                i += 2
                continue
            if ch == "\n":
                self.row += 1
                self.col = 0
            elif ch == "\r":
                self.col = 0
            elif ch == "\b":
                self.col = max(0, self.col - 1)
            elif ch < " " or ch == "\x7f":
                raise UnsupportedSequence(f"unexpected control character {ch!r}")
            else:
                self._put(ch)
            i += 1

    def _esc(self, ch: str) -> None:
        if ch == "7":
            self.saved = (self.row, self.col)
        elif ch == "8":
            self._move_to(*self.saved)
        elif ch == "M":
            self._move_to(self.row - 1, self.col)
        elif ch == "D":
            self.row += 1
        elif ch == "E":
            self.row += 1
            self.col = 0
        elif ch == "c":
            self.whole_screen_cleared = True
            self.lines.clear()
            self.row = self.col = 0
        else:
            raise UnsupportedSequence(f"unsupported escape sequence {'ESC ' + ch!r}")

    def _csi(self, params: str, inter: str, final: str, raw: str) -> None:
        if inter:
            raise UnsupportedSequence(f"unsupported CSI sequence {raw!r}")
        if params.startswith("?"):
            if final not in "hl":
                raise UnsupportedSequence(f"unsupported CSI sequence {raw!r}")
            for mode in params[1:].split(";"):
                if mode == "25":
                    self.cursor_visible = final == "h"
                elif mode in _ALTERNATE_SCREEN_MODES:
                    raise UnsupportedSequence(
                        f"alternate screen buffer {raw!r}: the animation must be "
                        "drawn in place on the normal screen")
                else:
                    raise UnsupportedSequence(f"unsupported private mode {raw!r}")
            return
        if final == "m":  # colours/styles: no effect on layout
            return
        try:
            args = [int(p) if p else None for p in params.split(";")] if params else []
        except ValueError:
            raise UnsupportedSequence(f"unsupported CSI sequence {raw!r}") from None
        first = args[0] if args and args[0] is not None else None
        count = max(1, first or 1)
        mode = first or 0
        if final == "A":
            self._move_to(self.row - count, self.col)
        elif final == "B":
            self.row += count
        elif final == "C":
            self.col += count
        elif final == "D":
            self.col = max(0, self.col - count)
        elif final == "E":
            self.row += count
            self.col = 0
        elif final == "F":
            self._move_to(self.row - count, 0)
        elif final == "G":
            self.col = count - 1
        elif final == "K":
            self._erase_in_line(mode, raw)
        elif final == "J":
            self._erase_in_display(mode, raw)
        elif final == "s":
            self.saved = (self.row, self.col)
        elif final == "u":
            self._move_to(*self.saved)
        elif final in "Hfd":
            raise UnsupportedSequence(
                f"absolute cursor positioning {raw!r}: move the cursor relative "
                "to its position (stdout may be a pipe or a file)")
        else:
            raise UnsupportedSequence(f"unsupported CSI sequence {raw!r}")

    # -------------------------------------------------------------- effects

    def _move_to(self, row: int, col: int) -> None:
        row = max(0, row)
        if row < self.row:
            self.upward_moves += 1
            self.snapshots.append(self.snapshot())
        self.row, self.col = row, max(0, col)

    def _line(self) -> list[str]:
        while len(self.lines) <= self.row:
            self.lines.append([])
        return self.lines[self.row]

    def _put(self, ch: str) -> None:
        line = self._line()
        if len(line) < self.col:
            line.extend(" " * (self.col - len(line)))
        if self.col < len(line):
            line[self.col] = ch
        else:
            line.append(ch)
        self.col += 1

    def _erase_in_line(self, mode: int, raw: str) -> None:
        line = self._line()
        if mode == 0:
            del line[self.col:]
        elif mode == 1:
            for j in range(min(self.col + 1, len(line))):
                line[j] = " "
        elif mode == 2:
            line.clear()
        else:
            raise UnsupportedSequence(f"unsupported CSI sequence {raw!r}")

    def _erase_in_display(self, mode: int, raw: str) -> None:
        if mode == 0:
            self._erase_in_line(0, raw)
            del self.lines[self.row + 1:]
        elif mode == 1:
            for r in range(min(self.row, len(self.lines))):
                self.lines[r] = []
            self._erase_in_line(1, raw)
        elif mode in (2, 3):
            self.whole_screen_cleared = True
            self.lines.clear()
        else:
            raise UnsupportedSequence(f"unsupported CSI sequence {raw!r}")
