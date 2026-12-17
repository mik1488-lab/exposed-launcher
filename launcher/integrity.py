import hashlib
import json
from pathlib import Path


class MeliodasShield:
    """Fail-closed SHA-256 mod allowlist. Users cannot approve arbitrary JARs."""

    def __init__(self, manifest_path):
        self.manifest_path = Path(manifest_path)

    @staticmethod
    def calculate_hash(file_path):
        digest = hashlib.sha256()
        with Path(file_path).open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def load_manifest(self):
        if not self.manifest_path.exists():
            return {"approved": {}, "blocked": {}}
        try:
            data = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"Не удалось прочитать каталог модов: {error}") from error
        if not isinstance(data, dict):
            raise ValueError("Каталог модов повреждён.")
        approved = data.get("approved", {})
        blocked = data.get("blocked", {})
        if not isinstance(approved, dict) or not isinstance(blocked, dict):
            raise ValueError("Каталог модов имеет неверный формат.")
        return {"approved": approved, "blocked": blocked}

    def check_mod(self, file_path):
        path = Path(file_path)
        if path.suffix.lower() != ".jar" or not path.is_file() or path.is_symlink():
            return "BLOCKED"
        digest = self.calculate_hash(path)
        manifest = self.load_manifest()
        if digest in manifest["blocked"]:
            return "BLOCKED"
        if digest in manifest["approved"]:
            return "APPROVED"
        return "UNREVIEWED"

    def scan_mods(self, mods_directory):
        directory = Path(mods_directory)
        if not directory.exists():
            return []
        if not directory.is_dir() or directory.is_symlink():
            raise ValueError("Папка mods имеет недопустимый тип.")
        results = []
        for path in sorted(directory.iterdir(), key=lambda item: item.name.lower()):
            if path.is_symlink() or not path.is_file():
                results.append((path, "BLOCKED"))
            elif path.suffix.lower() == ".jar":
                results.append((path, self.check_mod(path)))
            else:
                results.append((path, "BLOCKED"))
        return results


# Backwards-compatible import for older internal code.
ExposedGuard = MeliodasShield
