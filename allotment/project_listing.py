"""Translate the optional MakerWorld section of an OOBB plate index into seed fields."""
from pathlib import Path

from .storage import read_yaml


def text(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (str, int, float)):
        return str(value).strip().replace("\r\n", "\n")
    return ""


def lines(*values):
    parts = []
    for value in values:
        items = value if isinstance(value, list) else [value]
        parts.extend(filter(None, map(text, items)))
    return "\n".join(parts)


def category_path(value):
    choice = text(value).casefold()
    if not choice:
        return ""
    categories = read_yaml(Path(__file__).parent / "presets" / "makerworld_categories.yaml")["categories"]
    for group, branch in categories.items():
        if choice in (group.casefold(), str(branch["id"])):
            return group
        for category_id, child in branch["children"].items():
            path = f"{group} / {child}"
            if choice in (child.casefold(), path.casefold(), str(category_id)):
                return path
    return ""


def listing_defaults(listing, summary):
    if not listing:
        return {}
    if not isinstance(listing, dict):
        raise ValueError("Expected a makerworld mapping in plates.yaml.")
    name = text(listing.get("model_name"))
    nozzle = text(listing.get("nozzle_diameter_mm"))
    settings = listing.get("print_settings")
    if isinstance(settings, dict):
        settings = [f"{key.replace('_', ' ').capitalize()}: {text(value)}"
                    for key, value in settings.items() if isinstance(key, str) and text(value)]
    model = {
        "category": category_path(listing.get("category")),
        "design_type": text(listing.get("design_type")),
        "license": text(listing.get("license")),
        "attribution": lines(listing.get("design_credits"), listing.get("credit_urls")),
        "source_url": text(listing.get("original_model_url")),
        "printer": " · ".join(filter(None, (text(listing.get("printer")), f"{nozzle} mm nozzle" if nozzle else ""))),
        "material": " · ".join(filter(None, (text(listing.get(key)) for key in ("material", "filament_preset", "filament_colour")))),
        "print_settings": lines(settings),
        "assembly": lines(listing.get("assembly"), listing.get("assembly_url"), listing.get("hardware"), listing.get("hardware_urls")),
    }
    counts = (("print file", len(summary["volumes"])), ("plate", summary["plates"]),
              ("printed piece", summary["printed_pieces"]))
    inventory = ", ".join(f"{n} {label}{'s' if n != 1 else ''}" for label, n in counts)
    notes = {}
    for volume in summary["volumes"]:
        for plate in volume["plates"]:
            note = text(plate.get("notes"))
            if note:
                notes.setdefault(note, []).append(str(plate["catalogue_plate"]))
    prompt_notes = lines(name, listing.get("description"), inventory + ".")
    if notes:
        prompt_notes += "\n\n" + "\n".join(f"Plate{'s' if len(numbers) > 1 else ''} {', '.join(numbers)}: {note}"
                                          for note, numbers in notes.items())
    return {"title": name, "prompt_notes": prompt_notes,
            "model": {key: value for key, value in model.items() if value}}


def apply_defaults(post, previous, current):
    """Refresh imported values, preserving the submitted edits, including intentional clears."""
    def merge(target, before, after):
        for key in before.keys() | after.keys():
            value = text(target.get(key))
            if value == before.get(key, ""):
                if after.get(key):
                    target[key] = after[key]
                else:
                    target.pop(key, None)

    merge(post, {k:v for k,v in previous.items() if k != "model"},
                {k:v for k,v in current.items() if k != "model"})
    if previous.get("model") or current.get("model"):
        model = dict(post.get("model", {}))
        merge(model, previous.get("model", {}), current.get("model", {}))
        post["model"] = model
