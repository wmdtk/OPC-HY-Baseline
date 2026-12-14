import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import opc_baseline as app


class BaselineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.doc = self.root / "doc.txt"
        self.doc.write_bytes(b"hello\r\n")
        self.data = self.root / "raw.bin"
        self.data.write_bytes(b"\xff\r\n")
        self.manifest = self.root / "baseline.json"
        self.selection = ["--text", "doc.txt", "--binary", "raw.bin"]

    def cli(self, status, action, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            actual = app.main(
                [action, str(self.manifest), "--root", str(self.root), *args]
            )
        self.assertEqual(actual, status, out.getvalue())
        return out.getvalue()

    def create(self):
        return self.cli(0, "create", *self.selection)

    def test_checkout_and_binary_drift(self):
        self.create()
        self.doc.write_bytes(b"hello\n")
        self.assertIn("2/2", self.cli(0, "verify"))
        self.data.write_bytes(b"\xff\n")
        self.assertIn("raw.bin", self.cli(1, "verify"))

    def test_all_failures_reported(self):
        self.create()
        self.doc.write_text("new")
        self.data.unlink()
        output = self.cli(1, "verify")
        self.assertIn("FAIL doc.txt", output)
        self.assertIn("FAIL raw.bin", output)

    def test_large_utf8(self):
        text = "a" * (app.BLOCK - 1) + "\r\n" + "你" * app.BLOCK + "\n"
        self.doc.write_bytes(text.encode())
        expected = hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()
        self.assertEqual(app.fingerprint(self.doc, "text"), expected)

    def test_invalid_text(self):
        for data in [b"\r", b"a\r\nb\nc\rd", b"\xff", b"truncated\xe4"]:
            with self.subTest(data=data):
                self.doc.write_bytes(data)
                self.cli(2, "create", "--text", "doc.txt")
                self.assertFalse(self.manifest.exists())

    def test_repeatable_and_exclusive(self):
        self.create()
        original = self.manifest.read_bytes()
        self.cli(2, "create", "--binary", "raw.bin")
        self.assertEqual(self.manifest.read_bytes(), original)
        self.manifest.unlink()
        self.cli(0, "create", "--binary", "raw.bin", "--text", "doc.txt")
        self.assertEqual(self.manifest.read_bytes(), original)

    def test_external_pin(self):
        pin = self.create().split()[-1]
        self.cli(0, "verify", "--pin", pin)
        self.doc.write_bytes(b"edited")
        self.manifest.unlink()
        self.create()
        self.assertIn("SHA-256", self.cli(2, "verify", "--pin", pin))

    def test_portable_paths(self):
        for path in [
            "",
            "/a",
            "..",
            "../a",
            "./a",
            "a//x",
            "x/",
            "a/../b",
            "a\\b",
            "C:/x",
            "x:stream",
            "nul.txt",
            "aux",
            "COM1",
            "a.",
        ]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                app.checked_paths([path])

    def test_collisions(self):
        for paths in [[], ["a", "A"], ["é", "e\u0301"], ["a", "a"]]:
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                app.checked_paths(paths)
        self.cli(2, "create", "--binary", "doc.txt", "--text", "doc.txt")

    def test_invalid_manifests(self):
        self.create()
        valid = json.loads(self.manifest.read_bytes())
        bad = [b"[]", b"{", b'{"k":1,"k":2}', b"\xff", b"null"]
        for files in [
            {},
            [],
            {"../escape": {}},
            {"doc.txt": None},
            {"file": {"mode": "text", "sha256": "short"}},
            {"file": {"mode": "other", "sha256": "0" * 64}},
        ]:
            bad.append(json.dumps({**valid, "files": files}).encode())
        for data in bad:
            with self.subTest(data=data), self.assertRaises(ValueError):
                app.read_manifest(data, None)

    def test_nested_unicode(self):
        folder = self.root / "示例"
        folder.mkdir()
        (folder / "empty").touch()
        self.cli(0, "create", "--text", "示例/empty")
        self.cli(0, "verify")
        self.assertIn("示例/empty", self.manifest.read_text(encoding="utf-8"))

    def test_reject_links(self):
        try:
            (self.root / "link").symlink_to(self.doc)
            (self.root / "dir").symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            if sys.platform != "win32" or exc.winerror != 1314:
                raise
            # Windows may allow directory junctions but restrict symlinks.
            import _winapi

            target = self.root / "subdir"
            target.mkdir()
            (target / "doc.txt").touch()
            _winapi.CreateJunction(str(target), str(self.root / "junction"))
            self.assertIn(
                "link or reparse",
                self.cli(2, "create", "--text", "junction/doc.txt"),
            )
            return
        for name in ["link", "dir/doc.txt"]:
            self.assertIn("link or reparse", self.cli(2, "create", "--text", name))


if __name__ == "__main__":
    unittest.main()
