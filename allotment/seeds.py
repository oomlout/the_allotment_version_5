"""Source material and resource files belonging to a seed."""
from pathlib import Path
import shutil
import uuid

from werkzeug.utils import secure_filename

from .storage import inside

MODEL_FIELDS = {
    "category": "Model category",
    "design_type": "Design type",
    "license": "License",
    "attribution": "Original design or remix credits",
    "source_url": "Original model URL (for remixes)",
    "printer": "Printer and nozzle",
    "material": "Filament or material",
    "print_settings": "Print profile, materials and settings",
    "assembly": "Assembly and hardware",
}
FILE_TYPES = {
    "3mf": {".3mf"},
    "model": {".stl", ".obj", ".step", ".stp", ".f3d", ".scad", ".blend", ".iges", ".igs"},
    "support": {".pdf", ".md", ".txt", ".csv", ".svg", ".dxf", ".zip"},
}


def seed_fields(form):
    if "content_mode" not in form:
        return {}
    mode = form["content_mode"]
    if mode not in {"notes", "full"}:
        raise ValueError("Choose prompt notes or a full post.")
    return {
        "title": form.get("title", "").strip(),
        "content_mode": mode,
        "prompt_notes": form.get("prompt_notes", "").strip(),
        "full_post": form.get("full_post", "").strip(),
        "model": {key: form["model_"+key].strip() for key in MODEL_FIELDS if form.get("model_"+key, "").strip()},
    }


def validate_resources(uploads):
    result = []
    for upload in uploads:
        if not upload or not upload.filename:
            continue
        name = secure_filename(upload.filename)
        role = next((key for key, extensions in FILE_TYPES.items() if Path(name).suffix.lower() in extensions), None)
        if not role:
            raise ValueError(f"Unsupported resource type: {name}. Use a model, print profile, document or ZIP.")
        result.append((upload, name, role))
    return result


def resource_path(folder, filename):
    relative = Path(filename).relative_to("resources")
    return inside(folder / "resources", relative)


def copy_resources(post, source, target):
    for resource in post.get("resources", []):
        origin = resource_path(source, resource["file"])
        dest = resource_path(target, resource["file"])
        if origin != dest:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, dest)


def prune_resources(folder, before, after):
    """Remove only resource files dropped from this folder's committed manifest."""
    retained = {r["file"] for r in after.get("resources", [])}
    for resource in (before or {}).get("resources", []):
        filename = resource["file"]
        if filename not in retained and Path(filename).parts[:1] == ("resources",):
            resource_path(folder, filename).unlink(missing_ok=True)


def save_resources(folder, published, existing, keep, uploads, roles):
    resources = [dict(r) for r in existing if keep is None or r["file"] in keep]
    for resource in resources:
        role = roles.get(resource["file"])
        if role is not None:
            if Path(resource["name"]).suffix.lower() != ".3mf" or role not in {"3mf","model","print_profile"}:
                raise ValueError("Choose a valid 3MF file role.")
            resource["role"] = role
    missing = [r for r in resources if not resource_path(folder, r["file"]).is_file()]
    copy_resources({"resources": missing}, published, folder)
    for upload, name, role in uploads:
        file = f"resources/{uuid.uuid4().hex[:12]}/{name}"
        target = inside(folder, file)
        target.parent.mkdir(parents=True, exist_ok=True)
        upload.save(target)
        resources.append({"name": name, "file": file, "role": role})
    return resources
