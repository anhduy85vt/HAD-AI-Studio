import json
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "character_profiles"
PROFILES = ROOT / "profiles"
VERSIONS = ROOT / "versions"
REFERENCES = ROOT / "references"

for folder in (PROFILES, VERSIONS, REFERENCES):
    folder.mkdir(parents=True, exist_ok=True)


def _filename(name):
    name = Path(str(name)).name
    if not name.lower().endswith(".json"):
        name += ".json"
    if not name or name in (".json",):
        raise ValueError("Invalid character name")
    return name


def list_profiles():
    return sorted(p.stem for p in PROFILES.glob("*.json"))


def load_profile(name):
    path = PROFILES / _filename(name)
    if not path.is_file():
        matches = [f for f in PROFILES.glob("*.json") if f.stem.strip().casefold() == str(name).strip().removesuffix(".json").casefold()]
        if matches:
            path = matches[0]
        else:
            raise FileNotFoundError(path)
    return json.loads(path.read_text(encoding="utf-8"))


def save_profile(name, data):
    if not isinstance(data, dict):
        raise TypeError("Profile must be a JSON object")

    # Apply the current character schema whenever a profile is saved.
    from character_schema import upgrade_profile
    data = upgrade_profile(data)

    filename = _filename(name)
    path = PROFILES / filename

    # Snapshot the existing profile before overwriting it.
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        history = VERSIONS / path.stem
        history.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, history / f"{stamp}.json")

    temp = path.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    temp.replace(path)
    return str(path)


def list_versions(name):
    history = VERSIONS / Path(_filename(name)).stem
    if not history.exists():
        return []
    return sorted(p.name for p in history.glob("*.json"))


def restore_version(name, version):
    filename = _filename(name)
    history = VERSIONS / Path(filename).stem
    source = history / Path(version).name

    if not source.is_file() or source.parent != history:
        raise FileNotFoundError(source)

    # Save current state as a version before restoring.
    current = PROFILES / filename
    if current.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        history.mkdir(parents=True, exist_ok=True)
        shutil.copy2(current, history / f"{stamp}.json")

    data = json.loads(source.read_text(encoding="utf-8"))
    save_profile(filename, data)
    return str(current)


def delete_profile(name):
    path = PROFILES / _filename(name)
    if not path.is_file():
        matches = [p for p in PROFILES.glob("*.json") if p.stem.strip().casefold() == str(name).strip().removesuffix(".json").casefold()]
        if not matches:
            raise FileNotFoundError(path)
        path = matches[0]
    # Keep the current profile as a recoverable version before deletion.
    history = VERSIONS / path.stem
    history.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    shutil.copy2(path, history / f"deleted_{stamp}.json")
    path.unlink()
    return True


def profile_summary(name):
    data = load_profile(name)
    return {
        "name": str(name).strip(),
        "schema_version": data.get("schema_version", 1),
        "versions": list_versions(name),
        "lora_roles": data.get("lora_roles", {}),
    }
