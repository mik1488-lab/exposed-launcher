import json
import tempfile
import unittest
from pathlib import Path

from launcher.folder_lock import FolderLock
from launcher.integrity import MeliodasShield
from launcher.versions import discover_installed_versions


class FolderLockTests(unittest.TestCase):
    def test_password_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            lock = FolderLock(Path(temp) / "folder_lock.json")
            self.assertFalse(lock.is_configured())
            lock.set_password("correct-horse-123")
            self.assertTrue(lock.is_configured())
            self.assertTrue(lock.verify("correct-horse-123"))
            self.assertFalse(lock.verify("wrong-password"))


class ModGuardTests(unittest.TestCase):
    def test_unknown_mod_is_not_trusted_and_cannot_be_locally_approved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            jar = root / "sample.jar"
            jar.write_bytes(b"sample mod bytes")
            shield = MeliodasShield(root / "approved_mods.json")
            self.assertEqual(shield.check_mod(jar), "UNREVIEWED")
            self.assertFalse(hasattr(shield, "add_mod"))

    def test_trusted_hash_is_approved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            jar = root / "sample.jar"
            jar.write_bytes(b"sample mod bytes")
            shield = MeliodasShield(root / "approved_mods.json")
            digest = shield.calculate_hash(jar)
            shield.manifest_path.write_text(
                json.dumps({"approved": {digest: {"name": "sample"}}, "blocked": {}}),
                encoding="utf-8",
            )
            self.assertEqual(shield.check_mod(jar), "APPROVED")

    def test_changed_file_becomes_unreviewed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            jar = root / "sample.jar"
            jar.write_bytes(b"sample mod bytes")
            shield = MeliodasShield(root / "approved_mods.json")
            digest = shield.calculate_hash(jar)
            shield.manifest_path.write_text(
                json.dumps({"approved": {digest: {}}, "blocked": {}}),
                encoding="utf-8",
            )
            jar.write_bytes(b"changed mod bytes")
            self.assertEqual(shield.check_mod(jar), "UNREVIEWED")


class InstalledVersionTests(unittest.TestCase):
    def test_custom_profile_is_ignored(self):
        with tempfile.TemporaryDirectory() as temp:
            versions = Path(temp) / "versions" / "my-profile"
            versions.mkdir(parents=True)
            (versions / "my-profile.json").write_text(
                json.dumps({"id": "my-profile", "type": "release"}),
                encoding="utf-8",
            )
            found = discover_installed_versions(temp, {"1.21.11"})
            self.assertEqual(found, [])

    def test_only_official_id_with_release_metadata_is_discovered(self):
        with tempfile.TemporaryDirectory() as temp:
            versions = Path(temp) / "versions" / "1.21.11"
            versions.mkdir(parents=True)
            (versions / "1.21.11.json").write_text(
                json.dumps({"id": "1.21.11", "type": "release"}),
                encoding="utf-8",
            )
            found = discover_installed_versions(temp, {"1.21.11"})
            self.assertEqual([item["id"] for item in found], ["1.21.11"])


if __name__ == "__main__":
    unittest.main()
