"""Studio-only UI check. No remote platform or driver-controlled publishing."""
import shutil
import subprocess

import pytest
from playwright.sync_api import expect

from test_studio_browser import studio
from allotment.test_sample import SAMPLE_IMAGE
from allotment.storage import write_yaml

NS, USER = 'the_allotment', 'oomlout_main'


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='requires ffmpeg for test clip')
def test_upload_save_reload_select_and_remove_video(studio, tmp_path, monkeypatch):
    store, origin, browser = studio
    page = browser.new_page(viewport={'width':1440,'height':1040})
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    base = origin + f'/g/{NS}/{USER}'
    clip = tmp_path/'example movie.webm'
    subprocess.run(['ffmpeg','-v','error','-loop','1','-i',str(SAMPLE_IMAGE),'-t','2',
                    '-vf','scale=320:-2','-r','8','-c:v','libvpx','-pix_fmt','yuv420p',str(clip)],check=True)
    # Isolated view state only. No production approvals or workers.
    configured = ('bluesky','instagram','makerworld','medium','pixelfed')
    monkeypatch.setattr('allotment.app.approval_status',lambda *a:{'valid':a[3]['id'] in configured})
    write_yaml(store.settings_path(NS,USER),{'destinations':{k:{'enabled':True} for k in configured}})
    page.goto(base+'/compose/')
    page.get_by_role('button',name='Edit Short post',exact=True).click()
    page.get_by_label('Short post',exact=True).fill('Film from the workshop')
    page.locator('input[name=media]').set_input_files(clip)
    expect(page.locator('#post-media video')).to_be_visible()
    expect(page.locator('#inline-image-editor')).to_be_hidden()
    page.wait_for_function("document.querySelector('#post-media video').readyState >= 1")
    assert 1.9 < page.locator('#post-media video').evaluate('v=>v.duration') < 2.1
    page.get_by_role('button',name='Plant seed',exact=True).click()
    expect(page.locator('.single-post video')).to_be_visible()
    page.reload()
    expect(page.locator('.single-post video')).to_be_visible()
    post, = store.drafts(NS,USER)
    file, = post['attachments']
    assert file['type']=='video'
    assert (store.draft_dir(NS,USER,post['id'])/file['file']).read_bytes()==clip.read_bytes()
    page.locator('#platform-preview-panel > summary').click()
    preview=page.locator('[data-platform-preview="bluesky"] video')
    expect(preview).to_be_hidden()
    page.locator('[data-preview-images]').check()
    expect(preview).to_be_visible()
    expect(page.locator('[value="medium"][data-media-error]')).to_be_disabled()
    expect(page.locator('[data-sow-choice][value=bluesky]')).to_be_enabled()
    page.get_by_role('button',name='Publish locally',exact=True).click()
    page.locator('[data-select-all-active]').check()
    for key in ('bluesky','instagram','makerworld'):
        expect(page.locator(f'[name=actions][value={key}]')).to_be_checked()
    expect(page.locator('[name=actions][value=medium]')).not_to_be_checked()
    pixelfed=page.locator('[name=actions][value=pixelfed]')
    expect(pixelfed).to_be_disabled()
    expect(pixelfed).not_to_be_checked()
    page.locator('[data-select-all-active]').uncheck()
    page.locator('[data-select-all-unpublished]').check()
    expect(page.locator('[name=actions][value=instagram]')).to_be_checked()
    expect(pixelfed).not_to_be_checked()
    expect(page.locator('[name=test_video],.video-review,[data-video-trial]')).to_have_count(0)
    expect(page.locator('[data-launch]')).to_be_enabled()
    expect(page.locator('[data-launch]')).to_have_text('Launch')
    page.get_by_role('button',name='Unpublish locally',exact=True).click()
    page.get_by_role('link',name='Edit seed',exact=True).click()
    page.get_by_role('button',name='Remove video 1').click()
    page.get_by_role('button',name='Save seed',exact=True).click()
    expect(page.locator('.single-post')).to_be_visible()
    assert store.draft(NS,USER,post['id'])['attachments']==[]
    assert not errors
