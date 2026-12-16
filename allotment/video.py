"""Single-video drafts using the signed platform's guarded RoboClick primitives."""
from copy import deepcopy
from pathlib import Path
import struct
import time
from urllib.parse import urlparse

from . import browser, preparation
from .storage import inside, read_yaml


def routes():
    return read_yaml(Path(__file__).parent / 'plugins/video/destinations.yaml')


def has_video(post):
    return any(a['type'] == 'video' for a in post.get('attachments', []))


def select_media(post, version, platform):
    attachments = post['attachments']
    choice = (version or {}).get('media_file')
    if choice:
        selected = [a for a in attachments if a['file'] == choice]
        if len(selected) != 1:
            raise ValueError('The selected media has changed. Choose a file in Platform drafts.')
        return selected
    if has_video(post):
        preferred = 'video' if platform in routes() else 'image'
        matches = [a for a in attachments if a['type'] == preferred]
        if len(matches) == 1:
            return matches
    return attachments


def workflow(recipe):
    """Keep identity and text steps from the approved recipe, with scoped video controls."""
    route = routes().get(recipe['id'])
    if not route:
        raise ValueError(f"{recipe['name']}: video requires manual attachment. Choose an image or use the manual editor.")
    result = deepcopy(recipe)
    steps = []
    for step in result['steps']:
        command = step['command']
        if step.get('when') == 'no_media':
            continue
        if route.get('skip_photo_crop') and command == 'prepare_open' and (
                step.get('template') == 'crop.png' or step.get('text') == 'Original'):
            continue
        if route.get('composer') == 'video' and command == 'prepare_navigate':
            step['url'] = step['url'].replace('/new/photo?', '/new/video?')
        if command == 'prepare_finish' and 'reference_region' in route:
            step['reference_region'] = route['reference_region']
        steps.append(step)
    result['steps'] = steps
    commands = [s['command'] for s in steps]
    handlers = {'desktop_paste_image': 'paste', 'prepare_image': 'paste', 'prepare_upload_image': 'picker'}
    transfers = [handlers[c] for c in commands if c in handlers]
    if transfers != [route['method']]:
        raise ValueError('Video configuration no longer matches the platform attachment steps.')
    if route['method'] == 'picker':
        index = commands.index('prepare_upload_image')
        if not index or not steps[index-1].get('file_picker') or commands[index-1] != 'prepare_open':
            raise ValueError('Video upload requires a verified file picker.')
    if preparation.is_preparation(result):
        preparation.validate_preparation(result)
    else:
        browser.validate_recipe(result)
    if 'picker' in route:
        picker = route['picker']
        if (recipe['id'] != 'makerworld' or picker.get('text') != 'Video'
                or route['method'] != 'picker' or steps[index-1].get('text') != 'Image'):
            raise ValueError('The Community video picker must replace the MakerWorld Image control.')
        result['video_picker'] = picker
    if route.get('composer') == 'reel':
        notice = route['notice']
        if (recipe['id'] != 'instagram' or notice.get('button') != 'OK'
                or notice.get('heading') != 'Video posts are now shared as reels'
                or not route['captions'] or set(route['captions']) - {'Add a caption...', 'Write a caption...'}):
            raise ValueError('Invalid Instagram Reel controls.')
        result['reel'] = route
    return result


def check_payload(recipe, account, post, repo):
    recipe = workflow(recipe)
    if len(post['attachments']) != 1 or not has_video(post):
        raise ValueError(f"{recipe['name']}: choose one video in Platform drafts.")
    item = post['attachments'][0]
    path = inside(inside(repo, post['path']), item['file'])
    if path.suffix.lower() not in {'.mp4', '.mov', '.webm'} or not path.is_file() or not path.stat().st_size:
        raise ValueError('Choose a nonempty MP4, MOV or WebM from this seed.')
    check_container(path)
    if preparation.is_preparation(recipe):
        variables = preparation.variables_for(recipe, account)
        if len(post['text']) > recipe.get('max_chars', 1000):
            raise ValueError('The video caption exceeds the platform limit.')
    else:
        browser.check_payload({**recipe, 'media_types': ['video']}, account, post, repo)
        variables = {'base_url': account.get('base_url') or recipe['base_url'],
                     'profile_url': account.get('profile_url', ''),
                     'expected_account': account['expected_account'], 'text': post['text']}
        if not variables['profile_url'] or urlparse(variables['profile_url']).netloc != urlparse(variables['base_url']).netloc:
            raise ValueError('Set the complete profile URL on the configured platform.')
    return recipe, variables, path


def check_container(path):
    # Reject renamed playlists and non-video data before handing a local file to FFmpeg.
    with path.open('rb') as source:
        header = source.read(12)
    if path.suffix.lower() == '.webm':
        valid = header.startswith(bytes.fromhex('1a45dfa3'))
    else:
        valid = header[4:8] in {b'ftyp', b'moov', b'mdat', b'wide', b'free'}
    if not valid:
        raise ValueError('Unrecognised video container. Export the clip as MP4, MOV or WebM.')


def reference_frames(path, folder):
    """Keep detailed frames only in private evidence. Never upload a still."""
    import cv2
    check_container(path)
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    frames = []
    try:
        count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) if capture.isOpened() else 0
        for index in dict.fromkeys((0, count // 10, count // 2)):
            if index < 0:
                continue
            if index:
                capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = capture.read()
            if not ok:
                continue
            if max(frame.shape[:2]) > 1280:
                scale = 1280 / max(frame.shape[:2])
                frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            if cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).std() < 8:
                continue
            target = folder / f'video-frame-{index}.png'
            if not cv2.imwrite(str(target), frame):
                raise ValueError('Could not save the video reference frame.')
            frames.append(target)
    finally:
        capture.release()
    if not frames:
        raise ValueError('No readable, detailed video frame. Try an H.264 MP4 with a visible opening shot.')
    return frames


def paste_file(session, path):
    """One Windows file drop on the clipboard, never a filename typed into chat."""
    payload = struct.pack('<IiiII', 20, 0, 0, 0, 1) + (str(path) + '\0\0').encode('utf-16le')
    deadline = time.monotonic() + 10
    while True:
        session.guard()
        try:
            session.clip.OpenClipboard()
            break
        except Exception as error:
            if not error.args or error.args[0] != 5 or time.monotonic() >= deadline:
                raise ValueError('Clipboard unavailable. No video was pasted.') from error
            session.wait(.1)
    try:
        session.clip.EmptyClipboard()
        session.clip.SetClipboardData(session.wc.CF_HDROP, payload)
    finally:
        session.clip.CloseClipboard()
    session.hotkey(keys=['ctrl', 'v'])
    session.wait(4)


def verify_preview(session, frames, step):
    deadline = time.monotonic() + 50
    while True:
        for frame in frames:
            session.guard()
            try:
                match = session._find_image_once(
                    image=str(frame), region=step.get('region'), panel=step.get('panel', False),
                    reference_region=step.get('reference_region'), threshold=max(.82, step.get('threshold', .82)))
                return Path(match['screenshot']).name
            except ValueError as error:
                if str(error) != 'Reference image not found in the screenshot.':
                    raise
            if time.monotonic() >= deadline:
                raise ValueError('No matching video preview. Check the open draft and upload progress before retrying.')
        session.wait(1)


def open_video_picker(session, picker):
    """Locate the Community toolbar control and wait for a Chrome-owned Open dialog."""
    if not (session.account_checked and session.target_checked and session.text_checked):
        raise ValueError('Check the account, destination and caption before selecting Video.')
    session.park_pointer()
    # OCR reads the small labels more reliably together. Verify the neighbouring
    # Image label, then locate only Video on the same toolbar row for the click.
    image = session.find_text(text='Image', region=picker['region'], exact=False)
    left, top, right, bottom = session.bounds()
    row = (image['y'] - top) / (bottom - top)
    band = [picker['region'][0], row-.012, picker['region'][2], row+.012]
    match = session.find_text(text=picker['text'], region=band, exact=False)
    if abs(match['y'] - image['y']) > 8 or not 35 <= match['x'] - image['x'] <= 90:
        raise ValueError('Video was not next to Image in the MakerWorld Community toolbar.')
    session.click_match(match, allow_dialog=True)
    session.focused = False
    session._picker = True
    deadline = time.monotonic() + 8
    while session.wg.GetForegroundWindow() == session.hwnd and time.monotonic() < deadline:
        browser.Desktop.guard(session)
        time.sleep(.1)
    session.guard(dialog=True)


def optional_label(session, text, region, timeout):
    try:
        return session.find_text(text=text, region=region, exact=True, timeout=timeout)
    except ValueError as error:
        # Only absence is optional. Ambiguity, cancellation and focus loss stop the run.
        if not str(error).startswith(f'Could not find {text!r} on screen.'):
            raise
        return None


def dismiss_reels_notice(session, notice):
    if not (session.account_checked and session.target_checked and session.image_pasted):
        raise ValueError('Check the owner and attach a video before opening the Reel editor.')
    session.park_pointer()
    if not optional_label(session, notice['heading'], notice['heading_region'], 1.5):
        return
    match = session.find_text(text=notice['button'], region=notice['button_region'], exact=True, timeout=4)
    session.click_match(match)
    session.wait(1)
    if optional_label(session, notice['heading'], notice['heading_region'], 0):
        raise ValueError('Instagram’s Reels notice is still open. Review the tab.')


def reel_caption(session, route):
    if not (session.account_checked and session.target_checked and session.image_pasted):
        raise ValueError('Check the Reel before entering its caption.')
    session.park_pointer()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        for label in route['captions']:
            match = optional_label(session, label, route['caption_region'], .5)
            if match:
                session.click_match(match)
                session.focused = True
                return
    raise ValueError('Could not locate the empty Instagram Reel caption. Review the tab.')


def reel_next_region(session, route, expected):
    # The crop and editing panels can have different widths. Keep each OCR crop
    # tight and let the normal Next action acquire fresh pixels before clicking.
    dismiss_reels_notice(session, route['notice'])
    for region in [expected, *[r for r in route['next_regions'] if r != expected]]:
        if optional_label(session, 'Next', region, 1):
            return region
    return expected


def run_recipe(session, recipe, account, post, repo, *, on_step=None):
    recipe, variables, path = check_payload(recipe, account, post, repo)
    frames = reference_frames(path, session.evidence)
    isolated = preparation.is_preparation(recipe)
    if isolated:
        session.configure(recipe, account, post, repo, variables)
        session.inspection_only = False
        runtime = {'_preparation_session': session}
    else:
        session.seen_urls = set()
        session.owner_verified = False
        runtime = {'_desktop_runtime': session}
    engine = preparation if isolated else browser
    lookup = engine.framework.build_action_lookup(engine.ACTIONS_ROOT)

    def resolve(value):
        if isinstance(value, dict):
            return {k: resolve(v) for k, v in value.items()}
        if isinstance(value, list):
            return [resolve(v) for v in value]
        return browser.expand(value, variables)

    attached = text_checked = False
    preview = None
    result = None
    for index, step in enumerate(recipe['steps']):
        session.check_stop()
        command = step['command']
        progress = step
        reel = recipe.get('reel')
        video_picker = command == 'prepare_open' and step.get('file_picker') and recipe.get('video_picker')
        if video_picker:
            progress = {'command':'open_video_picker', 'label':'Opening the Community video picker'}
        elif reel and command == 'prepare_open' and step.get('text') == 'Next':
            progress = {'command':'reel_next', 'label':'Opening the next Reel screen'}
        elif reel and command == 'prepare_visual_focus':
            progress = {'command':'reel_caption', 'label':'Finding the Reel caption'}
        elif command in ('desktop_paste_image', 'prepare_image', 'prepare_upload_image'):
            progress = {'command': 'attach_video', 'label': 'Attaching video'}
        elif command in ('desktop_find_image', 'prepare_finish'):
            progress = {'command': 'check_video', 'label': 'Checking video preview and draft'}
        if on_step:
            on_step(index, progress, 'before')
        if command == 'prepare_upload_image':
            session.wait(seconds=1.25, dialog=True)
        else:
            session.wait(seconds=1.25)
        if video_picker:
            open_video_picker(session, video_picker)
        elif reel and command == 'prepare_visual_focus':
            reel_caption(session, reel)
        elif command in ('desktop_paste_image', 'prepare_image', 'prepare_upload_image'):
            if isolated:
                if not (session.account_checked and session.target_checked):
                    raise ValueError('Check the account and destination before attaching video.')
            elif not (session.owner_verified and text_checked):
                raise ValueError('Check the account and caption before attaching video.')
            if command == 'prepare_upload_image':
                # The signed primitive selects a path only in a Chrome-owned Open dialog.
                session.upload_image()
            else:
                if isolated and not session.focused:
                    raise ValueError('Focus a verified editor before pasting video.')
                paste_file(session, path)
                if isolated:
                    session.image_pasted = True
                    session.focused = False
            attached = True
        else:
            if reel and command == 'prepare_open' and step.get('text') == 'Next':
                step = {**step, 'region':reel_next_region(session, reel, step['region'])}
            if command in ('desktop_find_image', 'prepare_finish'):
                if not attached:
                    raise ValueError('Video was not attached.')
                preview = verify_preview(session, frames, step)
                if isolated:
                    # The video frame was checked above. Keep URL, text, target and ready checks.
                    session.image_path = None
            if command != 'desktop_find_image':
                result = engine.framework.run_action(action=resolve(step), _discovered_actions=lookup, **runtime)
                if command == 'desktop_capture_text' and step.get('contains') == ['{{ text }}']:
                    text_checked = True
        if on_step:
            on_step(index, progress, 'after')
    if not (preview and result and result.get('prepared') and result.get('draft_checked')
            and result.get('sent') is False and result.get('verified') is False
            and result.get('manual_submission_required') is True):
        raise ValueError('Video draft checks incomplete.')
    return {**result, 'video_checked': True, 'video_preview': preview}
