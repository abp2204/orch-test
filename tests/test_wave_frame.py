"""wave_frame(word, frame): one frame of the column-ripple animation, as text."""

import io
import string
import sys

import pytest

import ascii_art
from ascii_art import UnsupportedCharacterError, render
from support import column_offsets

# Valid words of many shapes: lowercase, padded, one glyph, inner spaces, digits.
WORDS = [
    "HELLO",
    "hello",
    "  Hello  ",
    "I",
    "hi",
    "A B",
    "Wave 42",
    "MM",
    string.ascii_uppercase,
    string.digits,
]
SINGLE_CHARACTERS = list(string.ascii_uppercase + string.digits)
# Words at least half a wavelength (8 columns) wide.
WIDE_WORDS = ["HELLO", "hello", "MM", "Wave 42", "ascii art", string.ascii_uppercase]


def period():
    return range(ascii_art.PERIOD_FRAMES)


def frame_lines(word, f):
    return ascii_art.wave_frame(word, f).split("\n")


def inked_offsets(word, f):
    """(column, offset) for every column that has ink in render(word)."""
    offsets = column_offsets(word, ascii_art.wave_frame(word, f))
    return [(c, off) for c, off in enumerate(offsets) if off is not None]


# -------------------------------------------------------------- shape

def test_wave_frame_returns_text():
    assert isinstance(ascii_art.wave_frame("HELLO", 0), str)


@pytest.mark.parametrize("word", WORDS + SINGLE_CHARACTERS)
def test_wave_frame_has_five_plus_twice_amplitude_lines(word):
    for f in period():
        assert len(frame_lines(word, f)) == 5 + 2 * ascii_art.AMPLITUDE == 9, f"frame {f}"


@pytest.mark.parametrize("word", WORDS + SINGLE_CHARACTERS)
def test_wave_frame_lines_are_as_wide_as_render_lines(word):
    width = len(render(word).split("\n")[0])
    for f in period():
        assert [len(line) for line in frame_lines(word, f)] == [width] * 9, f"frame {f}"


@pytest.mark.parametrize("word", WORDS + SINGLE_CHARACTERS)
def test_each_column_is_the_render_column_shifted_as_a_block(word):
    # column_offsets fails unless every column is that column of render(word),
    # moved up or down by at most AMPLITUDE rows, with spaces everywhere else.
    for f in period():
        column_offsets(word, ascii_art.wave_frame(word, f))


# ------------------------------------------------------------- the wave

@pytest.mark.parametrize("word", WORDS)
def test_neighbouring_columns_differ_by_at_most_one_row(word):
    # Blank columns hide their offset, so compare every pair of inked columns:
    # steps of at most 1 row per column allow at most (distance) rows apart.
    for f in period():
        inked = inked_offsets(word, f)
        for i, (c1, o1) in enumerate(inked):
            for c2, o2 in inked[i + 1:]:
                assert abs(o1 - o2) <= c2 - c1, (
                    f"frame {f}: column {c1} at {o1}, column {c2} at {o2}")


@pytest.mark.parametrize("word", WIDE_WORDS)
def test_wide_word_has_columns_at_different_heights_in_every_frame(word):
    assert len(render(word).split("\n")[0]) >= ascii_art.WAVELENGTH // 2
    for f in period():
        heights = {off for _, off in inked_offsets(word, f)}
        assert len(heights) > 1, f"frame {f}: every column at offset {heights}"


def test_consecutive_frames_are_not_all_identical():
    frames = [ascii_art.wave_frame("HELLO", f) for f in range(ascii_art.PERIOD_FRAMES + 1)]
    assert any(a != b for a, b in zip(frames, frames[1:]))


@pytest.mark.parametrize("word", ["HELLO", "MM", "I"])
def test_every_column_moves_during_one_period(word):
    seen = {}
    for f in period():
        for c, off in inked_offsets(word, f):
            seen.setdefault(c, set()).add(off)
    still = [c for c, offs in seen.items() if len(offs) < 2]
    assert not still, f"columns {still} never change offset"


@pytest.mark.parametrize("word", ["HELLO", "hi", "Wave 42", "I"])
def test_wave_frame_repeats_every_period_frames(word):
    p = ascii_art.PERIOD_FRAMES
    for f in list(range(-p, 3 * p)) + [1000, 123457]:
        assert ascii_art.wave_frame(word, f) == ascii_art.wave_frame(word, f + p), f"frame {f}"


@pytest.mark.parametrize("word", ["HELLO", "MM", "Wave 42"])
def test_offsets_reach_both_extremes_within_one_period(word):
    amp = ascii_art.AMPLITUDE
    seen = {off for f in period() for _, off in inked_offsets(word, f)}
    assert -amp in seen and amp in seen, f"offsets seen: {sorted(seen)}"
    assert seen <= set(range(-amp, amp + 1))


# ------------------------------------------------------------ bad input

@pytest.mark.parametrize("word", ["hi!", "a?b!c?", "a\tb", "straße", "#"])
def test_wave_frame_rejects_unsupported_characters_like_render(word):
    with pytest.raises(UnsupportedCharacterError) as expected:
        render(word)
    with pytest.raises(UnsupportedCharacterError) as actual:
        ascii_art.wave_frame(word, 0)
    assert actual.value.chars == expected.value.chars
    assert str(actual.value) == str(expected.value)


# ---------------------------------------------------------------- purity

class _NoStdin(io.TextIOBase):
    def read(self, *args):
        raise AssertionError("read from stdin")

    readline = read


def test_wave_frame_is_pure(capfd, monkeypatch):
    monkeypatch.setattr(sys, "stdin", _NoStdin())
    first = [ascii_art.wave_frame("Hello 42", f) for f in period()]
    again = [ascii_art.wave_frame("Hello 42", f) for f in period()]
    assert first == again
    assert capfd.readouterr() == ("", "")
