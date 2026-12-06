"""The running animation: in-place redraw, speed, Ctrl-C, pipes, files and ttys.

Each run starts the real script, types a word, waits for the first frame,
lets it animate, then sends SIGINT. The output is replayed on a small
terminal emulator (ansi_screen.Screen) so the tests check what a terminal
would show rather than which escape sequences were used.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

import ascii_art
from ansi_screen import HIDE_CURSOR, SHOW_CURSOR, Screen
from support import SCRIPT, WAIT, normalise, posix_only, run_animation

pytestmark = posix_only

AREA_ROWS = 9  # 5 + 2 * AMPLITUDE
HARNESS = Path(__file__).resolve().parent / "harness_failing_stdout.py"
ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b[^\[]")


def flat_art(word):
    return tuple(line.rstrip() for line in ascii_art.render(word).split("\n"))


def assert_left_flat_art(run):
    """After Ctrl-C the animation area holds exactly the flat art, inside the
    rows the animation used, with the cursor visible and below the art."""
    rec = run.recording()
    assert normalise(rec.final_area) == flat_art(run.word), (
        "screen after Ctrl-C:\n" + "\n".join(rec.final_area))
    assert rec.header_always_intact(), "the prompt line above the animation was overwritten"
    used = [i for i, row in enumerate(rec.final_area) if row.strip()]
    assert used[-1] < AREA_ROWS + 1, "flat art printed below the animation area"
    assert rec.screen.row - rec.area_top > used[-1], "cursor left above the end of the art"
    assert rec.screen.cursor_visible, "cursor still hidden after Ctrl-C"


def assert_animated(run, distinct=2):
    rec = run.recording(until=run.t_sigint)
    drawn = rec.drawn_frames()
    assert len(set(drawn)) >= distinct, f"frames drawn: {drawn}"


# ------------------------------------------------- one long piped run

def test_animation_keeps_running_until_ctrl_c(hello_run):
    hello_run.check()
    assert hello_run.alive_before_sigint


def test_cursor_is_hidden_while_frames_are_drawn(hello_run):
    rec = hello_run.recording(until=hello_run.t_sigint)
    states = rec.matched_states()
    assert len(states) >= 2, f"frames drawn: {[f for f, _ in states]}"
    assert HIDE_CURSOR in hello_run.output()
    shown = [f for f, visible in states[:-1] if visible]
    assert not shown, f"cursor visible while drawing frames {shown}"


def test_screen_shows_wave_frames_and_the_wave_moves(hello_run):
    # Over more than one period nearly every frame of the cycle appears.
    rec = hello_run.recording(until=hello_run.t_sigint)
    drawn = rec.drawn_frames()
    assert len(set(drawn)) >= ascii_art.PERIOD_FRAMES // 2, f"frames drawn: {drawn}"


def test_frames_are_drawn_at_about_fps(hello_run):
    rec = hello_run.recording(until=hello_run.t_sigint)
    frames = len(rec.drawn_frames())
    elapsed = hello_run.t_sigint - hello_run.t_first_frame
    rate = (frames - 1) / elapsed
    fps = ascii_art.FPS
    assert 0.5 * fps <= rate <= 1.5 * fps, f"{frames} frames in {elapsed:.2f}s = {rate:.1f}/s"


def test_piped_frames_arrive_continuously(hello_run):
    # Each half second brings new frames down the pipe, not one burst later.
    hello_run.check()
    t0, step = hello_run.t_first_frame, 0.5
    counts = []
    t = t0
    while t + step <= hello_run.t_sigint:
        t += step
        counts.append(len(hello_run.recording(until=t).drawn_frames()))
    assert len(counts) >= 4
    assert all(b > a for a, b in zip(counts, counts[1:])), f"frames seen per {step}s: {counts}"


def test_each_frame_is_drawn_over_the_previous_one(hello_run):
    rec = hello_run.recording(until=hello_run.t_sigint)
    drawn = rec.drawn_frames()
    assert len(drawn) >= 10, f"frames drawn: {drawn}"
    assert rec.tallest_area() <= AREA_ROWS + 1, (
        f"output reached {rec.tallest_area()} rows below the prompt: frames are stacked")
    assert rec.screen.upward_moves >= len(drawn) - 1, "cursor not moved back up between frames"


def test_whole_screen_is_never_cleared(hello_run):
    rec = hello_run.recording()
    assert not rec.screen.whole_screen_cleared
    assert rec.header_always_intact(), "the prompt line above the animation was overwritten"


def test_ctrl_c_during_animation_exits_with_status_0(hello_run):
    hello_run.check()
    assert hello_run.returncode == 0


def test_ctrl_c_during_animation_prints_no_traceback(hello_run):
    hello_run.check()
    assert "Traceback" not in hello_run.stderr
    assert "KeyboardInterrupt" not in hello_run.stderr


def test_ctrl_c_replaces_the_animation_with_the_flat_art(hello_run):
    assert_left_flat_art(hello_run)


def test_ctrl_c_shows_the_cursor_again(hello_run):
    rec = hello_run.recording()
    assert rec.screen.cursor_visible
    out = hello_run.output()
    assert out.rfind(SHOW_CURSOR) > out.rfind(HIDE_CURSOR) >= 0


# ------------------------------------------------------- other runs

@pytest.fixture(scope="module")
def shebang_run():
    return run_animation(["hi"], argv=[str(SCRIPT)], seconds=0.4)


def test_script_started_directly_animates_until_ctrl_c(shebang_run):
    assert_animated(shebang_run)
    assert shebang_run.returncode == 0
    assert "Traceback" not in shebang_run.stderr
    assert_left_flat_art(shebang_run)


@pytest.fixture(scope="module")
def immediate_ctrl_c_run():
    # Lowercase, digits, an inner space and padding; Ctrl-C right after frame 1.
    return run_animation(["  Wave 42  "], seconds=0.0)


def test_ctrl_c_right_after_the_first_frame_leaves_the_flat_art(immediate_ctrl_c_run):
    immediate_ctrl_c_run.check()
    assert immediate_ctrl_c_run.returncode == 0
    assert "Traceback" not in immediate_ctrl_c_run.stderr
    assert_left_flat_art(immediate_ctrl_c_run)


@pytest.fixture(scope="module")
def file_run():
    return run_animation(["hello"], mode="file", seconds=0.6)


def test_animation_runs_when_stdout_is_redirected_to_a_file(file_run):
    assert_animated(file_run)
    rec = file_run.recording(until=file_run.t_sigint)
    assert rec.tallest_area() <= AREA_ROWS + 1, "frames are stacked"
    assert HIDE_CURSOR in file_run.output()
    assert file_run.returncode == 0
    assert "Traceback" not in file_run.stderr
    assert_left_flat_art(file_run)


@pytest.fixture(scope="module")
def tty_run():
    return run_animation(["hello"], mode="pty", seconds=1.0)


def test_terminal_shows_the_same_animation_as_a_pipe(tty_run, hello_run):
    assert_animated(tty_run)
    assert tty_run.returncode == 0
    assert "Traceback" not in tty_run.output()
    assert_left_flat_art(tty_run)
    on_tty = set(ESCAPE.findall(tty_run.output(until=tty_run.t_sigint)))
    on_pipe = set(ESCAPE.findall(hello_run.output(until=hello_run.t_sigint)))
    assert on_tty == on_pipe, f"terminal: {sorted(on_tty)}, pipe: {sorted(on_pipe)}"


# ------------------------------------------------- unexpected errors

def test_cursor_is_shown_again_when_the_animation_fails():
    # tests/harness_failing_stdout.py runs main() with a stdout whose writes
    # fail once, after the cursor was hidden and a few frames were written.
    result = subprocess.run(
        [sys.executable, str(HARNESS), "hello"],
        capture_output=True, text=True, timeout=WAIT)
    assert "exploded=True" in result.stderr, (
        f"the animation never hid the cursor and drew frames:\n{result.stderr[-2000:]}")
    assert "kept-animating" not in result.stderr, "animation went on after the error"
    screen = Screen()
    screen.feed(result.stdout)
    assert result.stdout.rfind(SHOW_CURSOR) > result.stdout.rfind(HIDE_CURSOR) >= 0
    assert screen.cursor_visible, "cursor left hidden after the animation failed"
