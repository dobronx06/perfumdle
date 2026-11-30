"""Render a "notes pyramid" card per perfume, FR and EN: public/img/pyramid/<slug>-<lang>.jpg (1200x1200).

Google often shows a bottle photo of our perfume pages in its Images block for "<perfume> notes" searches,
with almost no clicks. These cards answer that search at a glance (bottle + top, heart and base notes,
perfumdle.com) so the image itself earns the click.

Usage: python3 scripts/make_pyramid_images.py <slug> [<slug> ...]
"""
import glob, json, os, pathlib, sys
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'public/img/pyramid'
W = H = 1200
BG, INK, MUTED, WINE, LINE = '#F7F3EE', '#1A1411', '#6B605A', '#7A1F2B', '#D9D2CA'
TINTS = ['#EBCDBE', '#D9DCE0', '#EFD9BF', '#E4D6E6', '#D6E3D3']


def font(names, size):
    for n in names:
        for base in ['/System/Library/Fonts/Supplemental/', '/Library/Fonts/', '/System/Library/Fonts/']:
            if os.path.exists(base + n):
                return ImageFont.truetype(base + n, size)
    return ImageFont.load_default()


def note_names():
    fr, en = {}, {}
    for f in glob.glob(str(ROOT / 'src/data/editorial/notes-*.json')):
        for k, v in json.load(open(f)).items():
            if not k.startswith('_') and isinstance(v, dict):
                fr[k], en[k] = v.get('name_fr', k), v.get('name_en', k)
    rare = json.load(open(ROOT / 'src/data/editorial/note-names.json'))
    return {'fr': lambda n: fr.get(n) or rare.get(n, n), 'en': lambda n: en.get(n, n)}


def fit(draw, text, fnt, width):
    """Wrap a comma list of notes on as many lines as needed."""
    words, lines, cur = text.split(', '), [], ''
    for w in words:
        trial = f'{cur}, {w}' if cur else w
        if draw.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            lines.append(cur + ',')
            cur = w
    return lines + [cur]


def card(p, lang, name_of):
    fr = lang == 'fr'
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    serif = font(['Didot.ttc', 'Georgia.ttf'], 84)
    serif_s = font(['Didot.ttc', 'Georgia.ttf'], 44)
    sans = font(['Helvetica.ttc', 'Arial.ttf'], 28)
    sans_b = font(['HelveticaNeue.ttc', 'Helvetica.ttc', 'Arial.ttf'], 30)
    body = font(['Georgia.ttf'], 38)

    # Header: house, name, label
    d.text((80, 70), p['brand'].upper(), font=sans, fill=WINE)
    name = p['name']
    size = 84
    while d.textlength(name, font=serif) > W - 160 and size > 50:
        size -= 4
        serif = font(['Didot.ttc', 'Georgia.ttf'], size)
    d.text((76, 110), name, font=serif, fill=INK)
    d.text((80, 220), 'Pyramide olfactive' if fr else 'Fragrance notes pyramid', font=serif_s, fill=MUTED)

    # Bottle on a tinted rounded panel, left
    box = (80, 320, 480, 1060)
    pw, ph = box[2] - box[0], box[3] - box[1]
    tint = TINTS[sum(map(ord, p['slug'])) % len(TINTS)]
    tile = Image.new('RGB', (pw, ph), 'white')
    if p.get('image') and (ROOT / 'public' / p['image'].lstrip('/')).exists():
        src = Image.open(ROOT / 'public' / p['image'].lstrip('/')).convert('RGBA')
        white = Image.new('RGBA', src.size, 'white')
        white.alpha_composite(src)
        b = white.convert('RGB')
        # Crop the photo's own margins (transparent or near white), then scale the bottle to fill the panel
        ink = ImageChops.difference(b, Image.new('RGB', b.size, 'white')).convert('L').point(lambda v: 255 if v > 18 else 0)
        if ink.getbbox():
            b = b.crop(ink.getbbox())
        k = min((pw - 70) / b.size[0], (ph - 110) / b.size[1])
        b = b.resize((max(1, int(b.size[0] * k)), max(1, int(b.size[1] * k))), Image.LANCZOS)
        tile.paste(b, ((pw - b.size[0]) // 2, (ph - b.size[1]) // 2))
    panel = ImageChops.multiply(Image.new('RGB', (pw, ph), tint), tile)
    mask = Image.new('L', (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw - 1, ph - 1), radius=36, fill=255)
    im.paste(panel, box[:2], mask)

    # Tiers, right: a small triangle step per tier, then the notes
    x0, y, width = 540, 330, W - 540 - 80
    tiers = [('top', 'Notes de tête' if fr else 'Top notes'), ('heart', 'Notes de cœur' if fr else 'Heart notes'),
             ('base', 'Notes de fond' if fr else 'Base notes')]
    for i, (k, label) in enumerate(tiers):
        notes = p['notes'].get(k) or []
        if not notes:
            continue
        # tier marker: widening bar, like a pyramid seen tier by tier
        bar = 60 + i * 50
        d.rounded_rectangle((x0, y + 8, x0 + bar, y + 22), radius=7, fill=WINE)
        d.text((x0 + bar + 18, y - 4), label.upper(), font=sans_b, fill=WINE)
        y += 52
        for line in fit(d, ', '.join(name_of(n) for n in notes[:7]), body, width):
            d.text((x0, y), line, font=body, fill=INK)
            y += 50
        y += 38
        if i < 2:
            d.line((x0, y - 20, W - 80, y - 20), fill=LINE, width=2)

    # Footer
    d.line((80, 1100, W - 80, 1100), fill=LINE, width=2)
    d.text((80, 1120), 'perfumdle.com', font=sans_b, fill=INK)
    tag = 'Notes, avis et parfums similaires' if fr else 'Notes, review and similar perfumes'
    d.text((W - 80 - d.textlength(tag, font=sans), 1122), tag, font=sans, fill=MUTED)
    return im


def main(slugs):
    perfumes = {p['slug']: p for p in json.load(open(ROOT / 'src/data/perfumes.json'))}
    names = note_names()
    OUT.mkdir(parents=True, exist_ok=True)
    for s in slugs:
        p = perfumes[s]
        for lang in ('fr', 'en'):
            card(p, lang, names[lang]).save(OUT / f'{s}-{lang}.jpg', quality=84, optimize=True, progressive=True)
        print('ok', s)
    # The pages show the card only for slugs listed here (src/views/PerfumeView.astro)
    listed = ROOT / 'src/data/pyramid-images.json'
    have = set(json.load(open(listed))) if listed.exists() else set()
    listed.write_text(json.dumps(sorted(have | set(slugs)), indent=1) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
