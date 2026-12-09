
import os
import io
import re
import json
import uuid
import base64
import zipfile
import threading

from pathlib import Path
from datetime import date
from concurrent.futures import ThreadPoolExecutor, as_completed

from flask import (
    Flask, request, jsonify, send_file,
    render_template
)

from PIL import Image, ImageOps, UnidentifiedImageError

import report


# --------------------------------------------------
# FLASK CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / 'static'

ALLOWED_EXTENSIONS = {
    '.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff'
}

MAX_IMAGE_SIZE = (1600, 1600)
THUMB_SIZE = (260, 260)

PHOTOS = {}
PHOTOS_LOCK = threading.Lock()


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.route('/')
def index():
    return render_template(
        'index.html',
        today=date.today().isoformat()
    )


# --------------------------------------------------
# IMAGE TYPE DETECTION
# --------------------------------------------------

def kind_of(path, fallback=None):
    """
    Identify Before / After from folder or filename.
    """

    path = str(path).replace('\\', '/').lower()

    for part in path.split('/'):
        name = Path(part).stem.lower()

        if re.search(r'(^|[^a-z])before([^a-z]|$)', name):
            return 'before'

        if re.search(r'(^|[^a-z])after([^a-z]|$)', name):
            return 'after'

        if 'before' in name:
            return 'before'

        if 'after' in name:
            return 'after'

    return fallback


def allowed_file(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


# --------------------------------------------------
# IMAGE PROCESSING
# --------------------------------------------------

def process_photo(photo_id, filename, kind, raw_data):
    """
    Open image, resize it, create thumbnail,
    and store processed image for report generation.
    """

    try:
        image = Image.open(io.BytesIO(raw_data))
        image = ImageOps.exif_transpose(image)
        image = image.convert('RGB')

        image.thumbnail(
            MAX_IMAGE_SIZE,
            Image.Resampling.LANCZOS
        )

        # Save optimized JPG in memory
        output = io.BytesIO()

        image.save(
            output,
            format='JPEG',
            quality=88,
            optimize=True
        )

        jpg_data = output.getvalue()

        # Create thumbnail
        thumb_image = image.copy()

        thumb_image.thumbnail(
            THUMB_SIZE,
            Image.Resampling.LANCZOS
        )

        thumb_output = io.BytesIO()

        thumb_image.save(
            thumb_output,
            format='JPEG',
            quality=75
        )

        thumbnail = base64.b64encode(
            thumb_output.getvalue()
        ).decode('utf-8')

        item = {
            'id': photo_id,
            'name': Path(filename).name,
            'kind': kind,
            'num': None,
            'status': 'none',
            'suggest': None,
            'thumb': thumbnail
        }

        with PHOTOS_LOCK:
            PHOTOS[photo_id] = {
                'id': photo_id,
                'name': Path(filename).name,
                'kind': kind,
                'jpg': jpg_data
            }

        return item

    except (
        UnidentifiedImageError,
        OSError,
        ValueError
    ):
        return None


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def validate_items(items):
    """
    Check missing numbers and duplicate numbers.
    """

    seen = set()
    results = []

    for original in items:

        item = dict(original)

        try:
            number = int(item.get('num') or 0)
        except (ValueError, TypeError):
            number = 0

        kind = item.get('kind', 'before')

        item['num'] = number if number > 0 else None

        if not item['num']:
            item['status'] = 'none'

        else:
            key = (kind, item['num'])

            if key in seen:
                item['status'] = 'check'
            else:
                item['status'] = 'ok'
                seen.add(key)

        results.append(item)

    return results


@app.route('/validate', methods=['POST'])
def validate():

    try:
        items = request.get_json(silent=True) or []

        if not isinstance(items, list):
            return jsonify({
                'error': 'Invalid photo data.'
            }), 400

        return jsonify(validate_items(items))

    except Exception as error:
        return jsonify({
            'error': str(error)
        }), 500


# --------------------------------------------------
# SCAN / UPLOAD
# --------------------------------------------------

@app.route('/scan', methods=['POST'])
def scan():

    jobs = []
    skipped = 0

    def queue(filename, raw_data, kind=None):

        nonlocal skipped

        if not filename or not raw_data:
            skipped += 1
            return

        normalized = str(filename).replace('\\', '/')

        if '__MACOSX' in normalized:
            return

        if Path(normalized).name.startswith('._'):
            return

        if not allowed_file(normalized):
            return

        if not kind:
            kind = kind_of(normalized)

        if kind not in ('before', 'after'):
            skipped += 1
            return

        photo_id = uuid.uuid4().hex

        jobs.append((
            photo_id,
            normalized,
            kind,
            raw_data
        ))

    try:

        # ------------------------------------------
        # ZIP UPLOAD
        # ------------------------------------------

        for uploaded in request.files.getlist('zip'):

            if not uploaded.filename:
                continue

            try:
                with zipfile.ZipFile(uploaded.stream) as archive:

                    for filename in archive.namelist():

                        if filename.endswith('/'):
                            continue

                        if not allowed_file(filename):
                            continue

                        kind = kind_of(filename)

                        raw_data = archive.read(filename)

                        queue(
                            filename,
                            raw_data,
                            kind
                        )

            except (
                zipfile.BadZipFile,
                OSError
            ):
                skipped += 1

        # ------------------------------------------
        # FOLDER / BEFORE / AFTER UPLOAD
        # ------------------------------------------

        for field in ('folder', 'before', 'after'):

            for uploaded in request.files.getlist(field):

                if not uploaded.filename:
                    continue

                if field == 'before':
                    kind = 'before'

                elif field == 'after':
                    kind = 'after'

                else:
                    kind = kind_of(uploaded.filename)

                raw_data = uploaded.read()

                queue(
                    uploaded.filename,
                    raw_data,
                    kind
                )

        # ------------------------------------------
        # PROCESS PHOTOS
        # ------------------------------------------

        results = []

        workers = min(8, max(1, os.cpu_count() or 2))

        with ThreadPoolExecutor(
            max_workers=workers
        ) as executor:

            futures = {
                executor.submit(
                    process_photo,
                    photo_id,
                    filename,
                    kind,
                    raw_data
                ): photo_id

                for photo_id, filename, kind, raw_data in jobs
            }

            for future in as_completed(futures):

                try:
                    item = future.result()

                    if item:
                        results.append(item)
                    else:
                        skipped += 1

                except Exception:
                    skipped += 1

        # Keep stable ordering
        results.sort(
            key=lambda item: item['name'].lower()
        )

        return jsonify({
            'items': results,
            'skipped': skipped
        })

    except Exception as error:

        app.logger.exception('Upload error')

        return jsonify({
            'error': 'Upload failed: ' + str(error)
        }), 500


# --------------------------------------------------
# REPORT OPTIONS
# --------------------------------------------------

def get_options():

    form = request.form

    def value(name, default=''):
        return form.get(name, default)

    def is_on(name, default='0'):
        """
        Convert HTML form values into actual booleans.
        Supports select values: 1/0, yes/no, true/false.
        """

        raw = str(form.get(name, default)).strip().lower()

        return raw in (
            '1',
            'true',
            'yes',
            'on'
        )

    # ------------------------------------------
    # LOGO
    # ------------------------------------------

    logo = None

    logo_file = request.files.get('logo')

    if logo_file and logo_file.filename:

        try:
            logo = Image.open(
                logo_file.stream
            ).convert('RGBA')

        except Exception:
            logo = None

    if logo is None:

        logo_path = STATIC_DIR / 'logo.png'

        if logo_path.exists():

            try:
                logo = Image.open(
                    logo_path
                ).convert('RGBA')

            except Exception:
                logo = None

    if logo is None:
        logo = Image.new(
            'RGBA',
            (300, 120),
            (255, 255, 255, 0)
        )

    # ------------------------------------------
    # ROWS
    # ------------------------------------------

    try:
        rows = int(value('rows', '1') or 1)
    except (ValueError, TypeError):
        rows = 1

    rows = max(1, min(rows, 10))

    # ------------------------------------------
    # REPORT SETTINGS
    # ------------------------------------------

    options = {

        'logo': logo,

        'cover_now': False,

        # Cover Page ON / OFF
        'cover': is_on('cover', '1'),

        # Number labels ON / OFF
        'label': is_on('label', '0'),

        'size': value('size', 'portrait'),

        'rows': rows,

        'fit': value('fit', 'contain'),

        'title': value(
            'title',
            'Gap Closure Report'
        ),

        'date': value('date', ''),

        'auditor': value('auditor', ''),

        'location': value('location', ''),

        'heading': value(
            'heading',
            'Gap Closure Report'
        ),

        'hc': value('hc', '#1F4E78'),

        'tc': value('tc', '#333333'),

        'bc': value('bc', '#FFFFFF'),

        'ac': value('ac', '#FFFFFF')
    }

    # Validate page size
    if options['size'] not in report.SIZES:
        options['size'] = 'portrait'

    # Validate image fit
    if options['fit'] not in (
        'stretch',
        'crop',
        'contain',
        'white'
    ):
        options['fit'] = 'contain'

    return options


# --------------------------------------------------
# BUILD REPORT PHOTO DATA
# --------------------------------------------------

def get_report_photos(items):

    photos = []

    with PHOTOS_LOCK:

        for item in items:

            photo_id = str(item.get('id', ''))

            stored = PHOTOS.get(photo_id)

            if not stored:
                continue

            try:
                number = int(item.get('num') or 0)
            except (ValueError, TypeError):
                number = 0

            if number <= 0:
                continue

            kind = item.get(
                'kind',
                stored['kind']
            )

            if kind not in ('before', 'after'):
                continue

            image = Image.open(
                io.BytesIO(stored['jpg'])
            ).convert('RGB')

            photos.append({
                'im': image,
                'kind': kind,
                'num': number
            })

    return photos


# --------------------------------------------------
# IMAGE TO BASE64
# --------------------------------------------------

def image_to_base64(image):

    output = io.BytesIO()

    image.convert('RGB').save(
        output,
        format='JPEG',
        quality=85
    )

    return base64.b64encode(
        output.getvalue()
    ).decode('utf-8')


# --------------------------------------------------
# GENERATE REPORT
# --------------------------------------------------

@app.route('/make/<what>', methods=['POST'])
def make_report(what):

    if what not in ('preview', 'pptx', 'pdf'):

        return 'Invalid report type.', 400

    try:

        # ------------------------------------------
        # GET SELECTED ITEMS
        # ------------------------------------------

        raw_items = request.form.get('items', '[]')

        items = json.loads(raw_items)

        if not isinstance(items, list):
            return 'Invalid photo list.', 400

        # ------------------------------------------
        # GET OPTIONS
        # ------------------------------------------

        options = get_options()

        # ------------------------------------------
        # GET PHOTOS
        # ------------------------------------------

        photos = get_report_photos(items)

        if not photos:
            return 'No numbered photos available for report.', 400

        # ------------------------------------------
        # PREVIEW
        # ------------------------------------------

        if what == 'preview':

            # report.pages() returns a generator.
            # Convert it into a list of page elements.

            pages = list(
                report.pages(
                    photos,
                    options
                )
            )

            # Get actual image dimensions
            dimensions = report.SIZES.get(
                options.get('size', 'portrait'),
                report.SIZES['portrait']
            )

            # Render every page separately
            rendered = [
                report.raster(
                    page,
                    dimensions
                )
                for page in pages
            ]

            # Convert rendered pages into Base64
            response = [
                image_to_base64(page)
                for page in rendered
            ]

            return jsonify(response)

        # ------------------------------------------
        # PDF
        # ------------------------------------------

        if what == 'pdf':

            file_data = report.pdf(
                photos,
                options
            )

            if isinstance(file_data, bytes):
                file_data = io.BytesIO(file_data)

            file_data.seek(0)

            return send_file(
                file_data,
                mimetype='application/pdf',
                as_attachment=True,
                download_name='Gap_Closure_Report.pdf'
            )

        # ------------------------------------------
        # PPTX
        # ------------------------------------------

        if what == 'pptx':

            file_data = report.pptx(
                photos,
                options
            )

            if isinstance(file_data, bytes):
                file_data = io.BytesIO(file_data)

            file_data.seek(0)

            return send_file(
                file_data,
                mimetype='application/vnd.openxmlformats-officedocument.presentationml.presentation',
                as_attachment=True,
                download_name='Gap_Closure_Report.pptx'
            )

    except Exception as error:

        app.logger.exception('Report generation error')

        return 'Report generation failed: ' + str(error), 500


# --------------------------------------------------
# CLEAR
# --------------------------------------------------

@app.route('/clear', methods=['POST'])
def clear():

    with PHOTOS_LOCK:
        PHOTOS.clear()

    return jsonify({
        'success': True
    })


# --------------------------------------------------
# ERROR HANDLERS
# --------------------------------------------------

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        'error': 'Upload size is too large. Maximum allowed size is 500 MB.'
    }), 413


@app.errorhandler(404)
def not_found(error):

    return 'Page not found.', 404


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == '__main__':

    app.run(
        host='127.0.0.1',
        port=5000,
        debug=True,
        threaded=True
    )
