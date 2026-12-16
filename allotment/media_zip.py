"""Import a crop bundle using decoded dimensions, never archive filenames."""
import hashlib
from io import BytesIO
import math
from pathlib import Path
import uuid
import zipfile

from PIL import Image, UnidentifiedImageError

from .images import RATIOS, load_image
from .storage import inside, now

MAX_ENTRIES = 200
MAX_BYTES = 100 * 1024 * 1024


def read_crop_zip(stream):
    """Validate in memory before touching a draft. Non-image documents are ignored."""
    candidates = []
    try:
        with zipfile.ZipFile(stream) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ENTRIES or sum(i.file_size for i in entries) > MAX_BYTES:
                raise ValueError('Image ZIP exceeds 200 entries or 100 MB unpacked.')
            for entry in entries:
                if entry.is_dir() or entry.filename.startswith('__MACOSX/') or Path(entry.filename).name.startswith('._'):
                    continue
                if entry.flag_bits & 1:
                    raise ValueError('Choose an image ZIP without password protection.')
                with archive.open(entry) as source:
                    data = source.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise ValueError('Image ZIP exceeds 100 MB unpacked.')
                try:
                    with Image.open(BytesIO(data)) as probe:
                        suffix = {'JPEG':'.jpg', 'PNG':'.png', 'WEBP':'.webp', 'GIF':'.gif'}.get(probe.format)
                except UnidentifiedImageError:
                    continue
                image = load_image(BytesIO(data))
                if min(image.size) < 2:
                    raise ValueError('Images in a crop ZIP must be at least 2 pixels wide and high.')
                if suffix is None:
                    output = BytesIO(); image.save(output, 'PNG'); data = output.getvalue(); suffix = '.png'
                candidates.append({'data':data, 'suffix':suffix, 'width':image.width, 'height':image.height,
                                   'sha256':hashlib.sha256(data).hexdigest()})
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, NotImplementedError) as error:
        raise ValueError('Choose a readable image ZIP.') from error
    if not candidates:
        raise ValueError('The ZIP contains no readable still images.')
    # Highest resolution wins duplicate ratios; hashes break ties independently
    # of filenames and archive order. Small rounding differences are tolerated.
    candidates.sort(key=lambda c: (-c['width'] * c['height'], c['sha256']))
    crops = {}
    for candidate in candidates:
        key = min(RATIOS, key=lambda k: abs(math.log(candidate['width'] / candidate['height'] / (RATIOS[k][0] / RATIOS[k][1]))))
        a, b = RATIOS[key]
        if abs(candidate['width'] / candidate['height'] / (a / b) - 1) <= .01:
            crops.setdefault(key, candidate)
    others = [c for c in candidates if all(abs(c['width'] / c['height'] / (a / b) - 1) > .01 for a,b in RATIOS.values())]
    # Prefer a supplied non-standard source (4:3 in typical bundles), otherwise
    # use the largest image. Every decoded image is retained, including duplicates.
    original = min(others, key=lambda c: (abs(math.log(c['width'] / c['height'] / (4 / 3))), -c['width'] * c['height'], c['sha256'])) if others else candidates[0]
    return candidates, original, crops


def save_crop_zip(folder, bundle):
    candidates, original, crops = bundle
    prefix = f'media/imports/{uuid.uuid4().hex}'
    retained = []
    for index, candidate in enumerate(candidates):
        relative = f"{prefix}/{index}{candidate['suffix']}"
        target = inside(folder, relative); target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(candidate['data'])
        candidate['file'] = relative
        retained.append({k:candidate[k] for k in ('file','width','height')})
    attachment = {'file':original['file'], 'type':'image', 'alt':'', 'archive_images':retained,
                  'crop_sources':{}, 'variants':{}}
    for key, candidate in crops.items():
        attachment['crop_sources'][key] = {k:candidate[k] for k in ('file','width','height')}
        attachment['variants'][key] = {**attachment['crop_sources'][key], 'source_sha256':candidate['sha256'],
            'created_at':now(), 'needs_review':False, 'recipe':{'engine':'cropperjs-1', 'method':'import',
            'crop':{'x':0, 'y':0, 'width':candidate['width'], 'height':candidate['height'], 'rotate':0, 'scaleX':1, 'scaleY':1},
            'adjustments':{'brightness':1, 'contrast':1, 'saturation':1}}}
    return attachment
