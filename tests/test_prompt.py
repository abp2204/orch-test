"""The prompt before the animation behaves exactly as it did before."""

import contextlib
import io
import os
import signal
import subprocess
import sys
from unittest import mock

import pytest

import ascii_art
from support import PROMPT, SCRIPT, WAIT, normalise, posix_only, run_animation, run_script


def run_main(stdin_text):
    """main() in-process, for input that never reaches the animation."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch("sys.stdin", io.StringIO(stdin_text)), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        status = ascii_art.main()
    return status, out.getvalue(), err.getvalue()


# --------------------------------------------------- unsupported input

def test_unsupported_characters_are_reported_on_stderr_and_prompt_again():
    status, out, err = run_main("hi!\n")  # then EOF at the second prompt
    assert err == "Unsupported character(s): '!'\n"
    assert out == PROMPT + PROMPT + "\n"
    assert status == 0


@pytest.fixture(scope="module")
def corrected_run():
    if os.name != "posix":
        pytest.skip("needs POSIX signals")
    return run_animation(["a!b", "ab"], seconds=0.2)


def test_word_typed_after_unsupported_characters_is_animated(corrected_run):
    corrected_run.check()
    assert corrected_run.stderr == "Unsupported character(s): '!'\n"
    assert corrected_run.recording(until=corrected_run.t_sigint).drawn_frames()
    assert corrected_run.returncode == 0
    final = corrected_run.recording().final_area
    assert normalise(final) == tuple(l.rstrip() for l in ascii_art.render("ab").split("\n"))


# -------------------------------------------------------- empty and EOF

@pytest.mark.parametrize("blank", ["\n", "   \t \n"])
def test_empty_input_exits_with_status_0(blank):
    status, out, err = run_main(blank)
    assert (status, out, err) == (0, PROMPT, "")


def test_eof_exits_with_status_0():
    status, out, err = run_main("")
    assert (status, out, err) == (0, PROMPT + "\n", "")


@pytest.mark.parametrize("stdin_text, stdout, stderr", [
    ("\n", PROMPT, ""),
    ("", PROMPT + "\n", ""),
    ("hi!\n", PROMPT + PROMPT + "\n", "Unsupported character(s): '!'\n"),
])
def test_script_ends_at_the_prompt_with_status_0_and_no_traceback(stdin_text, stdout, stderr):
    result = run_script(stdin_text)
    assert result.returncode == 0
    assert result.stdout == stdout  # nothing animated, no escape sequences
    assert result.stderr == stderr


# --------------------------------------------------------------- Ctrl-C

def test_ctrl_c_at_the_prompt_returns_130():
    out = io.StringIO()
    with mock.patch("builtins.input", side_effect=KeyboardInterrupt), \
            contextlib.redirect_stdout(out):
        status = ascii_art.main()
    assert status == 130
    assert out.getvalue() == "\n"


@posix_only
def test_ctrl_c_at_the_prompt_exits_with_130_and_no_traceback():
    proc = subprocess.Popen([sys.executable, str(SCRIPT)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        # Once the prompt is out the script is blocked reading the word.
        assert proc.stdout.read(len(PROMPT)) == PROMPT.encode()
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=WAIT)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
    assert proc.returncode == 130
    assert out == b"\n"
    assert b"Traceback" not in err
