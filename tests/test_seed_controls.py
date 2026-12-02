from playwright.sync_api import expect

from allotment import editions
from allotment.lifecycle import publish_local, revision
from test_launch import NS, USER, client_for, store
from test_studio_browser import studio


def test_delete_rejects_stale_drafts_and_published_only_seeds(store):
    seed=store.save_draft(NS,USER,'First')
    _,client,csrf=client_for(store)
    url=f"/g/{NS}/{USER}/p/{seed['id']}/delete-draft"
    fields={'csrf':csrf,'updated_at':seed['updated_at']}
    edited=store.save_draft(NS,USER,'Changed',post_id=seed['id'])
    assert client.post(url,data=fields).status_code==400
    assert store.draft(NS,USER,seed['id'])['text']=='Changed'
    publish_local(store,NS,USER,seed['id'])
    assert client.post(url,data={**fields,'updated_at':edited['updated_at']}).status_code==400
    assert store.published(NS,USER,seed['id'])['text']=='Changed'


def test_inline_edit_delete_and_keep_published_copy(studio):
    store, origin, browser = studio
    seed = store.save_draft(NS, USER, "First draft", seed={"title":"Fixture seed"})
    base = f"{origin}/g/{NS}/{USER}"
    url = f"{base}/p/{seed['id']}/"
    publish_local(store, NS, USER, seed['id'])
    page = browser.new_page()
    page.goto(url)
    expect(page.get_by_label("Delete draft",exact=True)).to_have_count(0)
    page.get_by_label("Edit short post",exact=True).click()
    page.locator('#inline-text').fill("Local changes")
    page.get_by_label("Save short post",exact=True).click()
    expect(page.locator(".single-post .post-text").first).to_have_text("Local changes")
    assert store.published(NS, USER, seed['id'])['text'] == "First draft"
    page.reload()
    expect(page.locator('#inline-text')).to_be_hidden()
    page.get_by_label('Delete draft',exact=True).click()
    page.get_by_role('button',name='Delete draft',exact=True).click()
    expect(page.locator(".single-post .post-text").first).to_have_text("First draft")
    assert store.drafts(NS,USER) == []
    other = store.save_draft(NS,USER,"Another seed")
    page.goto(base+'/?tab=drafts')
    page.get_by_label('Delete draft',exact=True).click()
    page.get_by_role('button',name='Delete draft',exact=True).click()
    expect(page.get_by_text('No matching seeds.')).to_be_visible()
    assert not store.draft_dir(NS,USER,other['id']).exists()
    page.close()


def test_format_selection_and_manual_handoff(studio,monkeypatch):
    store, origin, browser = studio
    monkeypatch.setattr('allotment.app.approval_status',lambda *args:{'valid':True})
    seed = store.save_draft(NS, USER, "Short update",seed={"title":"Seed title"})
    publish_local(store, NS, USER, seed['id'])
    entry = editions.validate("medium",dict(title="Full story",post_long="Story body."),seed)
    editions.update(store,NS,USER,seed['id'],{"medium":entry},revision(seed))
    launches=[]
    def record(self,ns,user,post_id,actions,custom):
        launches.append(actions)
        return 'fixture'
    monkeypatch.setattr('allotment.job_runs.JobRunManager.launch_post',record)
    page=browser.new_page(viewport={"width":1440,"height":900})
    page.goto(f"{origin}/g/{NS}/{USER}/p/{seed['id']}/")
    choice=page.get_by_label('Sow format')
    git=page.locator('[name=actions][value=git]')
    story=page.locator('[name=editions][value=medium]')
    tweet=page.locator('[name=actions][value=twitter]')
    page.get_by_label('Select all active').check()
    expect(story).to_be_checked()
    choice.select_option('short_form')
    expect(tweet).to_be_checked()
    expect(story).not_to_be_checked()
    choice.select_option('long_form')
    expect(tweet).not_to_be_checked()
    expect(git).not_to_be_checked()
    expect(story).to_be_checked()
    page.locator('[data-launch]').click()
    expect(page.locator('[data-handoff-edition=medium]')).to_be_visible()
    assert launches==[[]]
    choice.select_option('all')
    expect(tweet).to_be_checked()
    expect(story).to_be_checked()
    page.close()
