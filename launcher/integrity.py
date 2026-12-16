
import hashlib
import json
from pathlib import Path


class ExposedGuard:
    def __init__(self, manifest_path):
        self.manifest_path = Path(manifest_path)

    def calculate_hash(self, file_path):
        sha = hashlib.sha256()

        with open(file_path, "rb") as file:
            for chunk in iter(
                lambda: file.read(1024 * 1024), b""
            ):
                sha.update(chunk)

        return sha.hexdigest()

    def load_manifest(self):
        if not self.manifest_path.exists():
            raise FileNotFoundError("Manifest not found")

        return json.loads(
            self.manifest_path.read_text(encoding="utf-8")
        )

    def check_mod(self, file_path):
        file_path = Path(file_path)

        if file_path.suffix.lower() != ".jar":
            return "BLOCKED"

        if not file_path.is_file() or file_path.is_symlink():
            return "BLOCKED"

        manifest = self.load_manifest()
        expected = manifest.get(file_path.name)

        if not expected:
            return "BLOCKED"

        actual = self.calculate_hash(file_path)

        if actual != expected:
            return "MODIFIED"

        return "APPROVED"
