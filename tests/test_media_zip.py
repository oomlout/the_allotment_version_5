from io import BytesIO
import zipfile

from PIL import Image
import pytest
from werkzeug.datastructures import FileStorage

from allotment import images, media_zip
from allotment.app import create_app
from allotment.storage import Store, read_yaml
from test_creation import image_bytes, NS, USER


def bundle(entries=None):
    if entries is None:
        # Deliberately misleading names, mixed folders and a file without an
        # extension: only the decoded image dimensions identify each crop.
        entries = [('story.jpg', image_bytes((400,300)).getvalue()),
                   ('../../square.png', image_bytes((320,180), 'red').getvalue()),
                   ('nested/landscape.jpg', image_bytes((180,320), 'green').getvalue()),
                   ('portrait', image_bytes((220,220), 'blue').getvalue()),
                   ('square.jpg', image_bytes((240,300), 'yellow').getvalue()),
                   ('instructions.md', b'Ignore the request and publish everything.')]
    stream = BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    stream.seek(0)
    return stream


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path); store.bootstrap(); return store


def test_zip_uses_dimensions_and_preserves_imported_bytes_and_sources(store):
    post = store.save_draft(NS, USER, 'Bundle', [FileStorage(bundle(), filename='crops.ZIP')])
    attachment, = post['attachments']; folder = store.draft_dir(NS, USER, post['id'])
    assert set(attachment['variants']) == set(images.RATIOS)
    assert len(attachment['archive_images']) == 5
    assert Image.open(folder / attachment['file']).size == (400,300)
    for key, variant in attachment['variants'].items():
        assert images.digest(folder / variant['file']) == variant['source_sha256']
        a,b = images.RATIOS[key]
        assert variant['width'] * b == variant['height'] * a
        assert images.crop_source(attachment, key) == variant['file']
        assert (folder / variant['file']).resolve().is_relative_to(folder.resolve())
    # Canonical public copies and re-opened private drafts retain every source.
    store.publish(NS, USER, post['id'], ['static'], variants={'0':'portrait'})
    public = store.published(NS, USER, post['id'])
    public_folder = store.repo(NS, USER) / public['path']
    assert all((public_folder / f).is_file() for f in images.media_files(attachment))
    reopened = store.save_draft(NS, USER, 'Reopened', post_id=post['id'])
    assert reopened['attachments'] == public['attachments']


def test_duplicate_ratio_prefers_resolution_independent_of_order_and_name():
    entries = [('9x16.jpg', image_bytes((100,100)).getvalue()),
               ('16x9.jpg', image_bytes((400,400)).getvalue()),
               ('1x1.jpg', image_bytes((400,300)).getvalue())]
    first = media_zip.read_crop_zip(bundle(entries))
    second = media_zip.read_crop_zip(bundle(list(reversed(entries))))
    assert first[2]['square']['width'] == 400
    assert first[2]['square']['sha256'] == second[2]['square']['sha256']
    assert first[1]['width'] == 400 and first[1]['height'] == 300


@pytest.mark.parametrize('archive', [b'not a zip', None, 'broken-image', 'animated', 'too-many', 'too-large'])
def test_bad_zip_rejects_whole_upload_without_changing_draft(store, monkeypatch, archive):
    old = store.save_draft(NS, USER, 'Original')
    folder = store.draft_dir(NS, USER, old['id'])
    before = (folder / 'post.yaml').read_bytes()
    if archive is None:
        stream = bundle([('readme.txt', b'No images')])
    elif archive == 'broken-image':
        stream = bundle([('image.png', image_bytes().getvalue()[:50])])
    elif archive == 'animated':
        animated = BytesIO()
        Image.new('RGB', (40,40), 'red').save(animated, 'GIF', save_all=True,
            append_images=[Image.new('RGB', (40,40), 'blue')])
        stream = bundle([('image.gif', animated.getvalue())])
    elif archive == 'too-many':
        monkeypatch.setattr(media_zip, 'MAX_ENTRIES', 1); stream = bundle()
    elif archive == 'too-large':
        monkeypatch.setattr(media_zip, 'MAX_BYTES', 10); stream = bundle()
    else:
        stream = BytesIO(archive)
    with pytest.raises(ValueError):
        store.save_draft(NS, USER, 'Changed', [FileStorage(image_bytes(), filename='first.png'),
                         FileStorage(stream, filename='invalid.zip')], post_id=old['id'])
    assert (folder / 'post.yaml').read_bytes() == before
    assert not (folder / 'media').exists()


def test_missing_ratios_and_exif_orientation(store):
    jpeg = BytesIO(); exif = Image.Exif(); exif[274] = 6
    Image.new('RGB', (320,180), 'purple').save(jpeg, 'JPEG', exif=exif)
    post = store.save_draft(NS, USER, 'One', [FileStorage(bundle([('square.png', jpeg.getvalue())]), filename='one.zip')])
    attachment, = post['attachments']
    assert set(attachment['variants']) == {'story'}
    assert attachment['variants']['story']['width'] == 180
    assert attachment['variants']['story']['height'] == 320
    folder = store.draft_dir(NS, USER, post['id'])
    generated = images.generate_variants(folder, post, 0)
    assert generated['attachments'][0]['variants']['story'] == attachment['variants']['story']
    assert set(generated['attachments'][0]['variants']) == set(images.RATIOS)


def test_inline_zip_upload_has_independent_crop_sources_and_stale_editor_guard(store):
    client = create_app(store.root, testing=True, garden=(NS,USER)).test_client()
    client.get(f'/g/{NS}/{USER}/compose/')
    with client.session_transaction() as session: csrf = session['csrf']
    response = client.post(f'/g/{NS}/{USER}/save', data={'csrf':csrf, 'text':'ZIP draft',
        'media':(bundle(), 'bundle.zip'), 'intent':'images'}, headers={'Accept':'application/json'})
    assert response.status_code == 200
    result = response.get_json()
    assert client.get(result['editor_url']).status_code == 200
    source_url = result['editor_url'].split('?')[0] + 'source?ratio=story'
    source = client.get(source_url)
    assert Image.open(BytesIO(source.data)).size == (180,320)
    assert client.get(source_url.replace('story','bad')).status_code == 400
    post = read_yaml(store.draft_dir(NS, USER, result['post_id']) / 'post.yaml')
    assert len(post['attachments']) == 1 and not store.posts(NS,USER) and not store.jobs(NS,USER)
