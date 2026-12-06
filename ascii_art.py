#!/usr/bin/env python3
"""Prompt for a word and show it as large ASCII art rippling in a wave.

Usage:
    ./ascii_art.py
    python3 ascii_art.py

Supported characters are A-Z, 0-9 and space; lowercase letters are drawn
as uppercase. Unsupported input is reported on stderr and the prompt is
shown again. Empty input or Ctrl-D exits with status 0; Ctrl-C at the
prompt exits with status 130.

After a valid word the art animates in place (a sine wave travelling
across its columns) until Ctrl-C, which leaves the flat art on screen and
exits with status 0. The animation is drawn with ANSI escape sequences on
every run, whether stdout is a terminal, a pipe or a file.
"""

import math
import sys
import time

PROMPT = "Enter a word: "
GAP = "  "  # blank columns between neighbouring glyphs
HEIGHT = 5
EXIT_INTERRUPTED = 130  # shell convention for "ended by Ctrl-C" (128 + SIGINT)

# Wave animation.
AMPLITUDE = 2  # rows a column moves up or down from its flat position
FPS = 12  # frames drawn per second
PERIOD_FRAMES = 18  # frames per wave cycle (1.5 s at 12 fps)
WAVELENGTH = 16  # columns per wave
FRAME_ROWS = HEIGHT + 2 * AMPLITUDE

HIDE_CURSOR = "\x1b[?25l"
SHOW_CURSOR = "\x1b[?25h"
CURSOR_UP_AREA = f"\x1b[{FRAME_ROWS}A"  # back to the top of the animation area
CLEAR_BELOW = "\x1b[J"  # erase from the cursor to the end of the screen

# Hand-drawn font: 5 rows per glyph, every row of a glyph the same width.
# Glyphs carry no padding of their own; render() inserts GAP between them.
FONT: dict[str, tuple[str, ...]] = {
    "A": (
        " ### ",
        "#   #",
        "#####",
        "#   #",
        "#   #",
    ),
    "B": (
        "#### ",
        "#   #",
        "#### ",
        "#   #",
        "#### ",
    ),
    "C": (
        " ####",
        "#    ",
        "#    ",
        "#    ",
        " ####",
    ),
    "D": (
        "#### ",
        "#   #",
        "#   #",
        "#   #",
        "#### ",
    ),
    "E": (
        "#####",
        "#    ",
        "#### ",
        "#    ",
        "#####",
    ),
    "F": (
        "#####",
        "#    ",
        "#### ",
        "#    ",
        "#    ",
    ),
    "G": (
        " ####",
        "#    ",
        "#  ##",
        "#   #",
        " ####",
    ),
    "H": (
        "#   #",
        "#   #",
        "#####",
        "#   #",
        "#   #",
    ),
    "I": (
        "###",
        " # ",
        " # ",
        " # ",
        "###",
    ),
    "J": (
        "  ###",
        "    #",
        "    #",
        "#   #",
        " ### ",
    ),
    "K": (
        "#   #",
        "#  # ",
        "###  ",
        "#  # ",
        "#   #",
    ),
    "L": (
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#####",
    ),
    "M": (
        "#   #",
        "## ##",
        "# # #",
        "#   #",
        "#   #",
    ),
    "N": (
        "#   #",
        "##  #",
        "# # #",
        "#  ##",
        "#   #",
    ),
    "O": (
        " ### ",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ),
    "P": (
        "#### ",
        "#   #",
        "#### ",
        "#    ",
        "#    ",
    ),
    "Q": (
        " ### ",
        "#   #",
        "# # #",
        "#  # ",
        " ## #",
    ),
    "R": (
        "#### ",
        "#   #",
        "#### ",
        "#  # ",
        "#   #",
    ),
    "S": (
        " ####",
        "#    ",
        " ### ",
        "    #",
        "#### ",
    ),
    "T": (
        "#####",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
    ),
    "U": (
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ),
    "V": (
        "#   #",
        "#   #",
        "#   #",
        " # # ",
        "  #  ",
    ),
    "W": (
        "#   #",
        "#   #",
        "# # #",
        "## ##",
        "#   #",
    ),
    "X": (
        "#   #",
        " # # ",
        "  #  ",
        " # # ",
        "#   #",
    ),
    "Y": (
        "#   #",
        " # # ",
        "  #  ",
        "  #  ",
        "  #  ",
    ),
    "Z": (
        "#####",
        "   # ",
        "  #  ",
        " #   ",
        "#####",
    ),
    "0": (
        " ### ",
        "#  ##",
        "# # #",
        "##  #",
        " ### ",
    ),
    "1": (
        " # ",
        "## ",
        " # ",
        " # ",
        "###",
    ),
    "2": (
        " ### ",
        "#   #",
        "   # ",
        "  #  ",
        "#####",
    ),
    "3": (
        "#### ",
        "    #",
        " ### ",
        "    #",
        "#### ",
    ),
    "4": (
        "#   #",
        "#   #",
        "#####",
        "    #",
        "    #",
    ),
    "5": (
        "#####",
        "#    ",
        "#### ",
        "    #",
        "#### ",
    ),
    "6": (
        " ### ",
        "#    ",
        "#### ",
        "#   #",
        " ### ",
    ),
    "7": (
        "#####",
        "    #",
        "   # ",
        "  #  ",
        "  #  ",
    ),
    "8": (
        " ### ",
        "#   #",
        " ### ",
        "#   #",
        " ### ",
    ),
    "9": (
        " ### ",
        "#   #",
        " ####",
        "    #",
        " ### ",
    ),
    " ": (
        "   ",
        "   ",
        "   ",
        "   ",
        "   ",
    ),
}

# Every character accepted as input: the font's own keys plus lowercase
# letters. Input is checked against this set *before* uppercasing, because
# str.upper() maps some non-ASCII letters onto ASCII ("ß" -> "SS", "ı" -> "I").
_ACCEPTED = frozenset(FONT) | frozenset(ch.lower() for ch in FONT)


class UnsupportedCharacterError(ValueError):
    """Raised by render() for input the font cannot draw."""

    def __init__(self, chars: list[str]) -> None:
        self.chars = chars
        super().__init__(
            "Unsupported character(s): " + ", ".join(repr(ch) for ch in chars)
        )


def render(word: str) -> str:
    """Return `word` drawn in the built-in font as 5 newline-separated lines.

    Leading and trailing whitespace is stripped and lowercase letters are
    drawn as uppercase. Raises UnsupportedCharacterError naming each
    character outside A-Z, a-z, 0-9 and space (once each, in order).
    """
    word = word.strip()
    bad = [ch for ch in dict.fromkeys(word) if ch not in _ACCEPTED]
    if bad:
        raise UnsupportedCharacterError(bad)
    glyphs = [FONT[ch.upper()] for ch in word]
    return "\n".join(GAP.join(glyph[row] for glyph in glyphs) for row in range(HEIGHT))


def _column_offset(column: int, frame: int) -> int:
    """Vertical shift, in rows, of `column` in `frame` (positive is down)."""
    # Reduce the frame first so the float maths, and hence the result, is
    # exactly periodic for any frame number, negative or huge.
    phase = (frame % PERIOD_FRAMES) / PERIOD_FRAMES
    angle = 2 * math.pi * (column / WAVELENGTH - phase)
    return round(AMPLITUDE * math.sin(angle))


def wave_frame(word: str, frame: int) -> str:
    """Return frame number `frame` of the wave animation of `word`.

    Each column of render(word) is shifted up or down as a block by a
    travelling sine wave. The result is 5 + 2 * AMPLITUDE newline-separated
    lines, each as wide as the flat art. Pure: no I/O, no clock. Raises
    UnsupportedCharacterError exactly as render() does.
    """
    flat = render(word).split("\n")
    width = len(flat[0])
    grid = [[" "] * width for _ in range(FRAME_ROWS)]
    for col in range(width):
        top = AMPLITUDE + _column_offset(col, frame)
        for row in range(HEIGHT):
            grid[top + row][col] = flat[row][col]
    return "\n".join("".join(line) for line in grid)


def animate(word: str) -> None:
    """Draw the wave for `word` in place until Ctrl-C, then leave the flat art.

    Returns normally on Ctrl-C. Any other exception propagates, but the
    cursor is always shown again first.
    """
    out = sys.stdout
    art = render(word)
    reserved = False  # True once the empty area is on screen, cursor below it
    try:
        try:
            # Hide the cursor and reserve the area in one write, so every
            # frame (and the final flat art) can start by moving up to the
            # area's top without ever reaching the prompt line.
            out.write(HIDE_CURSOR + "\n" * FRAME_ROWS)
            reserved = True
            out.flush()
            frame = 0
            next_time = time.monotonic()
            while True:
                out.write(CURSOR_UP_AREA + wave_frame(word, frame) + "\n")
                out.flush()
                frame = (frame + 1) % PERIOD_FRAMES
                next_time += 1 / FPS
                delay = next_time - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                else:  # fell behind (slow terminal): don't try to catch up
                    next_time = time.monotonic()
        except KeyboardInterrupt:
            back = CURSOR_UP_AREA if reserved else ""
            out.write(back + CLEAR_BELOW + art + "\n")
    finally:
        out.write(SHOW_CURSOR)
        out.flush()


def main() -> int:
    """Prompt until a valid word is entered, animate it, return an exit status."""
    try:
        while True:
            try:
                word = input(PROMPT).strip()
            except EOFError:  # Ctrl-D
                print()
                return 0
            if not word:
                return 0
            try:
                render(word)
            except UnsupportedCharacterError as err:
                print(err, file=sys.stderr)
                continue
            break
    except KeyboardInterrupt:
        print()
        return EXIT_INTERRUPTED
    # Ctrl-C during the animation is the normal way a run ends: status 0.
    animate(word)
    return 0


if __name__ == "__main__":
    sys.exit(main())
