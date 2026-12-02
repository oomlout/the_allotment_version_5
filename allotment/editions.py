"""Long-form editorial drafts, independent of short-form preparation receipts."""
import json
import zipfile
from tempfile import SpooledTemporaryFile

from markdown_it import MarkdownIt
from .storage import inside, read_yaml, write_yaml
from .translations import private_folder
from .seeds import MODEL_FIELDS
from .tags import tag_name
from .project_files import description


EDITIONS = {
    "medium": ("Story", "long", "https://medium.com/new-story"),
    "patreon": ("Creator post", "long", "https://www.patreon.com/create"),
    "makerworld": ("Model listing", "resources", "https://makerworld.com/en"),
}
DETAIL_FIELDS = {
    "medium": {},
    "patreon": {"audience": "Audience or membership tier"},
    "makerworld": MODEL_FIELDS,
}
FORMATS = {"short", "long", "resources", "all"}
markdown = MarkdownIt("commonmark", {"html": False}).disable("image")


def edition_keys(destinations, mode):
    return [k for k in destinations if k in EDITIONS and mode in ("all", EDITIONS[k][1])]


def available_files(post):
    return {a["file"]: a for a in [*post.get("resources", []), *post.get("attachments", [])]}


def defaults(key, post, tag_names=()):
    return {
        "title": post.get("title", ""), "post_long": post.get("full_post", "") if post.get("content_mode") == "full" else "",
        "tags": list(tag_names),
        "images": [a["file"] for a in post.get("attachments", []) if a["type"] == "image"],
        "extra_files": [] if key == "medium" else [a["file"] for a in post.get("resources", [])],
        "details": dict(post.get("model", {})) if key == "makerworld" else {},
    }


def validate(key, entry, post):
    if key not in EDITIONS or not isinstance(entry, dict):
        raise ValueError("Unknown long-form edition.")
    result = {}
    for field in ("title", "post_long"):
        value = entry.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key} needs a title and a Markdown body.")
        result[field] = value.strip()
    allowed = defaults(key, post)
    for field in ("tags", "images", "extra_files"):
        values = entry.get(field, [])
        if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError(f"Invalid {key} {field}.")
        if field != "tags" and set(values) - set(allowed[field]):
            raise ValueError(f"Choose {key} {field} from this seed.")
        result[field] = list(dict.fromkeys(v.strip() for v in values))
    result["tags"] = list(dict.fromkeys(tag_name(v) for v in result["tags"]))
    details = entry.get("details", allowed["details"])
    if not isinstance(details, dict) or set(details) - set(DETAIL_FIELDS[key]) or any(not isinstance(v,str) for v in details.values()):
        raise ValueError(f"Invalid {key} platform details.")
    result["details"] = {field: value.strip() for field,value in details.items() if value.strip()}
    cover = entry.get("cover") or next(iter(result["images"]), "")
    if cover and cover not in result["images"]:
        raise ValueError("Include the selected cover in this edition’s images.")
    result["cover"] = cover
    result["post_long"] = description(result["post_long"],post,result["extra_files"])
    if post.get("github_repo"):
        result["github_repo"] = post["github_repo"]
    return result


def path(store, ns, user, post_id):
    return private_folder(store, ns, user, post_id) / "editions.yaml"


def read(store, ns, user, post_id):
    return read_yaml(path(store, ns, user, post_id))


def for_editing(entries, post):
    """Keep selected repository paths when a refresh changes the snapshot hashes."""
    latest = {r['repo_path']:r['file'] for r in post.get('resources',[]) if r.get('repo_path')}
    for entry in entries.values():
        if entry.get('github_repo') != post.get('github_repo') or not latest:
            continue
        selected = []
        for filename in entry.get('extra_files',[]):
            if filename.startswith('resources/oobb/'):
                replacement=latest.get(filename.split('/',3)[-1])
                if replacement:selected.append(replacement)
            else:
                selected.append(filename)
        entry['extra_files'] = selected
        entry['post_long'] = description(entry['post_long'],post,selected)
    return entries


def update(store, ns, user, post_id, entries, revision):
    file = path(store, ns, user, post_id)
    current = read_yaml(file)
    current.update({key: {**entry, "source_revision": revision} for key, entry in entries.items()})
    write_yaml(file, current)


def packet(key, entry, post, folder):
    data = validate(key, entry, post)
    assets = available_files(post)
    manifest = {"platform": key, "format": EDITIONS[key][0], "seed_id": post["id"], **data}
    filenames = {f: assets[f].get("repo_path",f) for f in data["images"] + data["extra_files"]}
    manifest["extra_files"] = [filenames[f] for f in data["extra_files"]]
    manifest["resources"] = [{**assets[f],"file":filenames[f]} for f in data["extra_files"]]
    if post.get("github_repo"):
        manifest["github_repo"] = post["github_repo"]
    if key == "makerworld":
        manifest["model"] = data["details"]
    buffer = SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("post.md", "# " + data["title"] + "\n\n" + data["post_long"] + "\n")
        archive.writestr("post.html", markdown.render(data["post_long"]))
        archive.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        for filename in data["images"] + data["extra_files"]:
            archive.write(inside(folder, assets[filename]["file"]), filenames[filename])
    buffer.seek(0)
    return buffer
