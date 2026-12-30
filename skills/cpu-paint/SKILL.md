---
name: cpu-paint
description: Generate an image file locally on the CPU from a text prompt. Use when the user asks for a generated picture, photo, illustration or placeholder image and has no image API set up. Not for charts, diagrams, icons or UI, which are better written as SVG or HTML.
---

Run the bundled command (Linux x86-64, Python 3.10+):

    PYTHONPATH="${CLAUDE_PLUGIN_ROOT}/src" python3 -m cpu_paint models
    PYTHONPATH="${CLAUDE_PLUGIN_ROOT}/src" python3 -m cpu_paint make "PROMPT" -o out.png

1. If the model is not installed, tell the user the download size shown by `models` and ask before you run `setup --model NAME`.
2. Write the prompt in English: subject, setting, light, style. Quote it for the shell.
3. Start with `fast`. Use `balanced` for more detail (about 2 minutes). Use `quality` only if the user accepts a wait of several minutes, and run it in the background.
4. Look at the image before you report it. Try another `--seed` once or twice if it is clearly wrong, then say what is wrong.
5. Tell the user the file path and that the image is AI-generated.

`--size 768x512` sets the size, `--ref photo.png` edits an image (`quality` only), `--force` replaces a file.
Do not make images that pass as real photos of real people or real events.
