from copy import deepcopy

SCHEMA_VERSION = 2

def upgrade_profile(profile):
    """Add role-based LoRA fields without deleting legacy settings."""
    data = deepcopy(profile)

    roles = data.get("lora_roles")
    if not isinstance(roles, dict):
        roles = {}

    defaults = {
        "face": {
            "enabled": False,
            "file": "",
            "base_model": "SDXL 1.0",
            "trigger": "",
            "model_strength": 0.8,
            "clip_strength": 0.8,
        },
        "body": {
            "enabled": False,
            "file": "",
            "base_model": "SDXL 1.0",
            "trigger": "",
            "model_strength": 0.8,
            "clip_strength": 0.8,
        },
        "style": {
            "enabled": False,
            "file": "",
            "base_model": "SDXL 1.0",
            "trigger": "",
            "model_strength": 0.6,
            "clip_strength": 0.6,
        },
    }

    for role, settings in defaults.items():
        current = roles.get(role)
        if not isinstance(current, dict):
            current = {}
        roles[role] = {**settings, **current}

    data["lora_roles"] = roles
    data["schema_version"] = max(
        int(data.get("schema_version", 1) or 1),
        SCHEMA_VERSION
    )
    return data
