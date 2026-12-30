import contextlib
import hashlib
import io
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cpu_paint import __version__, catalog, cli, store


class Response(io.BytesIO):
    def __init__(self, data, status=200):
        super().__init__(data)
        self.status = status


def item(data, name="file.bin"):
    return {"url": "https://example.test/f", "name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        patch = mock.patch.dict(os.environ, {"CPU_PAINT_HOME": str(self.dir / "home")})
        patch.start()
        self.addCleanup(patch.stop)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(argv))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def fake_install(self, script):
        """Install empty model files and a shell script in place of sd-cli."""
        store.engine_dir().mkdir(parents=True)
        engine = store.engine_dir() / "sd-cli"
        engine.write_text("#!/bin/sh\n" + script)
        engine.chmod(0o755)
        for model in catalog.MODELS.values():
            for entry in model["files"].values():
                store.model_path(entry).parent.mkdir(parents=True, exist_ok=True)
                store.model_path(entry).touch()


class Fetch(Base):
    def test_download_and_verify(self):
        target = self.dir / "a" / "file.bin"
        store.fetch(item(b"hello"), target, lambda *a, **k: Response(b"hello"))
        self.assertEqual(target.read_bytes(), b"hello")
        self.assertFalse(target.with_name("file.bin.part").exists())

    def test_wrong_hash_is_deleted(self):
        target = self.dir / "file.bin"
        with self.assertRaisesRegex(store.PaintError, "SHA-256"):
            store.fetch(item(b"hello"), target, lambda *a, **k: Response(b"jello"))
        self.assertEqual(list(self.dir.glob("file*")), [])

    def test_resume(self):
        target = self.dir / "file.bin"
        target.with_name("file.bin.part").write_bytes(b"hel")
        seen = []

        def opener(request, timeout):
            seen.append(request.get_header("Range"))
            return Response(b"lo", 206)

        store.fetch(item(b"hello"), target, opener)
        self.assertEqual(seen, ["bytes=3-"])
        self.assertEqual(target.read_bytes(), b"hello")

    def test_server_without_range_support(self):
        target = self.dir / "file.bin"
        target.with_name("file.bin.part").write_bytes(b"hel")
        store.fetch(item(b"hello"), target, lambda *a, **k: Response(b"hello", 200))
        self.assertEqual(target.read_bytes(), b"hello")

    def test_short_download_keeps_part(self):
        target = self.dir / "file.bin"
        with self.assertRaisesRegex(store.PaintError, "resume"):
            store.fetch(item(b"hello"), target, lambda *a, **k: Response(b"he"))
        self.assertEqual(target.with_name("file.bin.part").read_bytes(), b"he")
        self.assertFalse(target.exists())


class Make(Base):
    OK = 'while [ $# -gt 0 ]; do [ "$1" = -o ] && printf PNG > "$2"; shift; done\n'

    def test_writes_image(self):
        self.fake_install(self.OK)
        target = self.dir / "x.png"
        code, out, err = self.run_cli("make", "a boat", "-o", str(target), "--seed", "3")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("seed=3", out)
        self.assertEqual(target.read_bytes(), b"PNG")
        self.assertEqual(list(self.dir.glob(".cpu-paint-*")), [])

    def test_engine_error_keeps_old_file(self):
        self.fake_install("echo out of memory; exit 1\n")
        target = self.dir / "x.png"
        target.write_bytes(b"old")
        code, _, err = self.run_cli("make", "a", "-o", str(target), "--force")
        self.assertEqual(code, 1)
        self.assertIn("out of memory", err)
        self.assertEqual(target.read_bytes(), b"old")

    def test_no_overwrite_without_force(self):
        self.fake_install(self.OK)
        target = self.dir / "x.png"
        target.write_bytes(b"old")
        code, _, err = self.run_cli("make", "a", "-o", str(target))
        self.assertEqual(code, 1)
        self.assertIn("--force", err)
        self.assertEqual(target.read_bytes(), b"old")

    def test_input_errors(self):
        target = str(self.dir / "x.png")
        self.assertIn("setup --model fast", self.run_cli("make", "a", "-o", target)[2])
        self.assertIn(".png", self.run_cli("make", "a", "-o", "x.jpg")[2])
        self.assertIn("empty", self.run_cli("make", " ", "-o", target)[2])
        self.assertIn("folder", self.run_cli("make", "a", "-o", str(self.dir / "no" / "x.png"))[2])
        self.assertIn("reference images", self.run_cli("make", "a", "-o", target, "--ref", target)[2])
        for size in ("500x512", "64x64", "4096x4096", "big"):
            self.assertEqual(self.run_cli("make", "a", "-o", target, "--size", size)[0], 2, size)

    def test_prompt_is_one_argument(self):
        prompt = "a; rm -rf $(x) `y`"
        command = cli.build_command(catalog.MODELS["quality"], prompt, "o.png", (512, 256), 1, 4, 2, ["r.png"])
        self.assertEqual(command[command.index("-p") + 1], prompt)
        self.assertEqual(command[command.index("-r") + 1], "r.png")
        self.assertEqual(command[command.index("-H") + 1], "256")


class Catalog(unittest.TestCase):
    def test_everything_is_pinned(self):
        entries = [i for m in catalog.MODELS.values() for i in m["files"].values()]
        for entry in [*entries, catalog.ENGINE]:
            self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(entry["size"], 1e6)
            self.assertTrue(entry["url"].startswith("https://"))
        for entry in entries:
            self.assertRegex(entry["url"], r"/resolve/[0-9a-f]{40}/")

    def test_versions_match(self):
        root = Path(__file__).parent.parent
        for name in ("pyproject.toml", ".claude-plugin/plugin.json"):
            found = re.search(r'"?version"?\s*[=:]\s*"([^"]+)"', (root / name).read_text())
            self.assertEqual(found.group(1), __version__, name)
        self.assertIn(f"## {__version__} ", (root / "CHANGELOG.md").read_text())


if __name__ == "__main__":
    unittest.main()
