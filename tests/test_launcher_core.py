import json
import tempfile
import unittest
from pathlib import Path

from launcher.integrity import ExposedGuard
from launcher.versions import discover_installed_versions


class ModGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manifest = self.root / "approved_mods.json"
        self.jar = self.root / "sample.jar"
        self.jar.write_bytes(b"sample mod bytes")
        self.guard = ExposedGuard(self.manifest)

    def tearDown(self):
        self.temp.cleanup()

    def test_unknown_mod_is_unreviewed(self):
        self.assertEqual(self.guard.check_mod(self.jar), "UNREVIEWED")

    def test_approved_mod_is_approved(self):
        self.guard.add_mod(self.jar, "approved")
        self.assertEqual(self.guard.check_mod(self.jar), "APPROVED")

    def test_blocked_mod_is_blocked(self):
        self.guard.add_mod(self.jar, "blocked", "test")
        self.assertEqual(self.guard.check_mod(self.jar), "BLOCKED")

    def test_changed_file_becomes_unreviewed(self):
        self.guard.add_mod(self.jar, "approved")
        self.jar.write_bytes(b"changed mod bytes")
        self.assertEqual(self.guard.check_mod(self.jar), "UNREVIEWED")

    def test_policy_is_hash_based_not_filename_based(self):
        self.guard.add_mod(self.jar, "approved")
        renamed = self.root / "renamed.jar"
        renamed.write_bytes(self.jar.read_bytes())
        self.assertEqual(self.guard.check_mod(renamed), "APPROVED")


class InstalledVersionTests(unittest.TestCase):
    def test_discovers_profile_from_versions_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            versions = Path(temp) / "versions" / "my-profile"
            versions.mkdir(parents=True)
            (versions / "my-profile.json").write_text(
                json.dumps({"id": "my-profile", "type": "release"}),
                encoding="utf-8",
            )
            found = discover_installed_versions(temp)
            self.assertEqual([item["id"] for item in found], ["my-profile"])


if __name__ == "__main__":
    unittest.main()
