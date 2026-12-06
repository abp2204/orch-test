"""The script file itself, its wave constants, and render() staying as it was."""

import ast
import io
import os
import string
import sys

import pytest

import ascii_art
from ascii_art import UnsupportedCharacterError, render
from support import SCRIPT, posix_only

SUPPORTED = string.ascii_uppercase + string.digits + " "


# --------------------------------------------------------------- the script

def test_script_is_at_the_repo_root_with_a_python3_shebang():
    assert SCRIPT.is_file()
    with open(SCRIPT, encoding="utf-8") as f:
        assert f.readline() == "#!/usr/bin/env python3\n"


@posix_only
def test_script_is_executable():
    assert os.access(SCRIPT, os.X_OK)


def test_script_imports_only_the_standard_library():
    if not hasattr(sys, "stdlib_module_names"):
        pytest.skip("sys.stdlib_module_names needs Python 3.10+")
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import"
            modules.add(node.module.split(".")[0])
    assert modules <= set(sys.stdlib_module_names), modules - set(sys.stdlib_module_names)


# ---------------------------------------------------------------- constants

@pytest.mark.parametrize("name, value", [
    ("AMPLITUDE", 2),
    ("FPS", 12),
    ("PERIOD_FRAMES", 18),
    ("WAVELENGTH", 16),
])
def test_module_exposes_wave_constant(name, value):
    actual = getattr(ascii_art, name)
    assert type(actual) is int
    assert actual == value


# ------------------------------------------------------------------ render

def test_render_still_draws_the_same_five_lines_of_flat_art():
    assert render("HI") == (
        "#   #  ###\n"
        "#   #   # \n"
        "#####   # \n"
        "#   #   # \n"
        "#   #  ###"
    )
    assert render("HELLO 42") == (
        "#   #  #####  #      #       ###        #   #   ### \n"
        "#   #  #      #      #      #   #       #   #  #   #\n"
        "#####  ####   #      #      #   #       #####     # \n"
        "#   #  #      #      #      #   #           #    #  \n"
        "#   #  #####  #####  #####   ###            #  #####"
    )


@pytest.mark.parametrize("word", ["HELLO", "a", "Hello World 2026", SUPPORTED])
def test_render_returns_five_equal_width_lines(word):
    lines = render(word).split("\n")
    assert len(lines) == 5
    assert len({len(line) for line in lines}) == 1


def test_render_draws_lowercase_as_uppercase():
    assert render("hello") == render("HELLO")
    assert render(string.ascii_lowercase) == render(string.ascii_uppercase)


def test_render_strips_surrounding_whitespace():
    assert render("  hi \t\n") == render("HI")


def test_render_rejects_unsupported_characters_by_name():
    with pytest.raises(UnsupportedCharacterError) as info:
        render("a?b!c?")
    assert info.value.chars == ["?", "!"]
    assert str(info.value) == "Unsupported character(s): '?', '!'"
    assert isinstance(info.value, ValueError)


class _NoStdin(io.TextIOBase):
    def read(self, *args):
        raise AssertionError("read from stdin")

    readline = read


def test_render_is_pure(capfd, monkeypatch):
    monkeypatch.setattr(sys, "stdin", _NoStdin())
    first = render("Hello 42")
    assert render("Hello 42") == first
    assert capfd.readouterr() == ("", "")
