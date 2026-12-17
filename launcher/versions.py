import json
import urllib.request
from pathlib import Path


VERSION_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"


def _download_manifest():
    request = urllib.request.Request(
        VERSION_MANIFEST_URL,
        headers={"User-Agent": "Meliodas-Launcher"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def get_versions():
    """Return only release IDs published in Mojang's official version manifest."""
    manifest = _download_manifest()
    return [
        item["id"]
        for item in manifest.get("versions", [])
        if item.get("type") == "release" and isinstance(item.get("id"), str)
    ]


def get_version_info(version_id):
    manifest = _download_manifest()
    for item in manifest.get("versions", []):
        if item.get("id") == version_id and item.get("type") == "release":
            return item
    raise ValueError(f"Версия {version_id} отсутствует в официальном списке релизов Mojang.")


def discover_installed_versions(game_directory, allowed_versions=None):
    """List only official release IDs; ignore custom profiles and snapshots."""
    versions_dir = Path(game_directory) / "versions"
    if not versions_dir.is_dir():
        return []
    if allowed_versions is None:
        allowed_versions = set(get_versions())
    else:
        allowed_versions = set(allowed_versions)

    found = []
    for version_id in sorted(allowed_versions):
        version_dir = versions_dir / version_id
        metadata_file = version_dir / f"{version_id}.json"
        if not version_dir.is_dir() or version_dir.is_symlink():
            continue
        if not metadata_file.is_file() or metadata_file.is_symlink():
            continue
        try:
            metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if metadata.get("id") == version_id and metadata.get("type") == "release":
            found.append({"id": version_id, "type": "release", "path": str(version_dir)})
    return found
