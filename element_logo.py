"""Startup logo: a big NUDGE drawn from the firmware's junk characters that settles into solid letters.

The Element OLEDs cannot take custom characters, so each letter dot is one character cell. While the logo
decodes, letter cells and the background flicker through junk codes 0x00-0x1F (fixed speckle textures in the
panels' font); the background clears and the letters fill with lit cells (inverse space) as it settles.
"""

import random

FONT = {
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#"),
    "U": ("#...#", "#...#", "#...#", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "####."),
    "G": (".####", "#....", "#..##", "#...#", ".###."),
    "E": ("#####", "#....", "####.", "#....", "#####"),
}
# Junk codes ordered by how many dots they light (traced from photos of the panels).
DENSE = (0x0C, 0x0B, 0x08, 0x0F, 0x0D, 0x09, 0x06, 0x0A)
SPARSE = (0x00, 0x1C, 0x1B, 0x18, 0x13, 0x1F, 0x17)
LIT, SPACE = 0xA0, 0x20
DECODE_FRAMES = 16
FRAME_SECONDS = 0.2
HOLD_SECONDS = 1.6
LOGO_SECONDS = DECODE_FRAMES * FRAME_SECONDS + HOLD_SECONDS


def mask(word="NUDGE"):
    """Five rows of booleans for the word, one cell per dot, one blank cell between letters."""
    rows = []
    for row in range(5):
        line = []
        for index, char in enumerate(word):
            if index:
                line.append(False)
            line.extend(dot == "#" for dot in FONT[char][row])
        rows.append(line)
    return rows


def logo_frames(surfaces, columns=32, rows=5, seed=7):
    """Frames for every screen at once: DECODE_FRAMES decoding steps, then the settled logo."""
    letters = mask()
    offset = (columns - len(letters[0])) // 2
    rnd = random.Random(seed)
    frames = []
    for step in range(DECODE_FRAMES + 1):
        settled = step / DECODE_FRAMES
        frame = {}
        for name, display in surfaces:
            for row in range(rows):
                line = bytearray()
                for column in range(columns):
                    index = column - offset
                    lit = row < len(letters) and 0 <= index < len(letters[row]) and letters[row][index]
                    if lit:
                        line.append(LIT if rnd.random() < settled else rnd.choice(DENSE))
                    else:
                        line.append(rnd.choice(SPARSE + DENSE) if rnd.random() >= settled else SPACE)
                frame[name, display, row] = bytes(line)
        frames.append(frame)
    return frames
