import json
import urllib.request
from pathlib import Path


VERSION_MANIFEST_URL = (
    "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
)


def get_versions():
    request = urllib.request.Request(
        VERSION_MANIFEST_URL,
        headers={"User-Agent": "EXPOSED-LAUNCHER"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        manifest = json.loads(response.read().decode("utf-8"))
    return [
        version["id"]
        for version in manifest["versions"]
        if version.get("type") == "release"
    ]


def get_version_info(version_id):
    request = urllib.request.Request(
        VERSION_MANIFEST_URL,
        headers={"User-Agent": "EXPOSED-LAUNCHER"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        manifest = json.loads(response.read().decode("utf-8"))
    for version in manifest["versions"]:
        if version.get("id") == version_id:
            return version
    raise ValueError(f"Версия {version_id} не найдена")


def discover_installed_versions(game_directory):
    """Discover vanilla and mod-loader profiles in the standard versions folder."""
    versions_dir = Path(game_directory) / "versions"
    found = []
    if not versions_dir.is_dir():
        return found
    for version_dir in sorted(versions_dir.iterdir(), key=lambda item: item.name.lower()):
        if not version_dir.is_dir() or version_dir.is_symlink():
            continue
        metadata_file = version_dir / f"{version_dir.name}.json"
        if not metadata_file.is_file():
            continue
        try:
            metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        version_id = metadata.get("id")
        if isinstance(version_id, str) and version_id == version_dir.name:
            found.append({
                "id": version_id,
                "type": metadata.get("type", "custom"),
                "path": str(version_dir),
            })
    return found
