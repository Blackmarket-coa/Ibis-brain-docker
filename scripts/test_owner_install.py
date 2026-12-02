import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import install_owner_dispatch as installer
import owner_review_worker as common


class InstallerTests(unittest.TestCase):
    def test_connector_upgrade_requires_exact_inspected_suffix(self):
        old = b"# IBIS_OWNER_FOLLOWUPS_V1\nold fixture\n"
        source = b"original connector\n" + old
        with patch.object(installer, "OLD_ROUTES", common.sha(old)), patch("builtins.compile"):
            desired = installer.app_update(source, b"new fixture\n")
            self.assertEqual(desired, b"original connector\nnew fixture\n")
            with self.assertRaisesRegex(ValueError, "changed"):
                installer.app_update(source + b"drift", b"replacement")
            with self.assertRaisesRegex(ValueError, "Expected"):
                installer.app_update(source.replace(b"_V1", b"_V2"), b"replacement")

    def test_atomic_publish_preserves_permissions(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "service.py"
            path.write_text("original")
            path.chmod(0o600)
            installer.publish(path, b"replacement")
            self.assertEqual(path.read_bytes(), b"replacement")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual([p.name for p in Path(directory).iterdir()], ["service.py"])


if __name__ == "__main__":
    unittest.main()
