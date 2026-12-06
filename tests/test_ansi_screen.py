"""Self-checks for the test helper ansi_screen.Screen (not for ascii_art.py)."""

import pytest

from ansi_screen import HIDE_CURSOR, SHOW_CURSOR, Screen, UnsupportedSequence


def screen_after(text):
    screen = Screen()
    screen.feed(text)
    return screen


@pytest.mark.parametrize("back_to_top", [
    "\x1b[3A", "\x1b[3F", "\x1b[2A\r", "\x1bM\x1bM\x1bM\r",
])
def test_redraw_over_previous_lines(back_to_top):
    # Two 3-line frames, the second drawn over the first.
    start = "\x1b[2A\r" not in back_to_top
    first = "aaa\nbbb\nccc" + ("\n" if start else "")
    screen = screen_after("prompt\n" + first + back_to_top + "xx\nyy\nzz")
    assert screen.text() == ("prompt", "xxa", "yyb", "zzc")
    assert screen.snapshots[0][0] == ("prompt", "aaa", "bbb", "ccc")


def test_save_and_restore_cursor():
    screen = screen_after("p\n\x1b7one\ntwo\n\x1b8\x1b[Jthree\n")
    assert screen.text() == ("p", "three")
    assert screen.upward_moves == 1


def test_erase_in_line_modes():
    assert screen_after("abcdef\r\x1b[2C\x1b[K").text() == ("ab",)
    assert screen_after("abcdef\r\x1b[2C\x1b[1K").text() == ("   def",)
    assert screen_after("abcdef\x1b[2K").text() == ("",)


def test_whole_screen_clear_is_recorded():
    assert screen_after("abc\x1b[2J").whole_screen_cleared
    assert not screen_after("abc\n\x1b[A\x1b[J").whole_screen_cleared


def test_cursor_visibility_and_ignored_styles():
    screen = screen_after(HIDE_CURSOR + "\x1b[1mhi\x1b[0m")
    assert not screen.cursor_visible and screen.text() == ("hi",)
    screen.feed(SHOW_CURSOR)
    assert screen.cursor_visible


def test_escape_sequence_cut_off_at_the_end_is_ignored():
    screen = screen_after("abc\x1b[1")
    assert screen.text() == ("abc",)


@pytest.mark.parametrize("text", ["\x1b[H", "\x1b[5;1H", "\x1b[?1049h", "a\tb"])
def test_unsupported_output_is_refused(text):
    with pytest.raises(UnsupportedSequence):
        screen_after(text)
