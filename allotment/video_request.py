"""Bind the original file and caption to a single local video launch."""
import hashlib
import json
from pathlib import Path

from . import video
from .preparation_approval import require_approval
from .storage import inside, now, read_yaml, slug, write_yaml


def signature(recipe, account):
    # The platform gate separately verifies this signature against current evidence.
    values = [recipe['id'], account.get('approval', {}).get('signature'),
              video.routes().get(recipe['id'])]
    digest = hashlib.sha256(json.dumps(values, sort_keys=True).encode())
    for source in (Path(video.__file__), Path(__file__)):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def evidence_dir(store, job_id, key):
    return store.local / 'evidence' / slug(job_id) / slug(key)


def checked(store, ns, user, job_id, key, stamp, post_id=None):
    folder = evidence_dir(store, job_id, key)
    record = read_yaml(folder / 'video-result.yaml')
    if not record or record.get('signature') != stamp or record.get('sent') is not False:
        return False
    if (record.get('namespace'), record.get('user'), record.get('platform'), record.get('job_id')) != (ns, user, key, job_id):
        return False
    if post_id and record.get('post_id') != post_id:
        return False
    return (record.get('verified') is False and record.get('manual_submission_required') is True
            and all(record.get(k) is True for k in ('prepared', 'draft_checked', 'video_checked'))
            and bool(record.get('video_preview')) and inside(folder, record['video_preview']).is_file())


def authorize(store, ns, user, recipe, account, post, *, hashes=None):
    # Every launch requires the current, explicitly approved platform and account.
    require_approval(store, ns, user, recipe, account)
    _, _, file = video.check_payload(recipe, account, post, store.repo(ns, user))
    stamp = signature(recipe, account)
    # A copied or edited garden job must not be able to replace the chosen clip or text.
    # Share reads during a single enqueue. Each worker rechecks its snapshot independently.
    if hashes is None:
        hashes = {}
    if file not in hashes:
        with file.open('rb') as stream:
            hashes[file] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'signature': stamp, 'post_id': post['id'],
            'namespace': ns, 'user': user, 'file': post['attachments'][0]['file'],
            'video_sha256': hashes[file], 'text_sha256': hashlib.sha256(post['text'].encode()).hexdigest()}


def start(store, ns, user, recipe, account, post, job_id):
    folder = evidence_dir(store, job_id, recipe['id'])
    ticket = read_yaml(folder / 'video-request.yaml')
    if not ticket or ticket != authorize(store, ns, user, recipe, account, post):
        raise ValueError('Video settings changed or no local video request exists. Launch again from the seed.')
    (folder / 'video-request.yaml').rename(folder / 'video-started.yaml')
    return ticket


def finish(store, ns, user, job_id, key, ticket, result):
    folder = evidence_dir(store, job_id, key)
    write_yaml(folder / 'video-result.yaml', {**result, **ticket, 'job_id': job_id,
               'namespace': ns, 'user': user, 'platform': key, 'finished_at': now()})
    if not checked(store, ns, user, job_id, key, ticket['signature'], ticket['post_id']):
        raise ValueError('Missing checked video draft evidence.')
