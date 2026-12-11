#!/usr/bin/env python3
"""Text-only animated Christmas tree for the terminal.

Features:
  * ASCII tree with twinkling, color-cycling lights
  * Flashing star on top
  * Falling snow in the background
  * Blinking "Merry Christmas" banner

Uses only the Python standard library. Press Ctrl+C to stop.

Usage:
  python3 xmas_tree.py [--fps 15] [--duration 0] [--no-color] [--snow 80]
"""

import argparse
import os
import random
import shutil
import sys
import time

RESET = "\033[0m"
COLORS = {
    "red": "\033[91m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "blue": "\033[94m",
    "magenta": "\033[95m",
    "cyan": "\033[96m",
    "white": "\033[97m",
    "dim": "\033[90m",
}
LIGHT_COLORS = ["red", "yellow", "cyan", "magenta", "green", "blue"]

STAR = "★"
SNOW_CHARS = ["*", ".", "`", "'"]


def make_canvas(width, height):
    """Blank canvas of (char, color) tuples."""
    return [[(" ", None) for _ in range(width)] for _ in range(height)]


def draw_snow(canvas, flakes, width, height, color_on):
    for x, y, ch in flakes:
        if 0 <= y < height and 0 <= x < width and canvas[y][x][0] == " ":
            canvas[y][x] = (ch, "dim" if color_on else None)


def build_tree(canvas, cx, top, color_on):
    """Draw the tree body: layered branches + trunk. Returns list of light spots."""
    lights = []
    layers = 6
    layer_h = 2
    for layer in range(layers):
        half = layer + 2
        y = top + layer * layer_h
        if y >= len(canvas) - 1:
            break
        for dy in range(layer_h):
            row = y + dy
            if row >= len(canvas) - 1:
                break
            w = half + dy
            for x in range(cx - w, cx + w + 1):
                if 0 <= x < len(canvas[0]) and canvas[row][x][0] == " ":
                    edge = abs(x - cx) >= w - 1
                    ch = "#" if edge else random.choice(["*", "&", "%"])
                    canvas[row][x] = (ch, "green" if color_on else None)
        # Garland row of lights under each layer
        gy = y + layer_h - 1
        if 0 <= gy < len(canvas) - 1:
            for x in range(cx - half - 1, cx + half + 2, 2):
                if 0 <= x < len(canvas[0]):
                    lights.append((gy, x))

    # Trunk
    trunk_y = top + layers * layer_h
    for dy in range(2):
        row = trunk_y + dy
        if row >= len(canvas) - 1:
            break
        for x in range(cx - 1, cx + 2):
            if 0 <= x < len(canvas[0]):
                canvas[row][x] = ("H" if dy == 0 else "=", "dim" if color_on else None)
    return lights


def draw_star(canvas, cx, y, bright, color_on):
    if 0 <= y < len(canvas) and 0 <= cx < len(canvas[0]):
        ch = STAR if bright else "*"
        col = "yellow" if bright else "dim"
        canvas[y][cx] = (ch, col if color_on else None)
        for dx in (-1, 1):
            x = cx + dx
            if 0 <= x < len(canvas[0]) and canvas[y][x][0] == " ":
                canvas[y][x] = (".", "yellow" if color_on else None)


def draw_banner(canvas, y, text, phase, color_on):
    x0 = (len(canvas[0]) - len(text)) // 2
    for i, ch in enumerate(text):
        x = x0 + i
        if 0 <= x < len(canvas[0]) and y < len(canvas):
            on = (i + phase) % 3 != 0
            if on:
                col = LIGHT_COLORS[(i + phase) % len(LIGHT_COLORS)]
            else:
                col = "dim"
            canvas[y][x] = (ch, col if (color_on and on) else None)


def render(canvas, color_on, out):
    lines = []
    for row in canvas:
        line = []
        cur = None
        for ch, col in row:
            key = col if (color_on and col) else None
            if key != cur:
                line.append(COLORS[key] if (color_on and key) else "")
                cur = key
            line.append(ch)
        line.append(RESET if (color_on and cur) else "")
        lines.append("".join(line))
    out.write("\033[H\033[J" + "\n".join(lines) + "\n")
    out.flush()


def main():
    ap = argparse.ArgumentParser(description="Text-only Christmas tree animation")
    ap.add_argument("--fps", type=float, default=12.0)
    ap.add_argument("--duration", type=float, default=0, help="seconds to run (0 = forever)")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--snow", type=int, default=80, help="number of snowflakes")
    args = ap.parse_args()

    color_on = not args.no_color and sys.stdout.isatty()
    cols, rows = shutil.get_terminal_size((80, 24))
    cols = max(cols, 40)
    rows = max(rows, 16)

    cx = cols // 2
    tree_top = rows - 18
    star_y = tree_top - 2
    banner_y = max(1, star_y - 3)

    flakes = [
        [random.randint(0, cols - 1), random.uniform(0, rows), random.choice(SNOW_CHARS),
         random.uniform(0.3, 1.2)]
        for _ in range(args.snow)
    ]

    text = "MERRY CHRISTMAS"
    out = sys.stdout
    if color_on:
        out.write("\033[?25l")  # hide cursor
    start = time.time()
    frame = 0
    try:
        while True:
            frame += 1
            canvas = make_canvas(cols, rows)

            # snow
            for f in flakes:
                f[1] += f[3]
                if f[1] >= rows:
                    f[1] = 0
                    f[0] = random.randint(0, cols - 1)
            draw_snow(canvas, [(int(f[0]), int(f[1]), f[2]) for f in flakes], cols, rows, color_on)

            lights = build_tree(canvas, cx, tree_top, color_on)
            draw_star(canvas, cx, star_y, frame % 4 < 2, color_on)
            draw_banner(canvas, banner_y, text, frame // 3, color_on)

            # twinkle lights
            for (ly, lx) in lights:
                if 0 <= ly < rows and 0 <= lx < cols:
                    if random.random() < 0.6:
                        col = random.choice(LIGHT_COLORS)
                        canvas[ly][lx] = ("o", col if color_on else None)

            render(canvas, color_on, out)

            if args.duration and time.time() - start >= args.duration:
                break
            time.sleep(1.0 / args.fps)
    except KeyboardInterrupt:
        pass
    except BrokenPipeError:
        pass  # e.g. output piped to `head`
    finally:
        if color_on:
            out.write("\033[?25h" + RESET)  # show cursor
            out.flush()
        print("\nHo ho ho — merry Christmas! 🎄")


if __name__ == "__main__":
    os.system("")  # enable ANSI processing on some Windows terminals
    main()