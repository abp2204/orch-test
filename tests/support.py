"""Shared helpers: frame geometry, replaying animation output, running the script."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import ascii_art
from ansi_screen import Screen

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "ascii_art.py"
PROMPT = "Enter a word: "
HEIGHT = 5
WAIT = 10.0  # seconds to wait for the script to reach a state before giving up
MAX_OUTPUT = 2_000_000  # far more than a few seconds of animation should write
ANIMATION_SECONDS = 2.5  # longer than one wave period (PERIOD_FRAMES / FPS = 1.5 s)

posix_only = pytest.mark.skipif(os.name != "posix", reason="needs POSIX signals and ptys")


# --------------------------------------------------------------- geometry

def column_offsets(word: str, frame_text: str) -> list[int | None]:
    """Vertical offset of each column of `frame_text` relative to the flat art.

    Column c of a frame must be column c of render(word), shifted as a block
    by some offset in -AMPLITUDE..AMPLITUDE rows, with spaces everywhere else
    (positive offsets are further down). Returns that offset per column, or
    None for an all-blank column, whose offset cannot be seen. Fails the test
    if a column does not have that shape.
    """
    amp = ascii_art.AMPLITUDE
    flat = ascii_art.render(word).split("\n")
    rows = frame_text.split("\n")
    assert len(rows) == HEIGHT + 2 * amp, f"frame has {len(rows)} lines"
    width = len(flat[0])
    assert all(len(r) == width for r in rows), "frame lines differ in width from render()"
    offsets: list[int | None] = []
    for c in range(width):
        pattern = "".join(line[c] for line in flat)
        column = "".join(row[c] for row in rows)
        shapes = [off for off in range(-amp, amp + 1)
                  if column == " " * (amp + off) + pattern + " " * (amp - off)]
        assert shapes, (
            f"column {c} is {column!r}: expected render column {pattern!r} "
            f"shifted by -{amp}..{amp} rows with spaces around it")
        offsets.append(shapes[0] if pattern.strip() else None)
    return offsets


def normalise(rows) -> tuple[str, ...]:
    """Rows with trailing spaces and leading/trailing blank rows removed."""
    rows = [r.rstrip() for r in rows]
    while rows and not rows[-1]:
        rows.pop()
    while rows and not rows[0]:
        rows.pop(0)
    return tuple(rows)


# --------------------------------------------------------- output analysis

class Recording:
    """Animation output replayed on a `Screen`.

    `before` is everything up to and including the line where the word was
    typed (with the terminal's echo of the typed input); `after` is the rest.
    The animation area is everything below the header (the rows `before`
    left on screen).
    """

    def __init__(self, word: str, before: str, after: str) -> None:
        self.word = word
        self.screen = Screen()
        self.screen.feed(before)
        self.header = self.screen.text()
        self.area_top = self.screen.row
        self.screen.snapshots.clear()
        self.screen.upward_moves = 0
        self.screen.feed(after)
        self.states = self.screen.snapshots + [self.screen.snapshot()]
        self._frames = {}
        for f in range(ascii_art.PERIOD_FRAMES):
            self._frames.setdefault(normalise(ascii_art.wave_frame(word, f).split("\n")), f)

    def area(self, text: tuple[str, ...]) -> tuple[str, ...]:
        return text[self.area_top:]

    def matched_states(self) -> list[tuple[int, bool]]:
        """(frame index, cursor visible) for every captured screen state whose
        animation area shows exactly one wave_frame(word, f), consecutive
        repeats of the same frame collapsed into one."""
        out: list[tuple[int, bool]] = []
        for text, visible in self.states:
            f = self._frames.get(normalise(self.area(text)))
            if f is not None and (not out or out[-1][0] != f):
                out.append((f, visible))
        return out

    def drawn_frames(self) -> list[int]:
        return [f for f, _ in self.matched_states()]

    def header_always_intact(self) -> bool:
        return all(text[:self.area_top] == self.header for text, _ in self.states)

    def tallest_area(self) -> int:
        """Most rows below the header that ever held visible characters."""
        tallest = 0
        for text, _ in self.states:
            area = self.area(text)
            used = [i for i, row in enumerate(area) if row.strip()]
            if used:
                tallest = max(tallest, used[-1] + 1)
        return tallest

    @property
    def final_area(self) -> tuple[str, ...]:
        return self.area(self.screen.text())


def split_typed_input(output: str, inputs: list[str], echoed: bool) -> tuple[str, str]:
    """Split output into (up to the line of the last typed input, rest).

    With `echoed` False (stdout is a pipe or file, so no terminal echoes what
    was typed) the typed text and newline are inserted after each prompt, as
    a terminal would have shown them.
    """
    if echoed:
        idx = output.rfind(PROMPT)
        assert idx != -1, f"prompt not found in output {output[:300]!r}"
        echo = inputs[-1] + "\r\n"
        end = output.find(echo, idx)
        assert end != -1, f"echo of {inputs[-1]!r} not found in output {output[:300]!r}"
        end += len(echo)
        return output[:end], output[end:]
    before, pos = [], 0
    for typed in inputs:
        idx = output.find(PROMPT, pos)
        assert idx != -1, f"prompt for {typed!r} not found in output {output[:300]!r}"
        end = idx + len(PROMPT)
        before += [output[pos:end], typed + "\n"]
        pos = end
    return "".join(before), output[pos:]


# ------------------------------------------------------------- the process

@dataclass
class Run:
    """One run of the script: words typed, frames awaited, then SIGINT."""

    word: str
    inputs: list[str]
    mode: str
    chunks: list[tuple[float, bytes]] = field(default_factory=list)
    stderr: str = ""
    returncode: int | None = None
    alive_before_sigint: bool = False
    t_first_frame: float = 0.0
    t_sigint: float = 0.0
    error: str | None = None

    def check(self) -> None:
        if self.error:
            pytest.fail(self.error, pytrace=False)

    def output(self, until: float | None = None) -> str:
        data = b"".join(d for t, d in self.chunks if until is None or t <= until)
        return data.decode("utf-8", errors="replace")

    def recording(self, until: float | None = None) -> Recording:
        self.check()
        out = self.output(until)
        assert len(out) < MAX_OUTPUT, f"script wrote {len(out)} characters: far too many frames"
        before, after = split_typed_input(out, self.inputs, echoed=self.mode == "pty")
        return Recording(self.word, before, after)


class _Reader(threading.Thread):
    """Collects timestamped output from a file descriptor until EOF."""

    def __init__(self, fd: int, sink: list[tuple[float, bytes]], poll_file: bool = False):
        super().__init__(daemon=True)
        self.fd, self.sink, self.poll_file = fd, sink, poll_file
        self.done = threading.Event()  # only used to stop file polling

    def run(self) -> None:
        while True:
            try:
                data = os.read(self.fd, 65536)
            except OSError:  # EIO from a pty master once the child has gone
                return
            if data:
                self.sink.append((time.monotonic(), data))
            elif not self.poll_file or self.done.is_set():
                return
            else:
                time.sleep(0.01)


def _drawn_frame_count(run: Run, problems: list[str]) -> int:
    try:
        return len(run.recording().drawn_frames())
    except Exception as exc:  # output incomplete so far, or not understood
        problems[:] = [f"{type(exc).__name__}: {exc}"]
        return 0


def run_animation(inputs: list[str], *, seconds: float = 0.0, mode: str = "pipe",
                  argv: list[str] | None = None) -> Run:
    """Start the script, type `inputs` one per prompt, wait for the first
    animation frame, let it run `seconds` longer, then send SIGINT.

    mode: "pipe" (stdout/stderr are pipes), "file" (stdout redirected to a
    file) or "pty" (stdin/stdout/stderr are a pseudo-terminal).
    Problems are stored in Run.error so each test fails with a clear message.
    """
    run = Run(word=inputs[-1], inputs=list(inputs), mode=mode)
    argv = argv or [sys.executable, str(SCRIPT)]
    stderr_chunks: list[tuple[float, bytes]] = []
    readers: list[_Reader] = []
    cleanup: list = []
    proc = None
    try:
        if mode == "pty":
            master, slave = os.openpty()
            cleanup.append(lambda: os.close(master))
            proc = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave,
                                    cwd=REPO, close_fds=True)
            os.close(slave)
            readers.append(_Reader(master, run.chunks))

            def type_line(text: str) -> None:
                os.write(master, (text + "\n").encode())
        else:
            if mode == "file":
                # The script writes through one open file, the test reads
                # through another, so the two never share a file offset.
                fd, path = tempfile.mkstemp(prefix="ascii_art_stdout_")
                os.close(fd)
                cleanup.append(lambda: os.unlink(path))
                stdout_target = open(path, "wb")
                read_fd = os.open(path, os.O_RDONLY)
                cleanup.append(lambda: os.close(read_fd))
            else:
                stdout_target = subprocess.PIPE
            proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=stdout_target,
                                    stderr=subprocess.PIPE, cwd=REPO)
            if mode == "file":
                stdout_target.close()
                readers.append(_Reader(read_fd, run.chunks, poll_file=True))
            else:
                readers.append(_Reader(proc.stdout.fileno(), run.chunks))
            readers.append(_Reader(proc.stderr.fileno(), stderr_chunks))

            def type_line(text: str) -> None:
                proc.stdin.write((text + "\n").encode())
                proc.stdin.flush()
        for r in readers:
            r.start()

        problems: list[str] = []

        def wait_for(what: str, condition) -> None:
            deadline = time.monotonic() + WAIT
            while not condition():
                if proc.poll() is not None:
                    time.sleep(0.1)  # let the readers catch the last output
                    if condition():
                        return
                    why = f"script exited with status {proc.returncode}"
                elif time.monotonic() > deadline:
                    why = f"timed out after {WAIT}s"
                else:
                    time.sleep(0.01)
                    continue
                detail = f" (last problem reading the output: {problems[0]})" if problems else ""
                raise _RunFailed(f"{why} while waiting for {what}{detail}")

        for k, typed in enumerate(inputs):
            wait_for(f"prompt #{k + 1}", lambda: run.output().count(PROMPT) > k)
            if mode == "pty":
                time.sleep(0.05)  # let the child block in its read
            type_line(typed)
        wait_for("the first animation frame", lambda: _drawn_frame_count(run, problems) > 0)
        run.t_first_frame = time.monotonic()
        time.sleep(seconds)
        run.alive_before_sigint = proc.poll() is None
        if not run.alive_before_sigint:
            raise _RunFailed(f"animation stopped on its own (status {proc.returncode})")
        run.t_sigint = time.monotonic()
        proc.send_signal(signal.SIGINT)
        try:
            run.returncode = proc.wait(timeout=WAIT)
        except subprocess.TimeoutExpired:
            raise _RunFailed(f"script still running {WAIT}s after SIGINT") from None
    except _RunFailed as exc:
        run.error = str(exc)
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        for r in readers:
            r.done.set()
            r.join(timeout=5)
        for fn in cleanup:
            fn()
        if proc is not None:
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()
        run.stderr = b"".join(d for _, d in stderr_chunks).decode("utf-8", errors="replace")
        if run.error:
            run.error += (f"\n--- stdout (first 600 chars) ---\n{run.output()[:600]!r}"
                          f"\n--- stderr ---\n{run.stderr[-2000:]}")
    return run


class _RunFailed(Exception):
    pass


def run_script(stdin_text: str, argv: list[str] | None = None) -> subprocess.CompletedProcess:
    """Run the script to completion with all of `stdin_text` available."""
    return subprocess.run(argv or [sys.executable, str(SCRIPT)], input=stdin_text,
                          capture_output=True, text=True, timeout=WAIT, cwd=REPO)
