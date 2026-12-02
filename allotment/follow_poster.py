"""Render the downloadable follow directory using public links from the site builder."""

from io import BytesIO
from math import cos, degrees, pi, sin
from pathlib import Path

import qrcode
from resvg_py import svg_to_bytes
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps


def font(size, bold=False):
    names = ('segoeuib.ttf', 'DejaVuSans-Bold.ttf') if bold else ('segoeui.ttf', 'DejaVuSans.ttf')
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def label(draw, xy, text, width, size, colour, bold=False):
    face = font(size, bold)
    measured = draw.textlength(text, font=face)
    if measured > width:
        face = font(max(1, int(size * width / measured)), bold)
    draw.text(xy, text, font=face, fill=colour, anchor='mm')


def paste_qr(canvas, url, x, y, limit):
    qr = qrcode.QRCode(border=4, box_size=1, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    qr.box_size = max(1, limit // (qr.modules_count + 8))
    tile = qr.make_image(fill_color='black', back_color='white').convert('RGB')
    canvas.paste(tile, (x - tile.width // 2, y - tile.height // 2))


def contrasting_text(colour):
    channels = [v / 255 for v in ImageColor.getrgb(colour)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    luminance = sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))
    return 'black' if luminance > .179 else 'white'


def spoke_font(size):
    for name in ('GillSansCondBoNova.ttf', 'DejaVuSansCondensed-Bold.ttf', 'ArialNovaCond-Bold.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return font(size, bold=True)


def radial_name(canvas, xy, name, angle, length, colour, face):
    """Typeset horizontally first, then turn the spoke toward its code."""
    width = face.getlength(name)
    if width > length:
        face = spoke_font(max(1, int(face.size * length / width)))
    bounds = face.getbbox(name)
    mask = Image.new('L', (max(1, bounds[2]-bounds[0]), max(1, bounds[3]-bounds[1])))
    ImageDraw.Draw(mask).text((-bounds[0], -bounds[1]), name, font=face, fill=255)
    rotation = -degrees(angle) + (180 if cos(angle) < -1e-8 else 0)
    mask = mask.rotate(rotation, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.paste(colour, (xy[0]-mask.width//2, xy[1]-mask.height//2), mask)


def platform_mark(image, point, link, ink):
    size = 74
    if link.get('logo'):
        source = Path(__file__).parent / 'static' / 'platform-logos' / link['logo']
        raster = svg_to_bytes(svg_path=str(source), width=size*2, height=size*2)
        with Image.open(BytesIO(raster)) as icon:
            mask = icon.convert('RGBA').getchannel('A').resize((size, size), Image.Resampling.LANCZOS)
        image.paste(ink, (point[0]-size//2, point[1]-size//2), mask)
    else:
        label(ImageDraw.Draw(image), point, link['name'][:2].upper(), size, 58, ink, True)


def write_follow_poster(path: Path, profile, links, site_url, avatar):
    theme = profile.get('theme', {})
    primary = theme.get('accent', '#00B1B7')
    ink = theme.get('poster_ink', '#000000')
    highlight = theme.get('poster_highlight', '#FEC601')
    destinations = [*links, {'name': 'RSS', 'url': site_url + 'feed.xml', 'logo': 'rss.svg'}]
    short_names = {'telegram': 'Telegram', 'telegram_channel': 'Telegram',
                   'whatsapp': 'WhatsApp', 'whatsapp_channel': 'WhatsApp'}
    names = [short_names.get(link.get('id'), link['name']) for link in destinations]
    face = spoke_font(96)
    hub = max(294, round(len(destinations) * 108 / (2*pi)))
    # Reserve equal type size and clear space at both ends before placing the codes.
    gutter = 54
    longest = min(760, max(round(face.getlength(name)) for name in names))
    radius = max(1020, round(300 * len(destinations) / (2*pi)), hub + longest + 145 + 2*gutter)
    half = radius + 310
    cx, cy = half, half + 56
    image = Image.new('RGB', (2*half, 2*half), primary)
    draw = ImageDraw.Draw(image)

    # A radial mark and lowercase wordmark carry the spoke motif into the masthead.
    for i in range(8):
        dx, dy = cos(i*pi/4), sin(i*pi/4)
        draw.line((94+dx*18, 104+dy*18, 94+dx*46, 104+dy*46), fill=ink, width=12)
    draw.ellipse((82, 92, 106, 116), fill=highlight)
    draw.text((160, 99), 'the_allotment', font=font(78, True), anchor='lm', fill=ink, stroke_width=1)

    for index, link in enumerate(destinations):
        angle = index * 2*pi / len(destinations) - pi/2
        dx, dy = cos(angle), sin(angle)

        def point(distance):
            return round(cx + distance*dx), round(cy + distance*dy)

        # The upright QR square projects farther along a diagonal than along an axis.
        qr_edge = 102 / max(abs(dx), abs(dy))
        start, end = hub + gutter, radius - qr_edge - gutter
        radial_name(image, point((start+end)/2), names[index], angle, int(end-start), ink, face)
        paste_qr(image, link['url'], *point(radius), 204)
        platform_mark(image, point(radius + qr_edge + 55), link, ink)

    draw.ellipse((cx-hub, cy-hub, cx+hub, cy+hub), fill=ink)
    centre_text = contrasting_text(ink)
    if avatar:
        with Image.open(avatar) as source:
            portrait = ImageOps.fit(ImageOps.exif_transpose(source).convert('RGBA'), (108, 108))
        backing = Image.new('RGBA', portrait.size, 'white')
        backing.alpha_composite(portrait)
        mask = Image.new('L', portrait.size)
        ImageDraw.Draw(mask).ellipse((0, 0, 107, 107), fill=255)
        image.paste(backing.convert('RGB'), (cx-54, cy-257), mask)
    paste_qr(image, site_url, cx, cy-13, 250)
    label(draw, (cx, cy+156), profile['display_name'], 445, 76, centre_text, True)
    label(draw, (cx, cy+218), site_url.split('://', 1)[1].rstrip('/'), 358, 26, centre_text)
    image.save(path, dpi=(300, 300))


