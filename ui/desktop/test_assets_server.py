"""The initial UI request succeeds without hostname resolution."""

import mimetypes
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from assets_server import serve_assets


class AssetsTests(unittest.TestCase):
    def test_script_mime_type_is_independent_of_host_file_association(self):
        with tempfile.TemporaryDirectory() as temporary:
            index = Path(temporary) / "index.html"
            index.touch()
            (index.parent / "asset.js").write_text("export {}")
            with (
                patch.object(mimetypes, "guess_file_type", return_value=("text/plain", None)),
                serve_assets(index) as url,
                urlopen(url.replace("index.html", "asset.js"), timeout=2) as response,
            ):
                self.assertEqual(response.headers["Content-Type"], "text/javascript")

    def test_ready_without_dns_and_stops_on_exit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            index = root / "index.html"
            index.write_text("<html>HARNS</html>")
            (root / "empty").mkdir()
            with patch.object(socket, "getfqdn", side_effect=AssertionError("DNS must not run")):
                with serve_assets(index) as url:
                    workers = [t for t in threading.enumerate() if t.name == "harns-assets"]
                    self.assertEqual(len(workers), 1)
                    with urlopen(url, timeout=2) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), b"<html>HARNS</html>")
                        self.assertEqual(response.headers["Cache-Control"], "no-store")
                        self.assertIn(
                            "frame-ancestors 'none'", response.headers["Content-Security-Policy"]
                        )
                    with self.assertRaises(HTTPError) as error:
                        urlopen(Request(url, headers={"Host": "example.test"}), timeout=2)
                    self.assertEqual(error.exception.code, 403)
                    for path in ("missing.js", "empty/"):
                        with self.assertRaises(HTTPError) as error:
                            urlopen(url.replace("index.html", path), timeout=2)
                        self.assertEqual(error.exception.code, 404)
                self.assertFalse(workers[0].is_alive())
                with self.assertRaises(OSError):
                    urlopen(url, timeout=2)

    def test_symlink_cannot_expose_files_outside_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            assets = root / "ui"
            assets.mkdir()
            index = assets / "index.html"
            index.write_text("HARNS")
            secret = root / "private.txt"
            secret.write_text("private")
            (assets / "link.txt").symlink_to(secret)
            with serve_assets(index) as url:
                with self.assertRaises(HTTPError) as error:
                    urlopen(url.replace("index.html", "link.txt"), timeout=2)
                self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
