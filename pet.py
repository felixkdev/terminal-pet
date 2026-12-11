#!/usr/bin/env python3
"""A tiny pixel pet that walks along the bottom of your terminal.

usage: pet_walk.py [NAME_OR_DIR]      (default: current directory)
       pet_walk.py --once [NAME_OR_DIR] [COLS]   print one frame and exit

The pet is generated from a seed: the git repo name if NAME_OR_DIR is a git
checkout, otherwise the folder name (or the plain text you pass). Same seed,
same pet. Needs Python 3 and a truecolor terminal. Ctrl+C to quit.
"""
import colorsys
import hashlib
import os
import random
import subprocess
import sys
import time

W, H = 8, 4  # sprite size in pixels; two pixel rows share one text row (half blocks)
TICK = 0.3
ESC = "\033"


def seed_name(arg):
    path = os.path.abspath(arg)
    if os.path.isdir(path):
        try:
            top = subprocess.run(["git", "-C", path, "rev-parse", "--show-toplevel"],
                                 capture_output=True, text=True, timeout=3).stdout.strip()
        except Exception:
            top = ""
        return os.path.basename(top or path.rstrip("/")) or "home"
    return arg


def hsl(h, s, l):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return (int(r * 255), int(g * 255), int(b * 255))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def make_name(rng):
    cons = ["b", "d", "f", "g", "k", "l", "m", "n", "p", "r", "s", "t", "v", "z", "ch", "sh"]
    vows = ["a", "e", "i", "o", "u", "ai", "oo"]
    return "".join(rng.choice(cons) + rng.choice(vows) for _ in range(rng.choice([2, 2, 3]))).capitalize()


class Pet:
    def __init__(self, seed_text):
        rng = random.Random(int(hashlib.sha256(seed_text.encode()).hexdigest(), 16))
        self.name = make_name(rng)
        hue = rng.random()
        self.body = hsl(hue, 0.5 + rng.random() * 0.2, 0.40 + rng.random() * 0.08)
        self.eye = (20, 20, 20)
        self.step_every = rng.choice([1, 1, 2])  # slow or fast walker
        # left half of the body is random, the right half mirrors it
        half = W // 2
        rows = []
        for r in range(H - 1):
            row = [rng.random() < 0.62 for _ in range(half)]
            row[half - 1] = row[half - 1] or r > 0  # solid middle so it stays one piece
            if not any(row):
                row[half - 1] = True
            rows.append(row)
        self.grid = [row + row[::-1] for row in rows]
        self.eye_cols = (half - 2, half + 1)
        self.grid[1][self.eye_cols[0]] = self.grid[1][self.eye_cols[1]] = True
        # behaviour is random every run
        self.rnd = random.Random()
        self.x, self.dir, self.leg, self.tick = 2, 1, 0, 0
        self.timer, self.blink = 0, 0

    def pixels(self):
        px = [[None] * W for _ in range(H)]
        for r in range(H - 1):
            for c in range(W):
                if self.grid[r][c]:
                    px[r][c] = shade(self.body, 0.82 if r == H - 2 else 1.0)
        if not self.blink:
            for c in self.eye_cols:
                px[1][c] = self.eye
        legs = (1, 2, W - 3, W - 2) if self.leg == 0 else (2, 3, W - 4, W - 3)
        for c in legs:
            px[H - 1][c] = shade(self.body, 0.65)
        return px

    @staticmethod
    def cell(top, bot):
        def fg(c): return f"{ESC}[38;2;{c[0]};{c[1]};{c[2]}m"
        def bg(c): return f"{ESC}[48;2;{c[0]};{c[1]};{c[2]}m"
        if top and bot: return fg(top) + bg(bot) + "▀" + ESC + "[0m"
        if top: return fg(top) + "▀" + ESC + "[0m"
        if bot: return fg(bot) + "▄" + ESC + "[0m"
        return " "

    def sprite_lines(self):
        px = self.pixels()
        return ["".join(self.cell(px[2 * t][c], px[2 * t + 1][c]) for c in range(W)) for t in range(H // 2)]

    def step(self, cols):
        """Advance one tick: blink, idle now and then, walk, turn around, stay in the middle third."""
        if self.blink:
            self.blink -= 1
        elif self.rnd.random() < 0.06:
            self.blink = 1
        if self.timer > 0:  # standing still
            self.timer -= 1
            return
        if self.rnd.random() < 0.04:
            self.timer = self.rnd.randint(4, 12)
            self.leg = 0
            return
        if self.rnd.random() < 0.03:
            self.dir = -self.dir
        self.tick += 1
        if self.tick % self.step_every == 0:
            self.x += self.dir
            self.leg ^= 1
        lo = cols // 3
        hi = max(lo, cols - cols // 3 - W)
        if self.x <= lo:
            self.x, self.dir = lo, 1
        elif self.x >= hi:
            self.x, self.dir = hi, -1

    def frame(self, cols):
        pad = " " * min(self.x, max(0, cols - W))
        return [pad + line for line in self.sprite_lines()]


def main():
    args = [a for a in sys.argv[1:] if a != "--once"]
    once = "--once" in sys.argv
    pet = Pet(seed_name(args[0] if args else "."))
    if once:
        cols = int(args[1]) if len(args) > 1 else 60
        for _ in range(20):
            pet.step(cols)
        print(f"pet: {pet.name}")
        print("\n".join(pet.frame(cols)))
        return
    sys.stdout.write(f"{ESC}[?25l{ESC}[2J")  # hide cursor, clear
    try:
        while True:
            cols = os.get_terminal_size().columns
            pet.step(cols)
            out = [f"{ESC}[{i + 1};1H{ln}{ESC}[K" for i, ln in enumerate(pet.frame(cols))]
            out.append(f"{ESC}[3;1H{pet.name}{ESC}[K")
            sys.stdout.write("".join(out))
            sys.stdout.flush()
            time.sleep(TICK)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(f"{ESC}[?25h{ESC}[2J{ESC}[H")  # show cursor again


if __name__ == "__main__":
    main()
