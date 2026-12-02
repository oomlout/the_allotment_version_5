"""Harvest a GitHub project and its published OOBB print inventory."""
import hashlib
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import time
from tempfile import TemporaryDirectory
import zipfile

import yaml
from .links import github_url
from .project_listing import listing_defaults
from .storage import inside

SUMMARY = "output/project_summary"
INDEX = SUMMARY + "/plates.yaml"
MAX_FILE = 250 * 1024 * 1024
PROJECTS_ROOT = Path("C:/gh") if os.name == "nt" else None
CHECKOUT_DIR = ".project-checkouts"


def repository_file(path):
    if not isinstance(path, str) or not path or "\\" in path or PureWindowsPath(path).drive:
        raise ValueError("Invalid repository file path.")
    for part in path.split("/"):
        if part in {"", ".", ".."} or part.lower() == ".git" or any(c in part for c in ':*?"<>|') or PureWindowsPath(part).is_reserved() or part.endswith((".", " ")):
            raise ValueError("Invalid repository file path.")
    return path


def git_info(root, *args):
    cmd = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10)
    return cmd.stdout.strip() if cmd.returncode == 0 else ""


def matches_origin(candidate, repository):
    if not (candidate / ".git").exists():return False
    remote = git_info(candidate, "config", "--get", "remote.origin.url")
    remote = re.sub(r"^(?:git@github\.com:|ssh://git@github\.com/)", "https://github.com/", remote)
    return remote.rstrip("/").removesuffix(".git").casefold() == repository.casefold()


def local_checkout(parent, repository):
    named = parent / repository.rsplit("/", 1)[1]
    if matches_origin(named, repository):
        return named.resolve()
    if parent.is_dir():
        for candidate in parent.iterdir():
            if candidate != named and matches_origin(candidate, repository):
                return candidate.resolve()
    return None


def ignore_checkouts(folder):
    folder.mkdir(parents=True, exist_ok=True)
    ignore = folder / ".gitignore"
    line = ("/" + CHECKOUT_DIR + "/").encode()
    content = ignore.read_bytes() if ignore.exists() else b""
    if line not in content.splitlines():
        with ignore.open("ab") as target:
            if content and not content.endswith(b"\n"):target.write(b"\n")
            target.write(line + b"\n")


def move_checkout(source, target):
    # On Windows a newly populated .git directory can remain briefly in use.
    for attempt in range(10):
        try:
            source.rename(target)
            return
        except PermissionError as error:
            if attempt == 9:
                raise ValueError("Windows is still using the project checkout. Close files open inside it and retry.") from error
            time.sleep(min(0.1 * 2**attempt, 1))


def transfer_checkouts(source, target):
    cache = source / CHECKOUT_DIR
    if source != target and cache.exists():
        ignore_checkouts(target)
        move_checkout(cache,target / CHECKOUT_DIR)


def checkout_git(*args):
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", timeout=300,
                                env={**os.environ, "GIT_TERMINAL_PROMPT":"0","GCM_INTERACTIVE":"Never"})
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Could not finish the GitHub checkout. Check Git and the connection, then retry Auto-fill files.") from error
    if result.returncode:
        raise ValueError("Git could not update the project's checkout. " + result.stderr.strip()[-420:])


def checkout_for(repository, parent, folder):
    local = local_checkout(parent, repository)
    if local:return local, "local checkout"
    ignore_checkouts(folder)
    cache = inside(folder, CHECKOUT_DIR)
    project = repository.removeprefix("https://github.com/").lower()
    target = inside(cache, repository_file(project))
    if target.exists():
        if not matches_origin(target, repository):
            raise ValueError("The saved project checkout has a different Git origin.")
        checkout_git("-C", str(target), "pull", "--ff-only", "origin", "HEAD")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            new = Path(tmp) / "checkout"
            longpaths = ("-c","core.longpaths=true") if os.name=="nt" else ()
            checkout_git("clone", *longpaths, "--depth", "1", "--single-branch", "--", repository, str(new))
            move_checkout(new,target)
    return target, "seed checkout"


def inventory(raw):
    try:
        manifest = yaml.safe_load(raw)
    except yaml.YAMLError as error:
        raise ValueError("Could not read the OOBB plates.yaml index.") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list) or not manifest["files"]:
        raise ValueError("Expected a files list in plates.yaml.")
    files = [(INDEX, "plate_index")]
    stls = {}
    volumes = []
    total = pieces = 0
    for number, group in enumerate(manifest["files"], 1):
        name = "working.3mf" if number == 1 else f"working_{number}.3mf"
        if not isinstance(group, dict) or group.get("file") != name:
            raise ValueError(f"Expected {name} in plates.yaml catalogue order.")
        plates = group.get("plates")
        if not isinstance(plates, list) or not 1 <= len(plates) <= 9:
            raise ValueError(f"{name} must list one to nine plates.")
        files.append((f"{SUMMARY}/{name}", "print_profile"))
        for local, plate in enumerate(plates, 1):
            total += 1
            if not isinstance(plate, dict) or plate.get("plate") != local or plate.get("catalogue_plate") != total:
                raise ValueError(f"Unexpected plate numbering in {name}.")
            count = plate.get("printed_pieces")
            if any(not isinstance(plate.get(key), str) or not plate[key].strip() for key in ("name","part_id")):
                raise ValueError(f"Missing design name or part ID on catalogue plate {total}.")
            if type(count) is not int or count < 1 or not isinstance(plate.get("source_stls"), list) or not plate["source_stls"]:
                raise ValueError(f"Missing print inventory for catalogue plate {total}.")
            pieces += count
            for path in plate["source_stls"]:
                if not repository_file(path).lower().endswith(".stl"):
                    raise ValueError("A source STL must have the .stl extension.")
                stls[path] = "model"
        volumes.append({"file":name,"plates":[{k:p.get(k,"") for k in ("plate","catalogue_plate","name","part_id","printed_pieces","source_stls","notes")} for p in plates]})
    if total != manifest.get("total_plates"):
        raise ValueError("Catalogue plate count differs from plates.yaml.")
    summary = {"project": manifest.get("project", ""), "volumes": volumes, "plates": total, "printed_pieces": pieces}
    return files, stls, summary, manifest.get("makerworld") or {}


def harvest(repository, parent, stage, include_stls=False, *, cache_folder):
    repository = github_url(repository)
    if not repository or any(part in {".",".."} for part in repository.split("/")[-2:]):
        raise ValueError("Enter the project's GitHub repository.")
    root, source_type = checkout_for(repository, parent, cache_folder)
    revision = git_info(root, "rev-parse", "HEAD")

    def read(path, limit, optional=False):
        repository_file(path)
        location = inside(root, path)
        if not location.is_file():
            if optional:return None
            raise ValueError(f"Project file missing: {path}")
        if location.stat().st_size > limit:raise ValueError(f"Project file too large: {path}")
        return location.read_bytes()

    readme = None
    for name in ("README.md","readme.md","README.rst","README"):
        readme = read(name, 4_000_000, optional=True)
        if readme is not None:break
    readme_text = readme.decode("utf-8-sig", errors="replace") if readme else ""
    source = {"repository": repository, "source": source_type, "commit": revision,
              "readme": readme_text[:16000], "readme_truncated": len(readme_text) > 16000}
    if root:
        source["local_changes"] = bool(git_info(root,"status","--porcelain","--","README.md",SUMMARY))
    raw = read(INDEX, 4_000_000, optional=True)
    if raw is None:return source, []
    files, stls, summary, listing = inventory(raw)
    source.update(summary=summary, include_stls=include_stls)
    defaults = listing_defaults(listing, summary)
    if defaults:
        source["field_defaults"] = defaults
    profiles = listing.get("print_profiles") or []
    if not isinstance(profiles, list):
        raise ValueError("Expected a list of MakerWorld print_profiles in plates.yaml.")
    by_name = {}
    for profile in profiles:
        if not isinstance(profile, dict) or not isinstance(profile.get("file"), str):
            raise ValueError("Each MakerWorld print profile needs a 3MF filename.")
        by_name[profile["file"]] = {key: profile[key].strip() for key in ("name", "description")
                                    if isinstance(profile.get(key), str) and profile[key].strip()}
    if include_stls:files.extend(stls.items())
    resources = []
    for path, role in files:
        data = raw if path == INDEX else read(path, MAX_FILE)
        if data.startswith(b"version https://git-lfs.github.com/spec/"):
            raise ValueError(f"{path} is a Git LFS pointer. Download the project files into the local checkout and refresh.")
        digest = hashlib.sha256(data).hexdigest()
        filename = f"resources/oobb/{digest}/{path}"
        dest = inside(stage, filename)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if role == "print_profile" and not zipfile.is_zipfile(dest):
            raise ValueError(f"{path} is not a 3MF archive. Check the project export or Git LFS checkout.")
        resources.append({"file":filename,"name":PurePosixPath(path).name,"role":role,"repo_path":path,
                          "repository":repository,"sha256":digest})
        if role == "print_profile" and by_name.get(resources[-1]["name"]):
            resources[-1]["print_profile"] = by_name[resources[-1]["name"]]
    return source, resources


def with_repository(body, repository):
    if not repository:
        return body
    url = re.escape(repository)
    if re.search(r"(?:\]\(|<)" + url + r"(?:[)/>#?]|$)", body):
        return body
    bare = re.compile(r"(?<!\S)" + url + r"(?=\s|$|[.,;:](?:\s|$))")
    if bare.search(body):
        return bare.sub(lambda m: "<"+m.group()+">", body)
    return body.rstrip() + "\n\nUpdated project files: <" + repository + ">"


INVENTORY_HEADING = "## Print files and included parts"


def description(body, post, selected_files):
    """Replace the managed Markdown section when an edition's file selection changes."""
    source = post.get("project_source", {})
    summary = source.get("summary", {})
    if summary:
        generated = (r"(?m)^" + re.escape(INVENTORY_HEADING) +
                     r"[ \t]*\r?\n(?:(?:### working(?:_\d+)?\.3mf|- Plate \d+: [^\n]+ \(\d+ printed pieces?\)(?: · [^\n]+)?)?[ \t]*(?:\r?\n|$))*")
        body = re.sub(generated, "", body).strip()
    body = with_repository(body, post.get("github_repo", ""))
    selected = {r["repo_path"] for r in post.get("resources", []) if r["file"] in selected_files and r.get("repo_path")}
    sections = []
    for volume in summary.get("volumes", []):
        if SUMMARY + "/" + volume["file"] not in selected:continue
        sections.append("### " + volume["file"] + "\n")
        for plate in volume["plates"]:
            name = " ".join(plate["name"].split())
            name = re.sub(r"([\\`*_\[\]<>])", r"\\\1", name)
            n = plate["printed_pieces"]
            part_id = " ".join(plate["part_id"].split()).replace("`", "'")
            sections.append(f"- Plate {plate['plate']}: {name} ({n} printed {'piece' if n == 1 else 'pieces'}) · `{part_id}`")
        sections.append("")
    return body + "\n\n" + INVENTORY_HEADING + "\n\n" + "\n".join(sections).rstrip() if sections else body


def harvest_into(repository, parent, folder, include_stls, cache_folder):
    from .seeds import copy_resources
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        source, entries = harvest(repository, parent, stage, include_stls, cache_folder=cache_folder)
        copy_resources({"resources": entries}, stage, folder)
        return source, entries
