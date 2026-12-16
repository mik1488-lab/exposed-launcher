
import json
import urllib.request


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
        if version["type"] == "release"
    ]


def get_version_info(version_id):
    request = urllib.request.Request(
        VERSION_MANIFEST_URL,
        headers={"User-Agent": "EXPOSED-LAUNCHER"}
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        manifest = json.loads(response.read().decode("utf-8"))

    for version in manifest["versions"]:
        if version["id"] == version_id:
            return version

    raise ValueError(f"Версия {version_id} не найдена")
