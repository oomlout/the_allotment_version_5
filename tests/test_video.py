"""Video tests operate exclusively on disposable Studio roots."""
from contextlib import contextmanager
from io import BytesIO

from bs4 import BeautifulSoup
import pytest
from werkzeug.datastructures import FileStorage

from allotment import browser, video, video_request, sowing
from allotment.app import create_app
from allotment.lifecycle import publish_local
from allotment.storage import Store, read_yaml, write_yaml

NS, USER = 'the_allotment', 'oomlout_main'


@pytest.fixture
def seed(tmp_path):
    store = Store(tmp_path)
    store.bootstrap()
    post = store.save_draft(NS, USER, 'Workshop clip', [FileStorage(BytesIO(b'clipftypdata'), filename='new clip.mp4')])
    publish_local(store, NS, USER, post['id'])
    return store, store.published(NS, USER, post['id'])


def test_routes_preserve_signed_steps_and_never_add_clicks():
    import copy
    plugins = Store('.').plugins()
    for key, config in video.routes().items():
        base = plugins[key]
        before = copy.deepcopy(base)
        recipe = video.workflow(base)
        assert before == base
        assert recipe['sending_enabled'] is False
        assert recipe['steps'][-1]['command'] in ('prepare_finish', 'desktop_ready')
        assert all(step in base['steps'] for step in recipe['steps'] if step['command'] not in ('prepare_navigate','prepare_finish'))
        if key == 'tumblr':
            assert any('/new/video?' in step.get('url','') for step in recipe['steps'])
        if config['method'] == 'picker':
            assert any(step.get('file_picker') for step in recipe['steps'])
    with pytest.raises(ValueError, match='manual'):
        video.workflow(plugins['medium'])


def test_media_choice():
    image = {'file':'media/image.jpg','type':'image'}
    clip = {'file':'media/video.mp4','type':'video'}
    post = {'attachments':[image,clip]}
    assert video.select_media(post, None, 'twitter') == [clip]
    assert video.select_media(post, None, 'medium') == [image]
    assert video.select_media(post, None, 'pixelfed') == [image]
    assert video.select_media(post, {'media_file':image['file']}, 'bluesky') == [image]
    with pytest.raises(ValueError,match='changed'):
        video.select_media(post, {'media_file':'missing.mp4'}, 'twitter')


def test_reel_notice_requires_both_labels_and_fresh_click():
    from unittest.mock import MagicMock
    session = MagicMock()
    notice = video.routes()['instagram']['notice']
    missing = ValueError(f"Could not find {notice['heading']!r} on screen.")
    session.find_text.side_effect = [missing]
    video.dismiss_reels_notice(session,notice)
    session.click_match.assert_not_called()
    session.find_text.side_effect = [{'heading':True}, {'button':'OK'}, missing]
    video.dismiss_reels_notice(session,notice)
    session.click_match.assert_called_once_with({'button':'OK'})
    session.find_text.side_effect = [browser.StopRequested('Stopped with F8.')]
    with pytest.raises(browser.StopRequested):
        video.dismiss_reels_notice(session,notice)
    assert session.click_match.call_count==1


def test_community_picker_rejects_unrelated_video_label():
    from unittest.mock import MagicMock
    session = MagicMock()
    session.bounds.return_value=(0,0,1927,1063)
    session.find_text.side_effect=[{'x':710,'y':336},{'x':769,'y':450}]
    with pytest.raises(ValueError,match='toolbar'):
        video.open_video_picker(session,video.routes()['makerworld']['picker'])
    session.click_match.assert_not_called()


def test_non_latin_filename_keeps_video_extension(tmp_path):
    store=Store(tmp_path)
    store.bootstrap()
    post=store.save_draft(NS,USER,'Caption',[FileStorage(BytesIO(b'clip'),filename='動画.MOV')])
    clip,=post['attachments']
    assert clip['type']=='video' and clip['file'].endswith('.mov')


def test_renamed_playlist_rejected_before_decode(tmp_path):
    path=tmp_path/'clip.webm'
    path.write_bytes(b'#EXTM3U\n')
    with pytest.raises(ValueError,match='container'):
        video.reference_frames(path,tmp_path)


def test_base_gate_blocks_unapproved_video(seed):
    store, post = seed
    with pytest.raises(sowing.PlatformSetupRequired):
        sowing.enqueue(store,NS,USER,post['id'],['discord'])
    assert not store.jobs(NS, USER)


def test_unreadable_clip_never_touches_desktop(seed,tmp_path):
    store, post = seed
    path = store.repo(NS,USER)/post['path']/post['attachments'][0]['file']
    with pytest.raises(ValueError, match='video'):
        video.reference_frames(path, tmp_path)


def test_video_page_and_static(seed):
    store, post = seed
    client = create_app(store.root,testing=True,garden=(NS,USER)).test_client()
    html = client.get(f"/g/{NS}/{USER}/p/{post['id']}/").text
    soup = BeautifulSoup(html,'html.parser')
    assert soup.select_one('.single-post video[controls]')
    assert soup.select_one('[data-platform-preview="twitter"] video[preload=none]')
    assert soup.select_one('[data-destination="medium"] [data-media-error][disabled]')
    assert not soup.select_one('[data-destination="git"] [data-media-error]')
    assert client.get(soup.select_one('.single-post video')['src'], headers={'Range':'bytes=0-3'}).data == b'clip'
    job = sowing.enqueue(store, NS, USER, post['id'], [])
    attachment = job['destination_posts']['static']['attachments'][0]
    assert attachment['display_variant'] == 'original' and attachment['file'] == attachment['original_file']
    sowing.execute(store,NS,USER,job,lambda:None)
    assert job['actions']['static']['status'] == 'succeeded'
    assert (store.output/NS/USER/post['path']/attachment['file']).read_bytes() == b'clipftypdata'
    from allotment.website import write_rss
    import xml.etree.ElementTree as ET
    output = store.output/NS/USER
    write_rss(output,store.profile(NS,USER),[post],'https://example.com/')
    enclosure=ET.parse(output/'feed.xml').find('.//enclosure')
    assert enclosure.get('type')=='video/mp4' and enclosure.get('length')=='12'
    assert enclosure.get('url').endswith(attachment['file'])


def test_video_uses_normal_launch_and_rejects_tampering(seed, monkeypatch):
    store, post = seed
    key='bluesky'
    recipe=store.plugins()[key]
    account={'expected_account':'practice.test','enabled':True,'reviewed':True,
             'profile_url':'https://bsky.app/profile/practice.test','approval':{'signature':'test'}}
    write_yaml(store.settings_path(NS,USER), {'destinations':{key:account}})
    monkeypatch.setattr('allotment.preparation_approval.approval_status',lambda *args:{'valid':True,'capabilities':['text','image']})
    monkeypatch.setattr('allotment.approval.approval_status',lambda *args:{'valid':True,'capabilities':['text','image']})
    job=sowing.enqueue(store, NS, USER, post['id'], [key])
    altered = {**job['destination_posts'][key], 'text':'Altered after local launch'}
    with pytest.raises(ValueError,match='changed'):
        video_request.start(store,NS,USER,recipe,account,altered,job['id'])
    @contextmanager
    def context(store,folder,check_stop):
        yield folder

    def checked(folder,recipe,account,payload,repo,**options):
        assert payload['attachments'][0]['type']=='video'
        (folder/'proof.png').write_bytes(b'fixture proof')
        return dict(sent=False,verified=False,prepared=True,draft_checked=True,manual_submission_required=True,
                    video_checked=True,video_preview='proof.png')
    monkeypatch.setattr(browser,'browser_context',context)
    monkeypatch.setattr(video,'run_recipe',checked)
    sowing.execute(store,NS,USER,job,lambda:None)
    assert job['actions'][key]['status']=='prepared', job['actions'][key]
    with pytest.raises(ValueError,match='no local video request'):
        video_request.start(store,NS,USER,recipe,account,job['destination_posts'][key],job['id'])
    assert not (store.local/'video-approvals').exists()
    assert read_yaml(store.settings_path(NS,USER))['destinations'][key]==account


@pytest.mark.parametrize('key', sorted(video.routes()))
def test_each_video_recipe_dispatches_once_without_submission(key, tmp_path, monkeypatch):
    """Exercise actual YAML and action discovery with an offline desktop double."""
    from unittest.mock import MagicMock
    from allotment.preparation import PreparationSession
    from allotment.test_sample import SAMPLE_TEXT
    recipe = Store(tmp_path).plugins()[key]
    base = recipe['base_url']
    paths = {'discord':'/channels/100/200', 'telegram_channel':'/k/#@fixture',
             'whatsapp_channel':'/', 'reddit':'/r/fixture/submit/'}
    account = {'expected_account':'fixture', 'profile_url':base+'/profile/fixture',
               'enabled':True, 'reviewed':True, 'target_name':'fixture', 'target_url':base+paths.get(key,'/')}
    clip = tmp_path/'clip.mp4'
    clip.write_bytes(b'clipftypdata')
    post = {'text':SAMPLE_TEXT,'path':'.','attachments':[{'type':'video','file':clip.name}]}
    desktop = MagicMock()
    desktop.evidence = tmp_path
    transfers = []
    def configure(*args):
        PreparationSession.configure(desktop,*args)
    desktop.configure.side_effect = configure
    def owner(**kwargs):
        desktop.owner_verified = desktop.account_checked = True
        desktop.target_checked = not recipe.get('target_required')
    desktop.check_owner.side_effect = desktop.identity.side_effect = desktop.visual_identity.side_effect = owner
    def target(**kwargs):
        assert desktop.account_checked
        desktop.target_checked = True
    desktop.visual_target.side_effect = desktop.target.side_effect = target
    desktop.visual_focus.side_effect = lambda **kw: setattr(desktop,'focused',True)
    def upload():
        transfers.append(('picker',desktop.image_path))
        desktop.image_pasted=True
    desktop.upload_image.side_effect = upload
    desktop.verify_text.side_effect=lambda **kw:setattr(desktop,'text_checked',True)
    def find_text(**kw):
        if key=='makerworld':
            return {'text':kw['text'],'x':711 if kw['text']=='Image' else 769,'y':336}
        if kw['text'].startswith('Video posts'):
            raise ValueError(f"Could not find {kw['text']!r} on screen.")
        return {'text':kw['text']}
    desktop.find_text.side_effect=find_text
    desktop.bounds.return_value=(0,0,1927,1063)
    monkeypatch.setattr(video,'paste_file',lambda s,p:transfers.append(('paste',str(p))))
    monkeypatch.setattr(video,'reference_frames',lambda *a:['frame.png'])
    monkeypatch.setattr(video,'verify_preview',lambda *a:'matched.png')
    desktop.finish.return_value = desktop.ready.return_value = {
        'prepared':True, 'draft_checked':True, 'manual_submission_required':True, 'sent':False, 'verified':False}
    result=video.run_recipe(desktop,recipe,account,post,tmp_path)
    assert result['video_checked'] and not result['sent']
    assert transfers == [(video.routes()[key]['method'],str(clip))]
    assert desktop.verify_text.called or desktop.capture_text.called
    desktop.hotkey.assert_not_called()
    desktop.paste_image.assert_not_called()
    desktop.submit.assert_not_called()
    if key=='makerworld':
        desktop.click_match.assert_called_once_with({'text':'Video','x':769,'y':336},allow_dialog=True)
    if key=='instagram':
        assert [c.kwargs.get('text') for c in desktop.open_control.call_args_list].count('Next')==2
        desktop.click_match.assert_called_once_with({'text':'Add a caption...'})
