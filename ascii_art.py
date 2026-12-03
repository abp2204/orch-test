#!/usr/bin/env python3
"""Prompt for a word and print it as large ASCII art.

Usage:
    ./ascii_art.py
    python3 ascii_art.py

Supported characters are A-Z, 0-9 and space; lowercase letters are drawn
as uppercase. Unsupported input is reported on stderr and the prompt is
shown again. Empty input or Ctrl-D exits with status 0; Ctrl-C exits with
status 130.
"""

import sys

PROMPT = "Enter a word: "
GAP = "  "  # blank columns between neighbouring glyphs
HEIGHT = 5
EXIT_INTERRUPTED = 130  # shell convention for "ended by Ctrl-C" (128 + SIGINT)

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


def main() -> int:
    """Prompt until a valid word is entered, print its art, return an exit status."""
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
                art = render(word)
            except UnsupportedCharacterError as err:
                print(err, file=sys.stderr)
                continue
            print(art)
            return 0
    except KeyboardInterrupt:
        print()
        return EXIT_INTERRUPTED


if __name__ == "__main__":
    sys.exit(main())
