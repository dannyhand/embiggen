#!/usr/bin/env python3
"""Draws every icon, link preview and store banner for Embiggen and Scape Text.

    python3 tools/claude/images.py

Everything is drawn from the shapes below, so change them here and run it again
instead of editing the pictures. Needs rsvg-convert, npm (to fetch the two fonts
used on the cards) and the Python packages pillow and fonttools with brotli.
TOOLS.md lists the files it writes.
"""
import subprocess
import tarfile
import tempfile
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(tempfile.mkdtemp(prefix='embiggen-images-'))

YELLOW, BLACK = '#ffd400', '#111111'                       # Embiggen
BROWN, DARK_BROWN = '#3e3529', '#2b241b'                   # Scape Text backgrounds
PARCHMENT, PARCHMENT_EDGE, INK = '#d8c9a3', '#b5a07a', '#0000ff'
CHAT_YELLOW, CHAT_GREEN, CHAT_CYAN = '#ffff00', '#00ff00', '#00ffff'

# Scape Text's own pixel letters, 10 rows tall. Drawn for this, not taken from any game.
PIXELS = {
    'S': '.#####. ####### ##...## ##..... ######. .###### .....## ##...## ####### .#####.',
    'C': '.#####. ####### ##...## ##..... ##..... ##..... ##..... ##...## ####### .#####.',
    'A': '.#####. ####### ##...## ##...## ####### ####### ##...## ##...## ##...## ##...##',
    'P': '######. ####### ##...## ##...## ####### ######. ##..... ##..... ##..... ##.....',
    'E': '####### ####### ##..... ##..... ######. ######. ##..... ##..... ####### #######',
    'T': '######## ######## ...##... ...##... ...##... ...##... ...##... ...##... ...##... ...##...',
    'X': '##...## ##...## ###.### .#####. ..###.. ..###.. .#####. ###.### ##...## ##...##',
}


# ---------- drawing ----------

def num(n):
    """Writes a number for SVG: at most two decimals, no trailing zeros."""
    return f'{n:.2f}'.rstrip('0').rstrip('.')


def block_e(x, base, height, color):
    """Embiggen's heavy E as an SVG path. x is its left side and base the line it stands on."""
    width, stem, bar = height * .74, height * .29, height * .215
    top, middle = base - height, width * .93
    points = [(0, 0), (width, 0), (width, bar), (stem, bar), (stem, (height - bar) / 2), (middle, (height - bar) / 2),
              (middle, (height + bar) / 2), (stem, (height + bar) / 2), (stem, height - bar), (width, height - bar),
              (width, height), (0, height)]
    return f'<path fill="{color}" d="M' + 'L'.join(f'{num(x + a)} {num(top + b)}' for a, b in points) + 'Z"/>'


def pixel_letter(letter, x, y, size, color):
    """One pixel letter as an SVG path. x, y is its top left corner and size is one pixel."""
    path = ''
    for r, row in enumerate(PIXELS[letter].split()):
        start = None
        for c, cell in enumerate(row + '.'):
            if cell == '#' and start is None:
                start = c
            elif cell != '#' and start is not None:
                # One run of pixels: right, down, left, close.
                path += f'M{num(x + start * size)} {num(y + r * size)}h{num((c - start) * size)}v{num(size)}h{num((start - c) * size)}z'
                start = None
    return f'<path fill="{color}" d="{path}"/>'


def shadowed(letter, x, y, size, color, shadow='#000000'):
    """A pixel letter with a hard shadow one pixel down and to the right, like in-game chat."""
    return pixel_letter(letter, x + size, y + size, size, shadow) + pixel_letter(letter, x, y, size, color)


def svg(width, height, background, body, radius=0):
    """Wraps shapes in an SVG picture with a flat background. radius rounds its corners."""
    corner = f' rx="{radius}"' if radius else ''
    fill = f'<rect width="{width}" height="{height}"{corner} fill="{background}"/>' if background else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">{fill}{body}</svg>\n'


def scaled(body, scale, size=512):
    """Shrinks or grows shapes around the middle of a square picture."""
    shift = size * (1 - scale) / 2
    return f'<g transform="translate({num(shift)} {num(shift)}) scale({num(scale)})">{body}</g>'


# ---------- text on the cards ----------

def load_font(package, file):
    """Downloads a font from its npm package and opens it."""
    name = subprocess.run(['npm', 'pack', package, '--silent'], cwd=WORK, check=True, capture_output=True, text=True).stdout.split()[-1]
    with tarfile.open(WORK / name) as archive:
        (WORK / file).write_bytes(archive.extractfile(f'package/files/{file}').read())
    return TTFont(WORK / file)


def text_width(font, text, size):
    """Width of a line of text in pixels."""
    glyphs, cmap = font['hmtx'], font.getBestCmap()
    return sum(glyphs[cmap[ord(ch)]][0] for ch in text) * size / font['head'].unitsPerEm


def text_path(font, text, x, base, size, color):
    """A line of text as SVG shapes, so the picture doesn't depend on installed fonts."""
    glyph_set, cmap, scale = font.getGlyphSet(), font.getBestCmap(), size / font['head'].unitsPerEm
    path = ''
    for ch in text:
        pen = SVGPathPen(glyph_set, ntos=num)
        glyph_set[cmap[ord(ch)]].draw(TransformPen(pen, (scale, 0, 0, -scale, x, base)))
        path += pen.getCommands()
        x += glyph_set[cmap[ord(ch)]].width * scale
    return f'<path fill="{color}" d="{path}"/>'


# ---------- icons ----------

def embiggen_art(color=YELLOW):
    """The Embiggen icon: an E that gets bigger and bigger."""
    return block_e(70, 376, 58, color) + block_e(128, 376, 122, color) + block_e(234, 376, 246, color)


def scape_art(single=None):
    """The Scape Text icon: the same idea in pixel letters and chat colors. single draws it in one color, without shadows."""
    art = ''
    for size, x, color in ((6, 74, CHAT_CYAN), (12, 130, CHAT_GREEN), (26, 232, CHAT_YELLOW)):
        art += pixel_letter('S', x, 374 - 10 * size, size, single) if single else shadowed('S', x, 374 - 10 * size, size, color)
    return art


def write_icons(folder, background, art, one_color, tiny):
    """Writes one app's icons. tiny is a single big letter, because three don't fit in a browser tab."""
    folder.mkdir(parents=True, exist_ok=True)
    full = svg(512, 512, background, art)
    (folder / 'icon.svg').write_text(full)
    (folder / 'favicon.svg').write_text(svg(512, 512, background, tiny, radius=96))
    save_png(full, folder / 'icon-512.png', 512)
    save_png(full, folder / 'icon-192.png', 192)
    save_png(full, folder / 'apple-touch-icon.png', 180)
    # Maskable icons may be cut to a circle 80% as wide as the picture, so everything moves inside that.
    save_png(svg(512, 512, background, scaled(art, .88)), folder / 'icon-maskable-512.png', 512)
    # Android tints this one to match the wallpaper, and only looks at how solid each dot is.
    save_png(svg(512, 512, None, one_color), folder / 'icon-monochrome-512.png', 512, transparent=True)
    save_png((folder / 'favicon.svg').read_text(), folder / 'favicon-48.png', 48, transparent=True)


# ---------- cards ----------

def embiggen_card(width, height, font):
    """A wide Embiggen picture: the name growing from tiny to huge, with the tagline in the space above it."""
    margin, word, growth = width * .055, 'EMBIGGEN', 1.42
    # Each letter is `growth` times the one before; the first one's size makes the word fill the width.
    relative = sum(text_width(font, ch, growth ** i) for i, ch in enumerate(word))
    size, x, base = (width - 2 * margin) / relative, margin, height * .88
    body = ''
    for i, ch in enumerate(word):
        body += text_path(font, ch, x, base, size * growth ** i, YELLOW)
        x += text_width(font, ch, size * growth ** i)
    line = height * .105
    for i, text in enumerate(('Turn your phone', 'into a billboard')):
        body += text_path(font, text, margin, height * .2 + i * line * 1.18, line, '#ffffff')
    return svg(width, height, BLACK, body)


def glow(t):
    """A color from the glow1 chat effect, as the app shows it. t runs from 0 (red) to 1 (cyan)."""
    stops = [(255, 0, 0), (255, 255, 0), (0, 255, 0), (0, 255, 255)]
    i = min(int(t * 3), 2)
    part = t * 3 - i
    return '#%02x%02x%02x' % tuple(round(a + (b - a) * part) for a, b in zip(stops[i], stops[i + 1]))


def scape_card(width, height, font):
    """A wide Scape Text picture: what you type in the chat box, and the waving, glowing text it makes."""
    body, pixel, wave = '', round(height * .0245), (0, -1, -1.5, -1, 0, 1, 1.5, 1, 0)
    total = 0
    for row, word in enumerate(('SCAPE', 'TEXT')):
        widths = [len(PIXELS[ch].split()[0]) + 1.5 for ch in word]
        x = (width - (sum(widths) - 1.5) * pixel) / 2
        top = round(height * .095) + row * round(pixel * 13.6)
        for ch, advance in zip(word, widths):
            body += shadowed(ch, round(x), top + round(wave[total] * pixel), pixel, glow(total / 8))
            x += advance * pixel
            total += 1
    # The chat box
    box, left = height * .135, width * .11
    top, edge = height - box - height * .075, max(3, round(height * .006))
    body += (f'<rect x="{num(left)}" y="{num(top)}" width="{num(width - 2 * left)}" height="{num(box)}" fill="#000000"/>'
             f'<rect x="{num(left + edge)}" y="{num(top + edge)}" width="{num(width - 2 * left - 2 * edge)}" height="{num(box - 2 * edge)}" fill="{PARCHMENT_EDGE}"/>'
             f'<rect x="{num(left + 2 * edge)}" y="{num(top + 2 * edge)}" width="{num(width - 2 * left - 4 * edge)}" height="{num(box - 4 * edge)}" fill="{PARCHMENT}"/>')
    typed, size = 'glow1:wave:Scape Text', box * .56
    x, base = left + box * .32, top + box * .69
    body += text_path(font, typed, x, base, size, INK)
    cursor = x + text_width(font, typed, size) + size * .08
    body += f'<rect x="{num(cursor)}" y="{num(base - size * .72)}" width="{num(size * .09)}" height="{num(size * .84)}" fill="{INK}"/>'
    return svg(width, height, BROWN, body)


# ---------- files ----------

def save_png(picture, path, width, transparent=False):
    """Renders an SVG to a PNG file that is `width` pixels wide."""
    source, raw = WORK / 'picture.svg', WORK / 'picture.png'
    source.write_text(picture)
    subprocess.run(['rsvg-convert', '-w', str(width), str(source), '-o', str(raw)], check=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.open(raw).convert('RGBA' if transparent else 'RGB').save(path, optimize=True)
    print(f'{path.relative_to(ROOT)}  {path.stat().st_size / 1024:.1f} KB')


def main():
    """Writes all the pictures into the repo."""
    write_icons(ROOT / 'icons', BLACK, embiggen_art(), embiggen_art('#ffffff'), block_e(121, 438, 364, YELLOW))
    write_icons(ROOT / 'rs/icons', BROWN, scape_art(), scape_art('#ffffff'), shadowed('S', 110, 58, 37, CHAT_YELLOW))
    heavy = load_font('@fontsource/archivo-black', 'archivo-black-latin-400-normal.woff2')
    chat = load_font('@fontsource/pixelify-sans', 'pixelify-sans-latin-500-normal.woff2')
    save_png(embiggen_card(1200, 630, heavy), ROOT / 'og-image.png', 1200)
    save_png(scape_card(1200, 630, chat), ROOT / 'rs/og-image.png', 1200)
    save_png(embiggen_card(1024, 500, heavy), ROOT / 'store/embiggen-feature-graphic.png', 1024)
    save_png(scape_card(1024, 500, chat), ROOT / 'store/scapetext-feature-graphic.png', 1024)
    save_png(embiggen_card(1280, 640, heavy), ROOT / 'store/github-social-preview.png', 1280)


if __name__ == '__main__':
    main()
