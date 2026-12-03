# Word-to-ASCII-Art Terminal Command

## Context

This repo is a test project for the orch engine. The task is a small terminal command that asks the user for a word and prints it as large ASCII art.

Decisions made in the interview:

- **Language:** Python 3, standard library only, with no third-party dependencies.
- **Font:** a built-in font defined by hand in the script, not pyfiglet. Every glyph is 5 rows tall and drawn with `#` characters, like this:

  ```
   #   #  ###
   #   #   #
   #####   #
   #   #   #
   #   #  ###
  ```

- **Character set:** A–Z, 0–9 and space. Lowercase input is shown as uppercase.
- **Flow:** it prompts once, renders the word and exits. Invalid input gets a new prompt.
- **Invocation:** an executable script at the repo root, `ascii_art.py`, with no install step.
- **Tests:** standard-library `unittest`, in `test_ascii_art.py`.

## Acceptance criteria

- `ascii_art.py` exists at the repo root, starts with a `#!/usr/bin/env python3` shebang and has the executable bit set.
- `./ascii_art.py` and `python3 ascii_art.py` both start the command.
- The script imports nothing outside the Python 3 standard library.
- When run, the command prints a prompt (e.g. `Enter a word: `) and reads one line from stdin.
- For valid input it prints the word as ASCII art to stdout and exits with status 0.
- The script has a pure `render(word: str) -> str` function that returns the art as a string, kept separate from the prompting and I/O code so it can be tested on its own.
- The built-in font has a glyph for every character A–Z, 0–9 and space.
- Every glyph is exactly 5 rows tall, and all rows of a glyph have the same width.
- The art for any valid word is exactly 5 lines.
- Neighbouring glyphs are separated by at least one blank column, so letters never touch.
- Lowercase letters render the same as uppercase (`render("hi") == render("HI")`).
- Leading and trailing whitespace is stripped before validation and rendering.
- If the input contains any character outside A–Z, a–z, 0–9 and space, the command prints an error to stderr that names the bad character(s) (e.g. `Unsupported character(s): '!'`) and prompts again. It does not crash.
- Empty input (after stripping), Ctrl-C and Ctrl-D (EOF) each make the command exit cleanly with no Python traceback.
- `test_ascii_art.py` exists at the repo root and uses only `unittest`.
- `python3 -m unittest` run from the repo root passes, and the tests cover at least:
  - every supported character has a glyph, and each glyph is 5 rows of equal width;
  - `render` output is 5 lines for a sample word;
  - lowercase and uppercase input render the same;
  - glyphs are separated by a blank column;
  - unsupported characters are rejected and reported by name.

## Out of scope

- Third-party packages, including pyfiglet, and any packaging (`pyproject.toml`, pip install, console entry points).
- Multiple fonts, font selection, colours or ANSI styling.
- Punctuation and other symbols beyond A–Z, 0–9 and space.
- Passing the word as a command-line argument or through flags.
- Looping to render more than one word per run.
- Wrapping or scaling output to fit the terminal width.
- Writing output to a file.
