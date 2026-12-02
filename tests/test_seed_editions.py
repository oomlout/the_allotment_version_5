from io import BytesIO
from zipfile import ZipFile
import json

from playwright.sync_api import expect
import pytest

from allotment import editions, translations
from allotment.job_runs import folder_for
from allotment.lifecycle import publish_local, revision, unpublish_local
from allotment.platform_text import export_pack, import_pack, stage_result, view
from allotment.storage import read_yaml, write_yaml
from allotment.website import build_site
from test_launch import NS, USER, client_for, store
from test_studio_browser import studio
from test_translations import pack, write_run


def test_plant_water_and_review_listing_in_studio(studio):
    store, origin, browser = studio
    page = browser.new_page()
    page.goto(f"{origin}/g/{NS}/{USER}/compose/")
    expect(page.get_by_label("Prompt notes", exact=True)).to_be_visible()
    expect(page.get_by_label("Full post (Markdown)", exact=True)).to_be_hidden()
    page.get_by_role("button",name="Edit Title",exact=True).click()
    page.get_by_label("Title", exact=True).fill("Workshop clamp")
    page.get_by_role("button",name="Edit Short post",exact=True).click()
    page.get_by_label("Short post", exact=True).fill("A printable clamp")
    page.get_by_role("button",name="Edit Prompt notes",exact=True).click()
    page.get_by_label("Prompt notes", exact=True).fill("Describe the relieved jaw.")
    category = page.get_by_role("combobox", name="Model category", exact=True)
    subcategory = page.get_by_role("combobox", name="Subcategory", exact=True)
    expect(subcategory).to_be_disabled()
    category.select_option("Art")
    subcategory.select_option(label="2D Art")
    category.select_option("Tools")
    expect(subcategory).to_have_value("Tools")
    subcategory.select_option(label="Organizers")
    page.get_by_text("Model details and resource files", exact=True).click()
    page.get_by_role("button",name="Edit License",exact=True).click()
    page.get_by_label("License", exact=True).fill("CC BY 4.0")
    page.locator('[name=resources]').set_input_files(
        {"name":"clamp.stl", "mimeType":"application/octet-stream", "buffer":b"solid clamp\nendsolid clamp"})
    page.get_by_role("button", name="Plant seed", exact=True).click()
    expect(page.get_by_role("heading",name="Workshop clamp")).to_be_visible()
    assert not page.locator("#platform-text-panel").evaluate("node => node.open")
    page.locator("#platform-text-panel > summary").click()
    card = page.locator('[data-platform-copy=makerworld]')
    assert not card.evaluate("node => node.open")
    card.locator("summary").first.click()
    card.get_by_label("Edit model listing").click()
    expect(card.get_by_role("combobox", name="Subcategory")).to_have_value("Tools / Organizers")
    card.get_by_role("combobox", name="Model category").select_option("Household")
    card.get_by_role("combobox", name="Subcategory").select_option(label="Office")
    card.get_by_label("Long post (Markdown)").fill("## Assembly\n\nFit the **jaw**.")
    card.get_by_role("button", name="Save model listing").click()
    entry = editions.read(store,NS,USER,store.drafts(NS,USER)[0]["id"])["makerworld"]
    assert entry["title"] == "Workshop clamp" and len(entry["extra_files"]) == 1
    page.context.grant_permissions(["clipboard-read","clipboard-write"],origin=origin)
    page.locator("#platform-text-panel > summary").click()
    card.locator("summary").first.click()
    card.get_by_role("button",name="Copy formatted body").click()
    expect(card.get_by_role("status")).to_contain_text("Saved body copied")
    pasted=page.evaluate("""async () => {
        const [item] = await navigator.clipboard.read();
        return (await item.getType('text/html')).text();
    }""")
    assert '<h2>Assembly</h2>' in pasted and '<strong>jaw</strong>' in pasted
    seed = store.drafts(NS,USER)[0]
    assert seed["model"]["category"] == "Tools / Organizers"
    publish_local(store,NS,USER,seed["id"])
    url=f"{origin}/g/{NS}/{USER}/p/{seed['id']}/edition/makerworld/"
    download = page.request.get(url)
    assert download.ok
    with ZipFile(BytesIO(download.body())) as archive:
        manifest=json.loads(archive.read("manifest.json"))
        assert manifest["model"]["license"] == "CC BY 4.0"
        assert manifest["model"]["category"] == "Household / Office"
        assert archive.read(manifest["extra_files"][0]).startswith(b"solid clamp")
        assert b"<strong>jaw</strong>" in archive.read("post.html")
    unpublish_local(store,NS,USER,seed["id"])
    assert (store.draft_dir(NS,USER,seed["id"])/entry["extra_files"][0]).is_file()
    page.close()


def test_saved_free_text_model_category_survives_edit(studio):
    store, origin, browser = studio
    seed = store.save_draft(NS, USER, "Existing seed", seed={"model": {"category": "Workshop storage"}})
    url = f"{origin}/g/{NS}/{USER}/compose/{seed['id']}/"
    page = browser.new_page()
    page.goto(url)
    expect(page.get_by_role("combobox", name="Model category")).to_have_value("Workshop storage")
    page.get_by_role("button", name="Save seed", exact=True).click()
    page.wait_for_url("**/p/**")
    assert store.drafts(NS, USER)[0]["model"]["category"] == "Workshop storage"
    page.close()

    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(url)
    menu = page.get_by_role("combobox", name="Model category")
    menu.select_option("Tools / Hand Tools")
    page.get_by_role("button", name="Save seed", exact=True).click()
    page.wait_for_url("**/p/**")
    assert store.drafts(NS, USER)[0]["model"]["category"] == "Tools / Hand Tools"
    context.close()


def test_water_formats_merge_and_only_use_active_source(store, monkeypatch):
    seed=store.save_draft(NS,USER,"Clamp",seed={"title":"Workshop","content_mode":"full",
        "prompt_notes":"unused directions","full_post":"## Assembly\n\nInsert the jaw."})
    monkeypatch.setattr("allotment.job_runs.JobRunManager._launch",lambda self,n,u,r:write_run(store,n,u,r))
    def launch(mode):
        run_id=translations.start(store,NS,USER,seed["id"],["twitter","medium","patreon","makerworld"],"",mode)
        folder=folder_for(store,NS,USER,run_id)
        assert "unused directions" not in (folder/"prompt.txt").read_text(encoding="utf8")
        return read_yaml(folder/"run.yaml")
    run=launch("short")
    short=translations.validate(pack(run),run)
    stage_result(store,NS,USER,seed["id"],short,revision(seed),merge=True)
    original=view(store,NS,USER,seed["id"])["entries"]
    for mode,keys in [("long",["medium","patreon"]),("resources",["makerworld"])]:
        run=launch(mode)
        assert run["destinations"]==keys
        data=pack(run)
        data.update(posts={},editions={k:{**editions.defaults(k,seed),"post_long":"This post was drafted with AI assistance.\n\n## Assembly"} for k in keys})
        stage_result(store,NS,USER,seed["id"],translations.validate(data,run),revision(seed),merge=True)
    assert view(store,NS,USER,seed["id"])["entries"]==original
    assert set(editions.read(store,NS,USER,seed["id"]))=={"medium","makerworld","patreon"}
    data["editions"]["makerworld"]["extra_files"]=["../../private"]
    with pytest.raises(ValueError,match="from this seed"):
        translations.validate(data,run)


def test_tagged_all_formats_capture_loads_editions_and_round_trips(store,monkeypatch):
    seed=store.save_draft(NS,USER,"",seed={"title":"Jaw","prompt_notes":"Explain the grip."})
    monkeypatch.setattr("allotment.job_runs.JobRunManager._launch",lambda self,n,u,r:write_run(store,n,u,r))
    run_id=translations.start(store,NS,USER,seed["id"],["medium","twitter","makerworld"],"","all")
    def capture(store,folder,run,update,stop):
        data=pack(run)
        data['posts']['twitter']['message']='An adjustable jaw for the workshop.'
        data['editions']={
            k: {**editions.defaults(k,seed),"post_long": "This post was drafted with AI assistance.\n\n## The jaw\n\nA workshop project."}
            for k in ('medium','makerworld')
        }
        begin,end=translations.tags(run)
        return translations.decode(begin+'\n'+json.dumps(data)+'\n'+end,run)
    monkeypatch.setattr("allotment.translation_browser.run_pipeline",capture)
    write_yaml(folder_for(store,NS,USER,run_id)/'progress.yaml',{'status':'queued'})
    assert translations.execute(store,NS,USER,run_id)['status']=='complete'
    assert set(view(store,NS,USER,seed['id'])['entries']) == {'medium','twitter','makerworld'}
    translations.review(store,NS,USER,seed['id'],run_id)
    data=export_pack(store,NS,USER,seed['id'])
    assert set(data['editions'])=={'medium','makerworld'}
    assert import_pack(store,NS,USER,seed['id'],json.dumps(data))==5
    app,client,csrf=client_for(store)
    url=f"/g/{NS}/{USER}/p/{seed['id']}/edition/medium/"
    assert b"## The jaw" in client.get(url+"?format=md").data
    html=client.get(url+"?format=html").json['html']
    assert "<h2>The jaw</h2>" in html
    store.save_draft(NS,USER,"Changed short source",post_id=seed['id'])
    assert client.get(url).status_code==400


def test_source_switch_and_resource_removal_survive_publication(store):
    from werkzeug.datastructures import FileStorage
    seed=store.save_draft(NS,USER,"A short update",seed={"title":"The jaw","content_mode":"notes",
        "prompt_notes":"Private planning note","full_post":"## Build\n\nUse **two bolts**. <script>bad()</script>"},
        resource_uploads=[FileStorage(BytesIO(b"profile fixture"),filename="jaw.3mf")])
    post_id=seed["id"]
    file=seed["resources"][0]["file"]
    assert seed["resources"][0]["role"]=="3mf"
    publish_local(store,NS,USER,post_id)
    site=build_site(store,NS,USER)
    page=site/"p"/post_id/"index.html"
    assert 'Private planning note' not in page.read_text('utf8') and 'Use <strong>two bolts' not in page.read_text('utf8')
    store.save_draft(NS,USER,seed["text"],post_id=post_id,seed={"content_mode":"full"},resource_roles={file:"print_profile"})
    publish_local(store,NS,USER,post_id)
    folder=store.repo(NS,USER)/store.published(NS,USER,post_id)["path"]
    assert (folder/file).is_file() and read_yaml(folder/"post.yaml")["resources"][0]["role"]=="print_profile"
    build_site(store,NS,USER)
    html=page.read_text('utf8')
    assert '<strong>two bolts</strong>' in html and '<script>bad()' not in html
    store.save_draft(NS,USER,seed["text"],post_id=post_id,keep_resources=[])
    publish_local(store,NS,USER,post_id)
    assert not (folder/file).exists()
