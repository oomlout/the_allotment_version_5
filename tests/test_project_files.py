from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import pytest
import yaml
from werkzeug.datastructures import FileStorage

from allotment import editions, project_files
from allotment.lifecycle import publish_local, revision, unpublish_local
from allotment.translations import current_post
from test_launch import NS, USER, store, client_for
from test_studio_browser import studio
from test_translations import write_run
from allotment import translations
from allotment.job_runs import folder_for
from allotment.storage import read_yaml

REPO = "https://github.com/example/tool-kit"


def make_project(folder):
    folder.mkdir()
    subprocess.run(["git","init","-q",str(folder)],check=True)
    subprocess.run(["git","-C",str(folder),"remote","add","origin",REPO+".git"],check=True)
    summary = folder / project_files.SUMMARY
    summary.mkdir(parents=True)
    (folder/"README.md").write_text("An adjustable clamp.",encoding="utf8")
    parts = folder/"parts"/"clamp"
    parts.mkdir(parents=True)
    (parts/"print.stl").write_bytes(b"solid clamp")
    groups=[]
    for i,name in enumerate(("working.3mf","working_2.3mf"),1):
        with ZipFile(summary/name,"w") as archive:archive.writestr("3D/3dmodel.model","model")
        groups.append({"file":name,"plates":[{"plate":1,"catalogue_plate":i,"part_id":f"id{i}",
            "name":f"Clamp {i}","printed_pieces":i,"source_stls":["parts/clamp/print.stl"],"notes":"Print upright."}]})
    index={"project":"Tool kit","total_plates":2,"files":groups}
    (summary/"plates.yaml").write_text(yaml.safe_dump(index),encoding="utf8")
    (summary/"obsolete.3mf").write_text("retired")
    return index


def test_harvest_refresh_and_selected_description(store, monkeypatch):
    repo=store.root.parent/"renamed-tool-kit"
    monkeypatch.setattr(project_files,"PROJECTS_ROOT",repo.parent)
    index=make_project(repo)
    _,client,csrf=client_for(store)
    monkeypatch.setattr("allotment.links.metadata",lambda url,kind:{"url":url,"kind":kind,"status":"ready"})
    url=f'/g/{NS}/{USER}/save'
    fields=dict(csrf=csrf,seed_kind="project",github_repo=REPO,intent="harvest_project",post_id="test-kit",include_stls="yes",text="A clamp")
    assert client.post(url,data=fields).status_code==302
    post,folder=current_post(store,NS,USER,"test-kit")
    assets=post["resources"]
    assert [a["name"] for a in assets]==["plates.yaml","working.3mf","working_2.3mf","print.stl"]
    assert post["project_source"]["readme"]=="An adjustable clamp."
    manual=FileStorage(BytesIO(b"notes"),filename="notes.txt")
    post=store.save_draft(NS,USER,"A clamp",post_id="test-kit",resource_uploads=[manual])
    publish_local(store,NS,USER,"test-kit")
    assert client.post(url,data=fields).status_code==302
    again,folder=current_post(store,NS,USER,"test-kit")
    assert len(again["resources"])==5 and {r["file"] for r in again["resources"]}=={r["file"] for r in post["resources"]}
    selected=[a["file"] for a in assets if a["name"]!="working.3mf"]
    for platform in ["makerworld","patreon"]:
        entry=editions.validate(platform,dict(title="Clamp",post_long="Build it.",extra_files=selected),again)
        assert entry["post_long"].count(REPO)==1 and "### working_2.3mf" in entry["post_long"]
        assert "Plate 1: Clamp 2 (2 printed pieces)" in entry["post_long"] and "Clamp 1" not in entry["post_long"]
        assert editions.validate(platform,entry,again)==entry
        reduced=editions.validate(platform,{**entry,"post_long":entry["post_long"]+"\n\nKeep this closing note.","extra_files":[]},again)
        assert "Keep this closing note." in reduced["post_long"] and "### working_2" not in reduced["post_long"]
        with ZipFile(editions.packet(platform,entry,again,folder)) as z:
            assert json.loads(z.read("manifest.json"))["github_repo"]==REPO
            assert "parts/clamp/print.stl" in z.namelist() and "output/project_summary/working_2.3mf" in z.namelist()
            assert b"<h2>Print files and included parts</h2>" in z.read("post.html")
    # A failed refresh keeps the previous inventory and an unrelated upload.
    (repo/project_files.SUMMARY/"working_2.3mf").unlink()
    assert client.post(url,data=fields).status_code==400
    assert revision(current_post(store,NS,USER,"test-kit")[0])==revision(again)
    index.update(files=index["files"][:1],total_plates=1)
    (repo/project_files.INDEX).write_text(yaml.safe_dump(index))
    assert client.post(url,data=fields).status_code==302
    updated,folder=current_post(store,NS,USER,"test-kit")
    assert sorted(r["name"] for r in updated["resources"])==["notes.txt","plates.yaml","print.stl","working.3mf"]
    assert revision(updated)!=revision(again)
    monkeypatch.setattr("allotment.job_runs.JobRunManager._launch",lambda self,n,u,r:write_run(store,n,u,r))
    for mode in ("short","long","resources","all"):
        run_id=translations.start(store,NS,USER,"test-kit",["makerworld","patreon"],"",mode)
        path=folder_for(store,NS,USER,run_id)
        prompt=(path/"prompt.txt").read_text("utf8")
        assert "An adjustable clamp." in prompt and REPO in prompt and "id1" in prompt and "working_2.3mf" not in str(read_yaml(path/"run.yaml")["source"]["project_source"])


def test_clone_refresh_ignore_and_publication(store,monkeypatch):
    origin=store.root/"upstream"
    index=make_project(origin)
    monkeypatch.setattr(project_files,"PROJECTS_ROOT",store.root/"empty-gh")
    def git(root,*args):
        return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()
    def commit_fixture():
        git(origin,"add",".")
        git(origin,"-c","user.name=Fixture","-c","user.email=fixture@example.test","commit","-qm","Update fixture")
    commit_fixture()
    checkout_git=project_files.checkout_git
    monkeypatch.setattr(project_files,"checkout_git",lambda *args:checkout_git("-c","url."+origin.as_uri()+".insteadOf="+REPO,*args))
    def fill():
        return store.save_draft(NS,USER,"Fixture",post_id="cloned",github_repo=REPO,harvest_stls=False)
    seed=fill()
    rel=Path(project_files.CHECKOUT_DIR)/"example/tool-kit"
    draft=store.draft_dir(NS,USER,seed["id"])
    assert seed["project_source"]["source"]=="seed checkout" and (draft/rel/".git").is_dir()
    resource=draft/seed["resources"][1]["file"]
    old=resource.read_bytes()
    (origin/"README.md").write_text("New description")
    with ZipFile(origin/project_files.SUMMARY/"working.3mf","a") as bundle:bundle.writestr("metadata.xml","changed")
    commit_fixture()
    assert resource.read_bytes()==old
    publish_local(store,NS,USER,seed["id"])
    post,folder=current_post(store,NS,USER,"cloned")
    garden=store.repo(NS,USER)
    assert (folder/rel/".git").is_dir()
    assert git(garden,"check-ignore",str(folder/rel))
    git(garden,"add",".")
    staged=git(garden,"ls-files")
    assert project_files.CHECKOUT_DIR not in staged and post["resources"][1]["file"] in staged
    refreshed=fill()
    assert refreshed["project_source"]["readme"]=="New description"
    assert refreshed["resources"][1]["sha256"]!=seed["resources"][1]["sha256"]
    assert not (draft/rel).exists()
    unpublish_local(store,NS,USER,"cloned")
    assert (draft/rel/".git").is_dir()
    publish_local(store,NS,USER,"cloned")
    _,folder=current_post(store,NS,USER,"cloned")
    assert (folder/rel/".git").is_dir() and git(garden,"check-ignore",str(folder/rel))
    index["files"][0]["plates"][0]["source_stls"]=["../other.stl"]
    with pytest.raises(ValueError,match="path"):project_files.inventory(yaml.safe_dump(index))


def test_harvest_button_in_studio(studio,monkeypatch):
    store,origin,browser=studio
    parent=store.root/"gh"
    parent.mkdir()
    repo = parent/"ui-kit"
    index = make_project(repo)
    listing = {"model_name":"Adjustable clamp", "category":701, "design_type":"Original",
               "license":"CC BY-SA", "design_credits":"Fixture maker", "credit_urls":["https://example.org/design"],
               "printer":"P1S", "nozzle_diameter_mm":0.4, "material":"PLA", "filament_colour":"#00B1B7",
               "print_settings":{"layer_height_mm":0.2, "supports_enabled":False},
               "assembly":"Insert the nut.", "hardware":"Two bolts.", "hardware_urls":["https://example.org/bolts"],
               "print_profiles":[{"file":"working_2.3mf","name":"Narrow clamp","description":"Print upright."}]}
    index["makerworld"] = listing
    def save_index():
        (repo/project_files.INDEX).write_text(yaml.safe_dump(index), encoding="utf8")
    save_index()
    monkeypatch.setattr(project_files,"PROJECTS_ROOT",parent)
    monkeypatch.setattr("allotment.links.metadata",lambda url,kind:{"url":url,"kind":kind,"status":"ready"})
    page=browser.new_page()
    page.goto(f"{origin}/g/{NS}/{USER}/compose/")
    page.get_by_role("button",name="Edit GitHub repository",exact=True).click()
    page.get_by_label("GitHub repository",exact=True).fill(REPO)
    page.get_by_role("button",name="Auto-fill files").click()
    page.get_by_text("2 print files · 2 plates · 3 printed pieces",exact=False).wait_for()
    assert page.get_by_label("Title",exact=True).input_value()=="Adjustable clamp"
    assert "2 print files, 2 plates, 3 printed pieces." in page.get_by_label("Prompt notes",exact=True).input_value()
    assert page.get_by_role("combobox",name="Subcategory").input_value()=="Tools / Organizers"
    page.get_by_text("Model details and resource files",exact=True).click()
    assert page.get_by_label("Printer and nozzle",exact=True).input_value()=="P1S · 0.4 mm nozzle"
    assert page.get_by_label("Design type",exact=True).input_value()=="Original"
    assert "#00B1B7" in page.get_by_label("Filament or material",exact=True).input_value()
    assert "Supports enabled: No" in page.get_by_label("Print profile, materials and settings",exact=True).input_value()
    assert "https://example.org/bolts" in page.get_by_label("Assembly and hardware",exact=True).input_value()
    assert "https://example.org/design" in page.get_by_label("Original design or remix credits",exact=True).input_value()
    page.get_by_role("button",name="Edit License",exact=True).click()
    page.get_by_label("License",exact=True).fill("")
    page.get_by_role("button",name="Edit Title",exact=True).click()
    page.get_by_label("Title",exact=True).fill("My title")
    page.get_by_label("Use for generation",exact=True).select_option("full")
    page.get_by_role("button",name="Edit Full post (Markdown)",exact=True).click()
    page.get_by_label("Full post (Markdown)",exact=True).fill("My full article")
    listing.update(model_name="Revised clamp",printer="P2S",license="CC0",category=None)
    save_index()
    with page.expect_navigation():
        page.get_by_role("button",name="Auto-fill files").click()
    assert page.locator('input[name=keep_resources]').count()==3
    seed = store.drafts(NS,USER)[0]
    assert seed["title"]=="My title" and seed["model"]["printer"]=="P2S · 0.4 mm nozzle"
    assert "category" not in seed["model"] and "license" not in seed["model"]
    assert seed["content_mode"]=="full" and seed["full_post"]=="My full article"
    second = next(r for r in seed["resources"] if r["name"]=="working_2.3mf")
    assert second["print_profile"]=={"name":"Narrow clamp","description":"Print upright."}
    assert all("print_profile" not in r for r in seed["resources"] if r != second)
    listing["print_settings"]["layer_height_mm"]=0.3
    save_index()
    with page.expect_navigation():
        page.get_by_role("button",name="Auto-fill files").click()
    assert "Layer height mm: 0.3" in page.get_by_label("Print profile, materials and settings",exact=True).input_value()
    assert page.get_by_label("License",exact=True).input_value()==""
    page.close()
