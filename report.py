
"""
Gap Closure Report Generator
Supports:
- Cover page ON / OFF
- Before / After photo layout
- Number labels ON / OFF
- Portrait, A4 and Wide layouts
- Image fit: contain, crop, stretch, white
- PDF and PPTX generation
"""

import io

from PIL import (
    Image,
    ImageOps,
    ImageDraw,
    ImageFont,
    ImageFilter
)

from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN


# --------------------------------------------------
# PAGE SIZES
# --------------------------------------------------

SIZES = {
    'portrait': (1372, 1829),
    'a4': (756, 1069),
    'wide': (1219, 686)
}


# --------------------------------------------------
# FONT
# --------------------------------------------------

def font(size):

    for name in (
        'arialbd.ttf',
        'Arial Bold.ttf',
        'DejaVuSans-Bold.ttf'
    ):

        try:
            return ImageFont.truetype(name, size)

        except OSError:
            pass

    return ImageFont.load_default()


# --------------------------------------------------
# COLOR VALIDATION
# --------------------------------------------------

def safe_color(color, default='#FFFFFF'):

    try:

        color = str(color).strip()

        if (
            len(color) == 7
            and color.startswith('#')
        ):

            int(color[1:], 16)

            return color.upper()

    except (ValueError, TypeError):
        pass

    return default


# --------------------------------------------------
# IMAGE CELL
# --------------------------------------------------

def cell(images, w, h, fit):

    w = max(1, int(w))
    h = max(1, int(h))

    out = Image.new(
        'RGB',
        (w, h),
        'white'
    )

    if not images:
        return out

    gap = 4

    part = max(
        1,
        (w - gap * (len(images) - 1)) // len(images)
    )

    for i, im in enumerate(images):

        im = im.convert('RGB')

        if fit == 'stretch':

            tile = im.resize(
                (part, h),
                Image.Resampling.LANCZOS
            )

        elif fit == 'crop':

            tile = ImageOps.fit(
                im,
                (part, h),
                method=Image.Resampling.LANCZOS
            )

        else:

            if fit == 'white':

                back = Image.new(
                    'RGB',
                    (part, h),
                    '#F1F3F5'
                )

            else:

                back = ImageOps.fit(
                    im,
                    (part, h),
                    method=Image.Resampling.LANCZOS
                ).filter(
                    ImageFilter.GaussianBlur(18)
                )

            front = ImageOps.contain(
                im,
                (part, h),
                method=Image.Resampling.LANCZOS
            )

            back.paste(
                front,
                (
                    (part - front.width) // 2,
                    (h - front.height) // 2
                )
            )

            tile = back

        x = i * (part + gap)

        out.paste(
            tile,
            (x, 0)
        )

    return out


# --------------------------------------------------
# REPORT PAGES
# --------------------------------------------------

def pages(photos, o):
    """
    Generates report pages.

    Each page contains:
    box  = colored rectangle
    text = text element
    img  = image element
    """

    size = o.get('size', 'portrait')

    W, H = SIZES.get(
        size,
        SIZES['portrait']
    )

    k = min(
        W / 1372,
        H / 1100
    )

    head = int(194 * k)

    logo = o.get('logo')

    if logo is None:

        logo = Image.new(
            'RGBA',
            (300, 120),
            (255, 255, 255, 0)
        )

    logo = logo.convert('RGBA')

    # ------------------------------------------
    # SETTINGS
    # ------------------------------------------

    hc = safe_color(
        o.get('hc'),
        '#1F4E78'
    )

    tc = safe_color(
        o.get('tc'),
        '#333333'
    )

    bc = safe_color(
        o.get('bc'),
        '#FFFFFF'
    )

    ac = safe_color(
        o.get('ac'),
        '#FFFFFF'
    )

    show_cover = bool(o.get('cover', True))

    show_label = bool(o.get('label', False))

    fit = o.get('fit', 'contain')

    if fit not in (
        'stretch',
        'crop',
        'contain',
        'white'
    ):
        fit = 'contain'

    # ------------------------------------------
    # HEADER
    # ------------------------------------------

    def header(title):

        els = [

            (
                'box',
                (0, 0, W, head),
                hc
            ),

            (
                'text',
                (
                    50 * k,
                    45 * k,
                    W - 220 * k,
                    80 * k
                ),
                str(title),
                int(52 * k),
                '#FFFFFF',
                False
            )

        ]

        if logo.width > 0 and logo.height > 0:

            q = min(
                87 * k / logo.width,
                87 * k / logo.height
            )

            els.append(
                (
                    'img',
                    (
                        W - 122 * k,
                        56 * k,
                        logo.width * q,
                        logo.height * q
                    ),
                    logo
                )
            )

        return els

    # ------------------------------------------
    # COVER PAGE
    # ------------------------------------------

    if show_cover:

        els = header(
            o.get(
                'title',
                'Gap Closure Report'
            )
        )

        fields = [

            (
                'Service Date',
                o.get('date', '')
            ),

            (
                'Auditor Name',
                o.get('auditor', '')
            ),

            (
                'Store Location',
                o.get('location', '')
            )

        ]

        for i, (label, value) in enumerate(fields):

            y = head + (100 + i * 175) * k

            els += [

                (
                    'box',
                    (
                        W * .07,
                        y,
                        W * .30,
                        150 * k
                    ),
                    hc
                ),

                (
                    'box',
                    (
                        W * .38,
                        y,
                        W * .55,
                        150 * k
                    ),
                    '#F2F8FB'
                ),

                (
                    'text',
                    (
                        W * .09,
                        y,
                        W * .28,
                        150 * k
                    ),
                    str(label),
                    int(38 * k),
                    '#FFFFFF',
                    False
                ),

                (
                    'text',
                    (
                        W * .40,
                        y,
                        W * .52,
                        150 * k
                    ),
                    str(value),
                    int(38 * k),
                    '#111111',
                    False
                )

            ]

        yield els

    # ------------------------------------------
    # NUMBERED PHOTO PAGES
    # ------------------------------------------

    numbers = sorted({
        p['num']
        for p in photos
        if p.get('num') is not None
    })

    try:
        rows = int(o.get('rows', 1) or 1)

    except (ValueError, TypeError):
        rows = 1

    rows = max(1, min(rows, 10))

    cw = (W - 30) // 2

    ch = (
        H - head - 20 - 10 * rows
    ) // rows

    ch = max(1, ch)

    for start in range(
        0,
        len(numbers),
        rows
    ):

        heading = (
            o.get('heading')
            or o.get('location')
            or 'Gap Closure Report'
        )

        els = header(
            str(heading).upper()
        )

        # --------------------------------------
        # BEFORE AND AFTER COLUMNS
        # --------------------------------------

        for col, (name, color) in enumerate(
            (
                ('before', bc),
                ('after', ac)
            )
        ):

            x = 10 + col * (cw + 10)

            badge = (

                x + cw / 2 - 100 * k,

                head - 56 * k,

                200 * k,

                50 * k

            )

            els += [

                (
                    'box',
                    badge,
                    color
                ),

                (
                    'text',
                    badge,
                    name.upper(),
                    int(28 * k),
                    '#FFFFFF',
                    True
                )

            ]

            # ----------------------------------
            # PHOTO ROWS
            # ----------------------------------

            for r, n in enumerate(
                numbers[start:start + rows]
            ):

                pos = (

                    x,

                    head + 14 + r * (ch + 10),

                    cw,

                    ch

                )

                found = [

                    p['im']

                    for p in photos

                    if p.get('num') == n
                    and p.get('kind') == name

                ]

                if found:

                    els.append(
                        (
                            'img',
                            pos,
                            cell(
                                found,
                                cw,
                                ch,
                                fit
                            )
                        )
                    )

                else:

                    els += [

                        (
                            'box',
                            pos,
                            '#EEEEEE'
                        ),

                        (
                            'text',
                            pos,
                            f'{name.title()} photo not provided',
                            int(30 * k),
                            '#666666',
                            True
                        )

                    ]

                # ----------------------------------
                # NUMBER LABEL
                # ----------------------------------

                if show_label:

                    tag = (

                        pos[0] + 8,

                        pos[1] + 8,

                        64 * k,

                        48 * k

                    )

                    els += [

                        (
                            'box',
                            tag,
                            '#FFFFFF'
                        ),

                        (
                            'text',
                            tag,
                            str(n),
                            int(32 * k),
                            '#333333',
                            True
                        )

                    ]

        yield els


# --------------------------------------------------
# RENDER PAGE TO IMAGE
# --------------------------------------------------

def raster(els, size):

    page = Image.new(
        'RGB',
        size,
        'white'
    )

    d = ImageDraw.Draw(page)

    for e in els:

        x, y, w, h = map(
            round,
            e[1]
        )

        w = max(1, w)
        h = max(1, h)

        if e[0] == 'box':

            d.rectangle(
                (
                    x,
                    y,
                    x + w,
                    y + h
                ),
                fill=e[2]
            )

        elif e[0] == 'img':

            im = e[2]

            if im.mode == 'RGBA':

                im = im.resize(
                    (w, h),
                    Image.Resampling.LANCZOS
                )

                page.paste(
                    im,
                    (x, y),
                    im
                )

            else:

                im = im.convert('RGB').resize(
                    (w, h),
                    Image.Resampling.LANCZOS
                )

                page.paste(
                    im,
                    (x, y)
                )

        else:

            _, _, text, fs, color, center = e

            text = str(text)

            fs = max(10, int(fs))

            f = font(fs)

            while (
                fs > 10
                and d.textlength(text, font=f) > w
            ):

                fs -= 2

                f = font(fs)

            d.text(

                (
                    x + w / 2 if center else x,
                    y + h / 2
                ),

                text,

                font=f,

                fill=color,

                anchor='mm' if center else 'lm'

            )

    return page


# --------------------------------------------------
# PDF GENERATION
# --------------------------------------------------

def pdf(photos, o):

    dimensions = SIZES.get(
        o.get('size', 'portrait'),
        SIZES['portrait']
    )

    imgs = [

        raster(
            page_elements,
            dimensions
        )

        for page_elements in pages(
            photos,
            o
        )

    ]

    if not imgs:
        raise ValueError(
            'No report pages could be generated.'
        )

    out = io.BytesIO()

    imgs[0].save(

        out,

        'PDF',

        save_all=True,

        append_images=imgs[1:],

        resolution=91.44

    )

    out.seek(0)

    return out.getvalue()


# --------------------------------------------------
# PPTX GENERATION
# --------------------------------------------------

def pptx(photos, o):

    prs = Presentation()

    dimensions = SIZES.get(
        o.get('size', 'portrait'),
        SIZES['portrait']
    )

    prs.slide_width, prs.slide_height = (
        v * 10000
        for v in dimensions
    )

    def rgb(color):

        color = safe_color(
            color,
            '#FFFFFF'
        )

        return RGBColor.from_string(
            color[1:].upper()
        )

    for els in pages(photos, o):

        slide = prs.slides.add_slide(
            prs.slide_layouts[6]
        )

        for e in els:

            pos = [
                Emu(int(v * 10000))
                for v in e[1]
            ]

            if e[0] == 'box':

                s = slide.shapes.add_shape(
                    1,
                    *pos
                )

                s.fill.solid()

                s.fill.fore_color.rgb = rgb(
                    e[2]
                )

                s.line.fill.background()

                s.shadow.inherit = False

            elif e[0] == 'img':

                b = io.BytesIO()

                image = e[2]

                if image.mode == 'RGBA':

                    image.save(
                        b,
                        'PNG'
                    )

                else:

                    image.convert('RGB').save(
                        b,
                        'JPEG',
                        quality=88
                    )

                b.seek(0)

                slide.shapes.add_picture(
                    b,
                    *pos
                )

            else:

                _, _, text, fs, color, center = e

                tf = slide.shapes.add_textbox(
                    *pos
                ).text_frame

                tf.word_wrap = True

                tf.vertical_anchor = 3

                tf.margin_left = 0
                tf.margin_right = 0
                tf.margin_top = 0
                tf.margin_bottom = 0

                p = tf.paragraphs[0]

                p.alignment = (
                    PP_ALIGN.CENTER
                    if center
                    else PP_ALIGN.LEFT
                )

                r = p.add_run()

                r.text = str(text)

                r.font.bold = True

                r.font.size = Pt(
                    max(8, fs * .78)
                )

                r.font.color.rgb = rgb(
                    color
                )

    out = io.BytesIO()

    prs.save(out)

    out.seek(0)

    return out.getvalue()
