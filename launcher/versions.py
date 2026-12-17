import hashlib
import json
import urllib.request
from pathlib import Path


VERSION_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"


def _download_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Meliodas-Launcher"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def _download_manifest():
    return _download_json(VERSION_MANIFEST_URL)


def get_versions():
    """Return only release IDs published in Mojang's official version manifest."""
    manifest = _download_manifest()
    return [
        item["id"] for item in manifest.get("versions", [])
        if item.get("type") == "release" and isinstance(item.get("id"), str)
    ]


def get_version_info(version_id):
    manifest = _download_manifest()
    for item in manifest.get("versions", []):
        if item.get("id") == version_id and item.get("type") == "release":
            return item
    raise ValueError(f"Версия {version_id} отсутствует в официальном списке релизов Mojang.")


def _sha1(path):
    digest = hashlib.sha1()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_official_installation(game_directory, version_id):
    """Verify local version JSON and client JAR against Mojang-published SHA-1 values."""
    info = get_version_info(version_id)
    version_dir = Path(game_directory) / "versions" / version_id
    metadata_path = version_dir / f"{version_id}.json"
    client_path = version_dir / f"{version_id}.jar"

    if not metadata_path.is_file() or metadata_path.is_symlink():
        raise ValueError("Официальный файл версии отсутствует. Переустановите версию.")
    if not info.get("sha1") or _sha1(metadata_path) != info["sha1"]:
        raise ValueError("Файл версии изменён или не совпадает с Mojang. Удалите версию и установите заново.")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("id") != version_id or metadata.get("type") != "release":
        raise ValueError("Метаданные версии не соответствуют официальному релизу.")
    client = metadata.get("downloads", {}).get("client", {})
    expected_client_hash = client.get("sha1")
    if not expected_client_hash or not client_path.is_file() or client_path.is_symlink():
        raise ValueError("Официальный клиентский JAR отсутствует. Переустановите версию.")
    if _sha1(client_path) != expected_client_hash:
        raise ValueError("Клиентский JAR изменён. Удалите версию и установите заново.")
    return True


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
