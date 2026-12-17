import hashlib
import json
from pathlib import Path


class ExposedGuard:
    """SHA-256 based mod policy. Unknown files are never silently trusted."""

    STATUSES = {"approved", "blocked"}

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
            raise ValueError(f"Не удалось прочитать список модов: {error}") from error
        if not isinstance(data, dict):
            raise ValueError("Файл политики модов должен содержать JSON-объект.")
        # Migrate the previous filename -> hash format.
        if "approved" not in data and "blocked" not in data:
            data = {"approved": {}, "blocked": {}}
        data.setdefault("approved", {})
        data.setdefault("blocked", {})
        for key in self.STATUSES:
            if not isinstance(data[key], dict):
                raise ValueError(f"Раздел '{key}' должен быть JSON-объектом.")
        return data

    def save_manifest(self, manifest):
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.manifest_path.with_suffix(self.manifest_path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\\n",
            encoding="utf-8",
        )
        temporary.replace(self.manifest_path)

    def add_mod(self, file_path, status, reason=""):
        if status not in self.STATUSES:
            raise ValueError("Статус должен быть 'approved' или 'blocked'.")
        path = Path(file_path)
        if path.suffix.lower() != ".jar" or not path.is_file() or path.is_symlink():
            raise ValueError("Выберите обычный файл мода с расширением .jar.")
        digest = self.calculate_hash(path)
        manifest = self.load_manifest()
        other = "blocked" if status == "approved" else "approved"
        manifest[other].pop(digest, None)
        manifest[status][digest] = {"filename": path.name, "reason": reason.strip()}
        self.save_manifest(manifest)
        return digest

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
        return [
            (path, self.check_mod(path))
            for path in sorted(directory.glob("*.jar"), key=lambda item: item.name.lower())
            if path.is_file()
        ]
