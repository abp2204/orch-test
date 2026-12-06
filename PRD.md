# Animated Wave for the ASCII-Art Command

## Context

`ascii_art.py` already exists at the repo root. It asks for a word, prints it once in a hand-drawn 5-row `#` font (A–Z, 0–9, space) and exits. A pure `render(word) -> str` function builds the flat art, separate from the prompt loop in `main()`.

This task animates that art. Once a valid word is entered, the art ripples in a wave and keeps going until the user presses Ctrl-C.

Decisions made in the interview:

- **Animation style:** a column ripple. Each character column of the flat art moves up or down on its own, following a sine wave that travels across the word. The wave passes through the letters smoothly, and the letters bend while it does.
- **Ending:** the wave loops until Ctrl-C. Ctrl-C replaces the animation with the plain flat word, which stays on screen.
- **When it animates:** on every run, including when stdout is piped or redirected. There is no flag to switch it off.
- **Size and speed (medium):** amplitude 2 rows, so the animation area is 9 rows tall. About 12 frames per second, one wave cycle about every 1.5 s (18 frames), and a wavelength of about 16 columns.
- **Drawing:** standard library only. Frames are redrawn in place with ANSI escape sequences. There is no `curses` and no full-screen mode.
- **Ctrl-C exit status:** Ctrl-C during the animation is now the normal way a successful run ends, so it exits with status 0. Ctrl-C at the prompt, before any word is entered, still exits with 130, as it does today.

The current behaviour is that the script prints once and exits after a valid word. That changes: after a valid word, the script exits only on Ctrl-C.

## Acceptance criteria

- `ascii_art.py` is still an executable, stdlib-only script at the repo root. `./ascii_art.py` and `python3 ascii_art.py` both start it.
- `render(word)` keeps its current behaviour and stays pure: 5 lines of flat art, lowercase drawn as uppercase, surrounding whitespace stripped, and unsupported characters rejected by name.
- The module exposes these constants: `AMPLITUDE = 2`, `FPS = 12`, `PERIOD_FRAMES = 18` and `WAVELENGTH = 16`, the last measured in columns.
- The script has a pure function `wave_frame(word: str, frame: int) -> str`. It does no I/O and returns one animation frame as text.
- `wave_frame` returns exactly `5 + 2 * AMPLITUDE` (9) lines for any valid word.
- Every line of a `wave_frame` result is as wide as the lines of `render(word)`.
- In every frame, each column holds the same 5 characters as that column of `render(word)`, in the same top-to-bottom order, shifted as a block by an offset between −`AMPLITUDE` and +`AMPLITUDE` rows. All other cells in that column are spaces.
- Neighbouring columns in the same frame differ in vertical offset by at most 1 row, so the wave is smooth.
- Within a single frame, a word wide enough to span half a wavelength (for example `"HELLO"`) has columns at different offsets. Not every column sits at the same height.
- The wave moves: for a given word, consecutive frames are not all identical, and a column's offset changes over the course of one period.
- The animation is periodic: `wave_frame(word, f) == wave_frame(word, f + PERIOD_FRAMES)` for every `f`.
- Across one full period, the offsets reach both −`AMPLITUDE` and +`AMPLITUDE`.
- `wave_frame` rejects unsupported characters the same way `render` does.
- After a valid word is entered, the command hides the cursor and draws frames continuously at about `FPS` frames per second. It does not exit on its own.
- Each new frame is drawn over the previous one: ANSI escape sequences move the cursor back to the top of the 9-row animation area. Frames are not printed below each other, and the whole screen is not cleared.
- The animation runs when stdout is not a terminal (piped or redirected) as well, writing the same frames and escape sequences.
- Pressing Ctrl-C (SIGINT) during the animation stops it. The animation area is replaced so that the flat 5-line art from `render(word)` is the last thing printed, the cursor is shown again, no Python traceback appears, and the process exits with status 0.
- The cursor is made visible again whenever the animation stops, including when it stops because of an unexpected error.
- Prompt behaviour before the animation is unchanged:
  - Unsupported characters print `Unsupported character(s): ...` to stderr and prompt again.
  - Empty input and Ctrl-D (EOF) exit with status 0.
  - Ctrl-C at the prompt exits with status 130.
  - None of these prints a traceback.

## Out of scope

- Other animation styles, such as letter-by-letter reveal, scrolling marquee, column wipe or whole-letter bobbing.
- Stopping on a key press other than Ctrl-C, or stopping after a fixed duration.
- Flags, arguments or environment variables to turn the animation off or tune its size and speed.
- Detecting whether stdout is a terminal and changing behaviour based on it.
- Colours or ANSI styling beyond cursor movement, line clearing and cursor hide/show.
- `curses`, the alternate screen buffer or full-screen redraws.
- Handling terminal resizes, or wrapping or scaling words wider than the terminal.
- Native Windows console support beyond what ANSI escape sequences already give.
- Third-party packages and packaging. Python 3 standard library only, as before.
- Changes to the font, the character set or the prompt text.
