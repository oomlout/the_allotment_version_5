from io import BytesIO
from pathlib import Path

from PIL import Image,ImageDraw
from playwright.sync_api import expect

from test_studio_browser import studio
from allotment.images import RATIOS,digest

NS,USER='the_allotment','oomlout_main'


def sample():
    image=Image.new('RGB',(1000,700),'#dedbd1');draw=ImageDraw.Draw(image)
    draw.rectangle((80,80,520,620),fill='#278c85');draw.ellipse((580,140,900,460),fill='#e38042')
    draw.text((130,320),'ALLOTMENT IMAGE EDITOR',fill='white')
    data=BytesIO();image.save(data,'PNG');return data.getvalue()


def test_zip_upload_preserves_crops_and_edits_each_supplied_source(studio):
    from test_media_zip import bundle

    store,origin,browser=studio;page=browser.new_page(viewport={'width':1440,'height':1050})
    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(f'{origin}/g/{NS}/{USER}/compose/')
    page.locator('input[name=media]').set_input_files({'name':'bundle.zip','mimeType':'application/zip','buffer':bundle().getvalue()})
    editor=page.frame_locator('#image-editor-frame')
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    expect(editor.locator('[data-saved]')).to_have_count(4)
    post,=store.drafts(NS,USER);attachment,=post['attachments']
    folder=store.draft_dir(NS,USER,post['id'])
    original_variants=attachment['variants']
    # Inspect every source and preserve exact imported bytes when just saving.
    for key,colour in [('square',[0,0,255]),('portrait',[255,255,0]),('landscape',[255,0,0]),('story',[0,128,0])]:
        editor.locator(f'[data-ratio={key}]').click()
        expect(editor.locator(f'[data-ratio={key}]')).to_have_attribute('aria-pressed','true')
        assert editor.locator('#crop-source').evaluate('image=>{const c=document.createElement("canvas");c.width=c.height=1;c.getContext("2d").drawImage(image,0,0,1,1);return [...c.getContext("2d").getImageData(0,0,1,1).data].slice(0,3)}')==colour
    page.get_by_role('button',name='Close editor',exact=True).click()
    expect(page.locator('#inline-image-editor')).to_be_hidden()
    page.get_by_role('button',name='Plant seed',exact=True).click()
    expect(page.get_by_text('Draft saved locally.',exact=True)).to_be_visible()
    assert store.draft(NS,USER,post['id'])['attachments'][0]['variants']==original_variants
    page.get_by_role('link',name='Edit seed',exact=True).click()
    page.get_by_role('button',name='Edit image 1',exact=True).click()
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    editor.locator('[data-ratio=story]').click()
    expect(editor.locator('[data-ratio=story]')).to_have_attribute('aria-pressed','true')
    editor.get_by_label('Apply adjustments to all ratios').uncheck()
    editor.get_by_role('button',name='Mono',exact=True).click()
    page.get_by_role('button',name='Close editor',exact=True).click()
    expect(page.locator('#inline-image-editor')).to_be_hidden()
    changed=store.draft(NS,USER,post['id'])['attachments'][0]
    for key in ('square','portrait','landscape'):
        assert changed['variants'][key]==original_variants[key]
    assert changed['variants']['story']['recipe']['adjustments']['saturation']==0
    assert changed['variants']['story']['source_sha256']==original_variants['story']['source_sha256']
    for variant in original_variants.values():
        assert digest(folder/variant['file'])==variant['source_sha256']
    # Reopening restores the edit against the supplied story image.
    page.get_by_role('button',name='Edit image 1',exact=True).click()
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    editor.locator('[data-ratio=story]').click()
    expect(editor.locator('#adjust-saturation')).to_have_value('0')
    assert not errors and not store.posts(NS,USER) and not store.jobs(NS,USER)
    page.close()


def test_seed_removes_only_selected_image_on_save(studio):
    from allotment.lifecycle import publish_local

    store,origin,browser=studio
    page=browser.new_page()
    page.goto(f'{origin}/g/{NS}/{USER}/compose/')
    page.locator('input[name="media"]').set_input_files([
        {'name':name,'mimeType':'image/png','buffer':sample()} for name in ('first.png','second.png')
    ])
    editor=page.frame_locator('#image-editor-frame')
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    seed,=store.drafts(NS,USER)
    compose_url=page.url
    first,second=seed['attachments']

    page.get_by_role('button',name='Remove image 2',exact=True).click()
    expect(page.locator('#post-media img:visible')).to_have_count(1)
    assert store.draft(NS,USER,seed['id'])['attachments']==[first,second]
    editor.get_by_role('button',name='Save this crop',exact=True).click()
    expect(page.locator('#post-media .variant-links a')).to_have_count(1)
    expect(page.locator('#post-media img:visible')).to_have_count(1)
    page.get_by_role('button',name='Plant seed',exact=True).click()
    expect(page.get_by_text('Draft saved locally.',exact=True)).to_be_visible()
    attachment,=store.draft(NS,USER,seed['id'])['attachments']
    assert attachment['file']==first['file']
    assert not store.posts(NS,USER)

    publish_local(store,NS,USER,seed['id'])
    page.goto(compose_url)
    expect(page.locator('#post-media img')).to_have_count(1)
    expect(page.get_by_role('button',name='Remove image 1',exact=True)).to_have_count(0)
    page.close()


def test_seed_can_remove_last_image_with_crop_editor_open(studio):
    store,origin,browser=studio
    page=browser.new_page()
    page.goto(f'{origin}/g/{NS}/{USER}/compose/')
    page.get_by_role('button',name='Edit Short post',exact=True).click()
    page.get_by_label('Short post',exact=True).fill('Keep the text')
    page.locator('input[name="media"]').set_input_files(
        {'name':'original.png','mimeType':'image/png','buffer':sample()}
    )
    editor=page.frame_locator('#image-editor-frame')
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    editor.get_by_role('button',name='Pop',exact=True).click()
    page.get_by_role('button',name='Remove image 1',exact=True).click()
    expect(page.locator('#inline-image-editor')).to_be_hidden()
    expect(page.get_by_role('heading',name='Media',exact=True)).to_be_hidden()
    page.get_by_role('button',name='Plant seed',exact=True).click()
    expect(page.get_by_text('Draft saved locally.',exact=True)).to_be_visible()
    seed,=store.drafts(NS,USER)
    assert seed['text']=='Keep the text'
    assert seed['attachments']==[]
    page.close()


def test_create_tag_edit_four_crops_reopen_and_choose_publish_version(studio):
    store,origin,browser=studio;page=browser.new_page(viewport={'width':1440,'height':1050});errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    base=origin+f'/g/{NS}/{USER}'
    page.goto(base+'/compose/')
    assert page.locator('[name="actions"]').count()==0
    page.get_by_role("button",name="Edit Short post",exact=True).click()
    page.get_by_label('Short post',exact=True).fill('Workshop image with URL https://example.com/')
    page.get_by_text('Add a tag',exact=True).click()
    page.locator('#new-tag-name').fill('Workshop');page.locator('#new-tag-group').fill('Subjects')
    page.get_by_role('button',name='Add tag',exact=True).click()
    expect(page.locator('#tag-message')).to_have_text('Tag added.')
    page.locator('input[name="media"]').set_input_files({'name':'workshop.png','mimeType':'image/png','buffer':sample()})
    editor=page.frame_locator('#image-editor-frame')
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    assert not store.posts(NS,USER) and not store.jobs(NS,USER)
    post=store.drafts(NS,USER)[0];folder=store.draft_dir(NS,USER,post['id']);source=folder/post['attachments'][0]['file'];before=digest(source)
    editor.get_by_role('button',name='Pop',exact=True).click()
    editor.get_by_text('Precise crop',exact=True).click()
    editor.locator('#crop-x').fill('150');editor.locator('#crop-width').fill('500');editor.locator('#crop-height').fill('500')
    editor.get_by_role('button',name='Apply coordinates').click()
    editor.get_by_role('button',name='4:5 · Portrait',exact=True).click()
    editor.get_by_role('button',name='Rotate right',exact=True).click()
    editor.get_by_role('button',name='1:1 · Square',exact=True).click()
    assert editor.locator('#adjust-contrast').input_value()=='112'
    editor.get_by_role('button',name='Save all four crops').click()
    expect(editor.locator('#image-status')).to_have_text('Four crop versions saved.')
    assert editor.locator('[data-saved]').count()==4
    post=store.draft(NS,USER,post['id']);variants=post['attachments'][0]['variants']
    assert set(variants)==set(RATIOS) and digest(source)==before
    assert variants['portrait']['recipe']['crop']['rotate']==90
    assert variants['square']['recipe']['adjustments']['contrast']==1.12
    for key,v in variants.items():
        with Image.open(folder/v['file']) as image:
            a,b=RATIOS[key];assert abs(image.width*b-image.height*a)<=max(a,b)
    evidence=Path(__file__).resolve().parents[1]/'.local/image-editor-work';evidence.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(evidence/'editor-desktop.png'),full_page=True)
    page.reload();page.get_by_role('button',name='Edit image 1',exact=True).click();expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    assert editor.locator('#adjust-contrast').input_value()=='112'
    editor.get_by_role('button',name='4:5 · Portrait',exact=True).click()
    restored=editor.locator('#crop-source').evaluate('image=>image.cropper.getData()')
    for key in ('x','y','width','height','rotate'):
        assert abs(restored[key]-variants['portrait']['recipe']['crop'][key])<1,(key,restored,variants['portrait']['recipe']['crop'])
    editor.get_by_role('button',name='Save this crop',exact=True).click()
    expect(editor.locator('#image-status')).to_have_text('Crop saved.')
    page.set_viewport_size({'width':390,'height':844})
    expect(editor.locator('#crop-width')).to_have_value(str(round(restored['width'])),timeout=3000)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(evidence/'editor-mobile.png'),full_page=True)
    page.get_by_role('button',name='Close editor',exact=True).click()
    expect(page.locator('#inline-image-editor')).to_be_hidden()
    assert page.locator('[name="tags"]:checked').count()==1
    page.get_by_role('button',name='Save seed',exact=True).click()
    assert not errors,errors
    page.get_by_role('button',name='Publish locally',exact=True).click()
    permalink=page.url
    page.get_by_text('Overrides for this post',exact=True).click()
    page.get_by_role('link',name='Edit platform defaults',exact=True).click()
    page.locator('select[name=frame_static]').select_option('square')
    page.get_by_role('button',name='Save defaults',exact=True).click()
    page.goto(permalink)
    assert page.locator('input[name=actions][value=static]').count()==0
    assert not store.jobs(NS,USER)
    page.get_by_role('button',name='Launch').click()
    expect(page.locator('#job-run-state')).to_have_text('Complete',timeout=15000)
    assert 'square-' in store.jobs(NS,USER)[0]['destination_posts']['static']['attachments'][0]['file']
    assert not errors
    page.close()


def test_tag_browser_search_rename_group_and_post_filter(studio):
    store,origin,browser=studio;page=browser.new_page();base=origin+f'/g/{NS}/{USER}'
    page.goto(base+'/tags/')
    page.get_by_label('Tag name',exact=True).fill('OOBB');page.get_by_label('Group',exact=True).fill('Projects');page.get_by_role('button',name='Add tag',exact=True).click()
    page.get_by_text('Edit tag',exact=True).click();page.get_by_label('Name',exact=True).fill('OOBB parts')
    page.locator('.tag-row input[name="group"]').fill('Systems');page.get_by_role('button',name='Save tag',exact=True).click()
    expect(page.get_by_role('heading',name='Systems',exact=True)).to_be_visible()
    page.get_by_label('Search tags and groups').fill('missing');assert page.locator('.tag-row:visible').count()==0
    page.get_by_label('Search tags and groups').fill('OOBB');assert page.locator('.tag-row:visible').count()==1
    page.locator('.tag-post-link').click();assert '?tag=' in page.url
    page.close()


def test_each_inline_crop_drags_independently_and_post_save_fetches_links(studio,monkeypatch):
    from allotment import links
    monkeypatch.setattr(links,'download',lambda url:(b'<title>Workshop repository</title><meta name="description" content="Build notes and files">',url))
    store,origin,browser=studio;page=browser.new_page(viewport={'width':1440,'height':1000})
    base=origin+f'/g/{NS}/{USER}'
    page.goto(base+'/compose/')
    page.get_by_role("button",name="Edit Short post",exact=True).click()
    page.get_by_label('Short post',exact=True).fill('A linked project')
    page.get_by_role("button",name="Edit GitHub repository",exact=True).click()
    page.get_by_label('GitHub repository',exact=True).fill('https://github.com/oomlout/project')
    page.get_by_role('button',name='Add link',exact=True).click()
    page.get_by_label('Link 1',exact=True).fill('https://example.com/project')
    page.locator('input[name="media"]').set_input_files({'name':'project.png','mimeType':'image/png','buffer':sample()})
    editor=page.frame_locator('#image-editor-frame')
    expect(editor.locator('#image-editor')).to_have_attribute('data-ready','true')
    assert '/compose/' in page.url and '/images/' not in page.url
    crops={}
    for key in ('square','portrait','landscape','story'):
        editor.locator(f'[data-ratio="{key}"]').click()
        source=editor.locator('#crop-source')
        before=source.evaluate('image=>image.cropper.getData()')
        assert abs(before['x']-(1000-before['width'])/2)<2
        assert abs(before['y']-(700-before['height'])/2)<2
        face=editor.locator('.cropper-face');face.scroll_into_view_if_needed();box=face.bounding_box()
        x,y=box['x']+box['width']/2,box['y']+box['height']/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+(0 if key=='landscape' else 20),y+(20 if key=='landscape' else 0),steps=8);page.mouse.up()
        after=source.evaluate('image=>image.cropper.getData()')
        assert abs(after['x']-before['x'])+abs(after['y']-before['y'])>2
        crops[key]=after
    page.get_by_role('button',name='Plant seed',exact=True).click()
    expect(page.get_by_text('Draft saved locally.',exact=True)).to_be_visible()
    post=store.drafts(NS,USER)[0]
    assert len(post['links'])==2 and all(link['status']=='ready' for link in post['links'])
    assert page.locator('.link-card').count()==2
    variants=post['attachments'][0]['variants']
    for key in crops:
        for coordinate in ('x','y','width','height'):
            assert abs(variants[key]['recipe']['crop'][coordinate]-crops[key][coordinate])<2,(key,coordinate,variants[key]['recipe']['crop'],crops[key])
    assert not store.jobs(NS,USER) and not store.posts(NS,USER)
    page.close()


def test_plant_field_check_saves_and_seed_type_persists(studio):
    store,origin,browser=studio
    page=browser.new_page(viewport={'width':390,'height':844})
    page.goto(f"{origin}/g/{NS}/{USER}/compose/")
    update=page.get_by_role('radio',name='Update',exact=True)
    project=page.get_by_role('radio',name='GitHub project',exact=True)
    expect(update).to_be_checked()
    project.check()
    title=page.get_by_label('Title',exact=True)
    expect(title).to_have_attribute('readonly','')
    page.get_by_role('button',name='Edit Title').click()
    title.fill('Field save fixture')
    page.get_by_role('button',name='Save Title').click()
    expect(page.locator('#creation-status')).to_have_text('Draft saved.')
    expect(title).to_have_attribute('readonly','')
    page.reload()
    expect(project).to_be_checked()
    expect(title).to_have_value('Field save fixture')
    update.check()
    page.get_by_role('button',name='Save seed',exact=True).click()
    expect(page.get_by_role('heading',name='Field save fixture')).to_be_visible()
    seed,=store.drafts(NS,USER)
    assert seed['seed_kind']=='update' and seed['title']=='Field save fixture'
    page.get_by_role('link',name='Edit seed',exact=True).click()
    expect(update).to_be_checked()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.close()
