"""Tests for ascii_art.py. Run from the repo root with: python3 -m unittest"""

import ast
import contextlib
import io
import os
import signal
import string
import subprocess
import sys
import unittest
from unittest import mock

import ascii_art
from ascii_art import FONT, UnsupportedCharacterError, render

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ascii_art.py")
SUPPORTED = string.ascii_uppercase + string.digits + " "


class FontTest(unittest.TestCase):
    def test_every_supported_character_has_a_glyph(self):
        for ch in SUPPORTED:
            with self.subTest(ch=ch):
                self.assertIn(ch, FONT)

    def test_font_has_no_extra_characters(self):
        self.assertEqual(set(FONT), set(SUPPORTED))

    def test_each_glyph_is_five_rows_of_equal_width(self):
        for ch, rows in FONT.items():
            with self.subTest(ch=ch):
                self.assertEqual(len(rows), 5)
                widths = {len(row) for row in rows}
                self.assertEqual(len(widths), 1, f"uneven row widths {widths}")
                self.assertGreater(widths.pop(), 0)

    def test_glyphs_are_drawn_with_hash_and_space_only(self):
        for ch, rows in FONT.items():
            with self.subTest(ch=ch):
                self.assertLessEqual(set("".join(rows)), {"#", " "})

    def test_space_glyph_is_blank(self):
        self.assertEqual(set("".join(FONT[" "])), {" "})

    def test_visible_glyphs_have_ink_in_their_outer_columns(self):
        # No built-in padding, so the gap between letters comes only from render().
        for ch, rows in FONT.items():
            if ch == " ":
                continue
            with self.subTest(ch=ch):
                self.assertTrue(any(row[0] == "#" for row in rows), "blank left column")
                self.assertTrue(any(row[-1] == "#" for row in rows), "blank right column")

    def test_glyphs_are_distinct(self):
        seen = {}
        for ch, rows in FONT.items():
            with self.subTest(ch=ch):
                self.assertNotIn(rows, seen, f"same glyph as {seen.get(rows)!r}")
                seen[rows] = ch


class RenderTest(unittest.TestCase):
    def test_output_is_five_lines(self):
        for word in ["HELLO", "a", "Hello World 2026", SUPPORTED]:
            with self.subTest(word=word):
                self.assertEqual(len(render(word).split("\n")), 5)

    def test_lines_have_equal_width(self):
        lines = render("Hello World 2026").split("\n")
        self.assertEqual(len({len(line) for line in lines}), 1)

    def test_single_character_is_its_glyph(self):
        for ch in SUPPORTED.strip():
            with self.subTest(ch=ch):
                self.assertEqual(render(ch), "\n".join(FONT[ch]))

    def test_lowercase_renders_same_as_uppercase(self):
        self.assertEqual(render("hi"), render("HI"))
        self.assertEqual(render(string.ascii_lowercase), render(string.ascii_uppercase))
        self.assertEqual(render("MiXeD 42"), render("MIXED 42"))

    def test_neighbouring_glyphs_are_separated_by_a_blank_column(self):
        for left in SUPPORTED.strip():
            for right in SUPPORTED.strip():
                lines = render(left + right).split("\n")
                gap_col = len(FONT[left][0])
                with self.subTest(pair=left + right):
                    for row, line in enumerate(lines):
                        self.assertTrue(line.startswith(FONT[left][row]))
                        self.assertTrue(line.endswith(FONT[right][row]))
                        self.assertEqual(line[gap_col], " ")

    def test_hi_matches_prd_example(self):
        self.assertEqual(
            render("HI"),
            "#   #  ###\n"
            "#   #   # \n"
            "#####   # \n"
            "#   #   # \n"
            "#   #  ###",
        )

    def test_space_renders_as_a_blank_gap_wider_than_the_letter_gap(self):
        wa, wb = len(FONT["A"][0]), len(FONT["B"][0])
        letter_gap = len(render("AB").split("\n")[0]) - wa - wb
        for line in render("A B").split("\n"):
            gap = line[wa:len(line) - wb]
            self.assertEqual(gap.strip(), "")
            self.assertGreater(len(gap), letter_gap)

    def test_surrounding_whitespace_is_stripped(self):
        self.assertEqual(render("  hi \t\n"), render("HI"))

    def test_unsupported_character_is_rejected_by_name(self):
        with self.assertRaises(UnsupportedCharacterError) as cm:
            render("hi!")
        self.assertEqual(cm.exception.chars, ["!"])
        self.assertEqual(str(cm.exception), "Unsupported character(s): '!'")

    def test_each_unsupported_character_is_reported_once_in_order(self):
        with self.assertRaises(UnsupportedCharacterError) as cm:
            render("a?b!c?")
        self.assertEqual(cm.exception.chars, ["?", "!"])
        self.assertEqual(str(cm.exception), "Unsupported character(s): '?', '!'")

    def test_unsupported_character_error_is_a_value_error(self):
        self.assertRaises(ValueError, render, "#")

    def test_inner_whitespace_other_than_space_is_rejected(self):
        with self.assertRaises(UnsupportedCharacterError) as cm:
            render("a\tb")
        self.assertEqual(cm.exception.chars, ["\t"])

    def test_non_ascii_letters_are_rejected_even_if_they_uppercase_to_ascii(self):
        # "ß".upper() == "SS", "ı".upper() == "I", "ſ".upper() == "S"
        for ch in ["ß", "ı", "ſ", "é", "K", "١"]:
            with self.subTest(ch=ch):
                with self.assertRaises(UnsupportedCharacterError) as cm:
                    render("a" + ch)
                self.assertEqual(cm.exception.chars, [ch])


class MainTest(unittest.TestCase):
    """Drives main() through the real input() with fake stdin/stdout/stderr."""

    def run_main(self, stdin_text):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin_text)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = ascii_art.main()
        return status, out.getvalue(), err.getvalue()

    def test_valid_word_prints_prompt_then_art(self):
        status, out, err = self.run_main("hi\n")
        self.assertEqual(status, 0)
        self.assertEqual(out, "Enter a word: " + render("HI") + "\n")
        self.assertEqual(err, "")

    def test_input_is_stripped_before_rendering(self):
        status, out, _ = self.run_main("   hi  \n")
        self.assertEqual(status, 0)
        self.assertEqual(out, "Enter a word: " + render("HI") + "\n")

    def test_invalid_input_is_reported_and_prompts_again(self):
        status, out, err = self.run_main("hi!\nhi\n")
        self.assertEqual(status, 0)
        self.assertEqual(err, "Unsupported character(s): '!'\n")
        self.assertEqual(out, "Enter a word: Enter a word: " + render("HI") + "\n")

    def test_empty_input_exits_cleanly(self):
        for blank in ["\n", "   \t \n"]:
            with self.subTest(stdin=blank):
                status, out, err = self.run_main(blank)
                self.assertEqual(status, 0)
                self.assertEqual(out, "Enter a word: ")
                self.assertEqual(err, "")

    def test_eof_exits_cleanly(self):
        status, out, err = self.run_main("")
        self.assertEqual(status, 0)
        self.assertEqual(out, "Enter a word: \n")
        self.assertEqual(err, "")

    def test_eof_after_invalid_input_exits_cleanly(self):
        status, out, err = self.run_main("hi!\n")
        self.assertEqual(status, 0)
        self.assertIn("'!'", err)
        self.assertEqual(out, "Enter a word: Enter a word: \n")

    def test_ctrl_c_exits_cleanly(self):
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(out):
            status = ascii_art.main()
        self.assertEqual(status, 130)
        self.assertEqual(out.getvalue(), "\n")


class ScriptTest(unittest.TestCase):
    """Checks the file itself and runs it as a real process."""

    def run_script(self, argv, stdin_text):
        return subprocess.run(argv, input=stdin_text, capture_output=True,
                              text=True, timeout=10)

    def test_starts_with_python3_shebang(self):
        with open(SCRIPT, encoding="utf-8") as f:
            self.assertEqual(f.readline(), "#!/usr/bin/env python3\n")

    @unittest.skipUnless(os.name == "posix", "executable bit is POSIX-only")
    def test_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))

    def test_imports_only_standard_library(self):
        if not hasattr(sys, "stdlib_module_names"):
            self.skipTest("sys.stdlib_module_names needs Python 3.10+")
        with open(SCRIPT, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative import")
                modules.add(node.module.split(".")[0])
        self.assertLessEqual(modules, set(sys.stdlib_module_names))

    def test_runs_with_python3(self):
        result = self.run_script([sys.executable, SCRIPT], "hi\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "Enter a word: " + render("HI") + "\n")
        self.assertEqual(result.stderr, "")

    @unittest.skipUnless(os.name == "posix", "shebang execution is POSIX-only")
    def test_runs_directly_via_shebang(self):
        result = self.run_script([SCRIPT], "hi\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "Enter a word: " + render("HI") + "\n")

    def test_invalid_then_valid_input(self):
        result = self.run_script([sys.executable, SCRIPT], "a!b\nab\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "Unsupported character(s): '!'\n")
        self.assertTrue(result.stdout.endswith(render("AB") + "\n"))

    def test_empty_input_and_eof_exit_without_traceback(self):
        for stdin_text in ["\n", ""]:
            with self.subTest(stdin=stdin_text):
                result = self.run_script([sys.executable, SCRIPT], stdin_text)
                self.assertEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(os.name == "posix", "SIGINT delivery is POSIX-only")
    def test_ctrl_c_exits_without_traceback(self):
        proc = subprocess.Popen([sys.executable, SCRIPT], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            # Wait until the prompt is printed, i.e. the script is blocked in input().
            self.assertEqual(proc.stdout.read(len("Enter a word: ")), b"Enter a word: ")
            proc.send_signal(signal.SIGINT)
            _, err = proc.communicate(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        self.assertEqual(proc.returncode, 130)
        self.assertNotIn(b"Traceback", err)


if __name__ == "__main__":
    unittest.main()
