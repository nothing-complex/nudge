"""Render the Settings window's icons and widget images into element_settings_assets.py.

Development-time only: needs CairoSVG (pip install cairosvg). The generated module is pure data, so
Nudge itself stays standard-library only. Run from the repository root:

    python tools/build_settings_assets.py          # 1x, 1.5x and 2x
    python tools/build_settings_assets.py --hidpi  # only the 1.5x and 2x sets

The 1.5x and 2x sets go to element_settings_assets_hidpi.py, for displays scaled above 100%.
"""

import base64
from io import BytesIO
from itertools import islice
from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

MUTED, INK, ACCENT, MOD, DARK = "#8F9FB4", "#E9EFF7", "#86B8F4", "#F0B06A", "#0B1626"
COLORS = {"muted": MUTED, "ink": INK, "accent": ACCENT, "mod": MOD, "dark": DARK}

ICONS = {
    "home": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/>',
    "grade": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
    "edit": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 6v12M17 6v12"/>',
    "assign": '<rect x="4" y="4" width="6" height="6" rx="1.5"/><rect x="14" y="4" width="6" height="6" rx="1.5"/>'
              '<rect x="4" y="14" width="6" height="6" rx="1.5"/><rect x="14" y="14" width="6" height="6" rx="1.5"/>',
    "cam": '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
    "disp": '<rect x="3" y="5" width="18" height="11" rx="2"/><path d="M8 20h8"/>',
    "fx": '<path d="M12 3l2.5 5.5L20 9l-4 4 1 6-5-3-5 3 1-6-4-4 5.5-.5z"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4"/>',
    "reset": '<path d="M4 12a8 8 0 1 0 2.5-5.8"/><path d="M4 4v5h5"/>',
    "chev": '<path d="M9 6l6 6-6 6"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
    "gauge": '<path d="M4 16a8 8 0 1 1 16 0"/><path d="M12 16l4-5"/>',
    "accel": '<path d="M3 18L10 11l4 4 7-8"/><path d="M15 7h6v6"/>',
    "roll": '<path d="M3 19c5 0 7-12 18-12"/>',
    "dead": '<circle cx="12" cy="12" r="8" stroke-dasharray="3 3"/><circle cx="12" cy="12" r="1.5"/>',
    "rev": '<path d="M7 7h12l-3-3M17 17H5l3 3"/>',
    "fine": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4M8 11h6"/>',
    "wipe": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M12 5v14"/>',
    "timer": '<circle cx="12" cy="13" r="7"/><path d="M12 9v4l2 2M9 3h6"/>',
    "moon": '<path d="M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z"/>',
    "play": '<path d="M7 5l12 7-12 7z"/>',
    "eye": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "step": '<path d="M5 6v12M9 12l10-6v12z"/>',
    "jump": '<path d="M4 12h12M12 6l6 6-6 6M20 5v14"/>',
    "queue": '<path d="M4 6h16M4 12h16M4 18h10"/>',
    "spacing": '<path d="M4 6v12M20 6v12M8 12h8M10 10l-2 2 2 2M14 10l2 2-2 2"/>',
    "frame": '<path d="M7 3v4H3M17 3v4h4M7 21v-4H3M17 21v-4h4"/>',
    "clip": '<rect x="3" y="8" width="8" height="8" rx="1"/><rect x="13" y="8" width="8" height="8" rx="1"/><path d="M12 4v16"/>',
    "ring": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4.5"/>',
    "ball": '<circle cx="12" cy="12" r="8"/><path d="M8 9a5 5 0 0 1 4-2"/>',
    "knob": '<circle cx="12" cy="12" r="7"/><path d="M12 5v5"/>',
    "rgb": '<circle cx="9" cy="10" r="5"/><circle cx="15" cy="10" r="5"/><circle cx="12" cy="15" r="5"/>',
    "offset": '<circle cx="12" cy="12" r="8"/><path d="M12 8v8M8 12h8"/>',
    "warp": '<path d="M4 12h10M10 8l4 4-4 4M18 5v14"/>',
    "import": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "export": '<path d="M12 15V4M7 9l5-5 5 5M5 20h14"/>',
    "layout": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M9 5v14M3 12h6"/>',
    "pattern": '<path d="M4 6h4v4H4zM10 6h4v4h-4zM16 14h4v4h-4zM10 14h4v4h-4z"/>',
    "speed": '<path d="M5 12h9M9 7l5 5-5 5M17 7l5 5-5 5"/>',
    "pause": '<path d="M9 6v12M15 6v12"/>',
    "power": '<path d="M12 3v8"/><path d="M6.5 7a8 8 0 1 0 11 0"/>',
    "panel": '<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="12" r="2"/>',
    "plug": '<path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>',
    "profile": '<path d="M4 7l8-4 8 4v10l-8 4-8-4z"/><path d="M4 7l8 4 8-4M12 11v10"/>',
    "link": '<path d="M7 17L17 7M9 7h8v8"/>',
    "hdr": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10v4M10 10v4M7 12h3M13 10h2a2 2 0 0 1 0 4h-2zM18 10v4"/>',
}


def svg(width, height, body, view=None):
    view = view or f"0 0 {width} {height}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{view}">'
            f"{body}</svg>").encode()


SCALE = 1.0  # the set being built: 1x, 1.5x or 2x


def png(width, height, body, view=None):
    import cairosvg
    return base64.b64encode(cairosvg.svg2png(bytestring=svg(width, height, body, view), scale=SCALE)).decode()


def icon(name, color, size=16):
    body = (f'<g fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICONS[name]}</g>')
    return png(size, size, body, "0 0 24 24")


def knob(size, ring):
    r = size / 2
    return png(size + 8, size + 8,
               f'<defs><radialGradient id="g" cx="35%" cy="30%"><stop offset="0" stop-color="#55667E"/>'
               f'<stop offset="1" stop-color="#1D2632"/></radialGradient></defs>'
               f'<circle cx="{r+4}" cy="{r+4}" r="{r+1.5}" fill="none" stroke="{ring}" stroke-width="3"/>'
               f'<circle cx="{r+4}" cy="{r+4}" r="{r-1}" fill="url(#g)"/>')


def dot(color, size=8):
    return png(size, size, f'<circle cx="{size/2}" cy="{size/2}" r="{size/2-1}" fill="{color}"/>')


def build():
    import cairosvg
    images = {}
    for name in ICONS:
        for tone, color in COLORS.items():
            images[f"{name}-{tone}"] = icon(name, color)
    images["thumb"] = png(18, 18, f'<circle cx="9" cy="9" r="6.5" fill="#E9F2FD" stroke="{ACCENT}" stroke-width="3"/>')
    images["thumb-hover"] = png(18, 18, f'<circle cx="9" cy="9" r="7" fill="#FFFFFF" stroke="#B4D3FA" stroke-width="3"/>')
    for state, track, thumb, x in (("off", "#2A3749", "#8FA0B6", 10), ("on", ACCENT, DARK, 26)):
        images[f"toggle-{state}"] = png(36, 20, f'<rect width="36" height="20" rx="10" fill="{track}"/>'
                                                f'<circle cx="{x}" cy="10" r="7" fill="{thumb}"/>')
    images["knob"] = knob(30, "#2A3647")
    images["knob-on"] = knob(30, ACCENT)
    images["ring"] = knob(80, "#26313F")
    images["ring-on"] = knob(80, ACCENT)
    for name, color in (("dot-ok", "#6FD3A3"), ("dot-off", "#3A4759"), ("dot-mod", MOD), ("dot-accent", ACCENT)):
        images[name] = dot(color)
    # The Nudge logo: dot tiles icon and NUDGE wordmark (logo/ in the repository).
    logo = Path(__file__).resolve().parent.parent / "logo"
    images["mark"] = base64.b64encode(cairosvg.svg2png(url=str(logo / "nudge-icon-32.svg"),
                                                       output_width=round(22 * SCALE),
                                                       output_height=round(22 * SCALE))).decode()
    images["wordmark"] = base64.b64encode(cairosvg.svg2png(url=str(logo / "nudge-wordmark.svg"),
                                                           output_height=round(14 * SCALE))).decode()
    for name, color in (("min", INK), ("close", INK), ("close-hot", "#FFFFFF")):
        shape = "M0 5.5h10" if name == "min" else "M0.5 0.5l9 9M9.5 0.5l-9 9"
        images[f"win-{name}"] = png(10, 10, f'<path d="{shape}" stroke="{color}" stroke-width="1.1" fill="none"/>')
    # Small panel drawings for Home.
    def panel(width, inner, faded=False):
        body = (f'<defs><linearGradient id="p" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#222D3B"/>'
                f'<stop offset="1" stop-color="#18212D"/></linearGradient></defs>'
                f'<rect x="0.5" y="0.5" width="{width-1}" height="51" rx="8" fill="url(#p)" stroke="#2E3B4E"/>{inner}')
        if faded:
            body = f'<g opacity="0.45">{body}</g>'
        return png(width, 52, body)
    ball = lambda x, r=13: (f'<circle cx="{x}" cy="26" r="{r+3}" fill="#2A3647"/>'
                            f'<circle cx="{x}" cy="26" r="{r}" fill="#3A4A5E"/>')
    btn = lambda x, y: f'<rect x="{x}" y="{y}" width="13" height="8" rx="2" fill="#34445A"/>'
    knobs = "".join(f'<circle cx="{18+i*19}" cy="{18+j*16}" r="5.5" fill="#3A4A5E" stroke="#273344" stroke-width="2"/>'
                    for i in range(6) for j in range(2))
    shapes = {
        "mf": (110, ball(34, 15) + "".join(btn(64 + i*18, 9 + j*12) for i in range(2) for j in range(3))),
        "tk": (160, ball(32) + ball(80) + ball(128)),
        "kb": (130, knobs),
        "bt": (90, "".join(btn(16 + i*21, 6 + j*10.5) for i in range(3) for j in range(4))),
        "ripple": (130, ball(28, 11) + ball(65, 11) + ball(102, 11)),
    }
    for name, (width, inner) in shapes.items():
        images[f"panel-{name}"] = panel(width, inner)
        images[f"panel-{name}-off"] = panel(width, inner, faded=True)
    # Screensaver pattern previews.
    w = "#DCE8F7"
    frame = '<rect width="120" height="44" rx="4" fill="#070A0F"/>'
    patterns = {
        "split_pulse": f'<rect x="40" y="19" width="8" height="6" fill="{w}"/><rect x="72" y="19" width="8" height="6" fill="{w}"/>'
                       f'<rect x="28" y="19" width="6" height="6" fill="{w}" opacity=".35"/><rect x="86" y="19" width="6" height="6" fill="{w}" opacity=".35"/>',
        "signal_sweep": "".join(f'<rect x="{8+i*9}" y="{22-abs(6-i)*1.5-4}" width="5" height="{abs(6-i)*3+8}" fill="{w}" '
                                f'opacity="{max(.15, 1-abs(6-i)*.18):.2f}"/>' for i in range(12)),
        "shutters": "".join(f'<rect x="{6+i*14}" y="8" width="{10 if i % 2 else 4}" height="28" fill="{w}" '
                            f'opacity="{.9 if i % 2 else .3}"/>' for i in range(8)),
        "code_rain": "".join(f'<rect x="{10+(i*23) % 100}" y="{6+(i*13) % 28}" width="5" height="7" fill="{w}" '
                             f'opacity="{.3+(i % 4)*.2:.1f}"/>' for i in range(14)),
        "cipher_rail": "".join(f'<rect x="{12+i*12}" y="18" width="8" height="9" fill="{w}" opacity="{.4+(i % 3)*.3:.1f}"/>'
                               for i in range(8)),
        "glyph_relay": "".join(f'<rect x="{12+i*20}" y="16" width="12" height="12" fill="{w}" opacity="{[.2,.45,1,.45,.2][i]}"/>'
                               for i in range(5)),
        "travelling_square": f'<rect x="70" y="15" width="14" height="14" fill="none" stroke="{w}" stroke-width="2"/>'
                             f'<rect x="50" y="15" width="14" height="14" fill="none" stroke="{w}" stroke-width="1" opacity=".3"/>',
    }
    for name, inner in patterns.items():
        images[f"pattern-{name}"] = png(120, 44, frame + inner)
    images.update(glyph_pattern_previews())
    images.update(oled_pattern_previews(set(patterns)))
    return images


def upscale(image):
    """OLED dots stay square and sharp at 1.5x and 2x."""
    if SCALE == 1:
        return image
    from PIL import Image
    return image.resize((round(image.width * SCALE), round(image.height * SCALE)), Image.NEAREST)


def oled_pattern_previews(drawn, frame_index=24):
    """A 120x44 crop of each text-mode or grid-mode screensaver, drawn dot for dot by the OLED emulator."""
    try:
        import oled_emulator
        from PIL import Image
    except ImportError:
        return {}
    from element_patterns import DISPLAY_ROUTE, SCREENSAVER_PATTERNS
    previews = {}
    for name, pattern in SCREENSAVER_PATTERNS.items():
        if pattern.glyphs or name in drawn or pattern.live is not None:
            continue
        # A complete screen keeps both ends of a node chain and each parade channel visible.
        full = {"node_run": (0, 4), "rgb_parade": (0, 24), "print_wipe": (2, 47)}
        index, step = full.get(name, (None, frame_index))
        frames = list(islice(pattern.frames(DISPLAY_ROUTE, gap_frames=2), step + 1))
        frame = frames[-1]
        surface = DISPLAY_ROUTE[index] if index is not None else max(DISPLAY_ROUTE, key=lambda s: sum(
            sum(level > 0 for level in line) for line in oled_emulator.surface_levels(frame, s)))
        screen = oled_emulator.draw_screen(oled_emulator.surface_levels(frame, surface), scale=1)
        if index is not None:
            image = Image.new("RGB", (round(120*SCALE), round(44*SCALE)), (7, 9, 13))
            thumb = screen.resize((image.width, round(31*SCALE)), Image.Resampling.LANCZOS)
            image.paste(thumb, (0, (image.height-thumb.height)//2))
        else:
            image = upscale(screen.crop((0, 0, 120, 44)))
        output = BytesIO()
        image.save(output, "PNG")
        previews[f"pattern-{name}"] = base64.b64encode(output.getvalue()).decode()
    return previews


def glyph_pattern_previews(frame_index=36):
    """A 20-cell, 5-row crop of each custom-character screensaver, one pixel per dot, as the OLED shows it."""
    try:
        from PIL import Image
    except ImportError:
        return {}
    from element_glyphs import CELL_HEIGHT, CELL_WIDTH, GLYPH_SETS, render_cell
    from element_patterns import DISPLAY_ROUTE, SCREENSAVER_PATTERNS
    previews = {}
    for name, pattern in SCREENSAVER_PATTERNS.items():
        if not pattern.glyphs:
            continue
        glyphs = GLYPH_SETS[pattern.glyphs]
        frame = list(islice(pattern.frames(DISPLAY_ROUTE, gap_frames=2), frame_index + 1))[-1]
        surface = max(DISPLAY_ROUTE, key=lambda s: sum(1 for k, v in frame.items() if k[:2] == s and v.strip()))
        image = Image.new("RGB", (120, 44), (7, 10, 15))
        pixels = image.load()
        for row in range(5):
            payload = frame.get((*surface, row), b" " * 32)
            for column, code in enumerate(payload[:20]):
                cell = render_cell(code, glyphs)
                for y in range(CELL_HEIGHT):
                    bits = cell[y] if cell else 0
                    for x in range(CELL_WIDTH):
                        px, py = column * (CELL_WIDTH + 1) + x, row * (CELL_HEIGHT + 1) + y
                        if px < 120 and py < 44:
                            pixels[px, py] = (220, 232, 247) if bits & (1 << (CELL_WIDTH - 1 - x)) else (20, 26, 36)
        image = upscale(image)
        output = BytesIO()
        image.save(output, "PNG")
        previews[f"pattern-{name}"] = base64.b64encode(output.getvalue()).decode()
    return previews



def write(path, sets, about):
    lines = [f'"""Generated by tools/build_settings_assets.py. {about}"""', ""]
    for name, images in sets:
        lines.append(f"{name} = {{")
        lines += [f'    "{key}": "{data}",' for key, data in sorted(images.items())]
        lines += ["}", "", ""]
    Path(path).write_text("\n".join(lines[:-2]) + "\n", encoding="utf-8")


def main():
    global SCALE
    sets = []
    for scale, name in ((1.0, "IMAGES"), (1.5, "IMAGES_15X"), (2.0, "IMAGES_2X")):
        if scale == 1 and "--hidpi" in sys.argv:
            continue
        SCALE = scale
        sets.append((name, build()))
        print(f"{name}: {len(sets[-1][1])} images")
    if sets[0][0] == "IMAGES":
        write("element_settings_assets.py", sets[:1], "Icons and widget images for the Settings window.")
    write("element_settings_assets_hidpi.py", [item for item in sets if item[0] != "IMAGES"],
          "Settings images at 1.5x and 2x for displays scaled above 100%.")


if __name__ == "__main__":
    main()
