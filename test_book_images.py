import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.features import book_images as images
from agent.platforms.line.app import app


class ImageTests(unittest.TestCase):
    def test_delayed_open_and_expiration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(images, "IMAGE_DIR", Path(tmp)):
            key = images.publish(b"sample")
            path = Path(tmp, key + ".png")
            now = path.stat().st_mtime
            os.utime(path, (now - 3600, now - 3600))
            subprocess.run([sys.executable, "-c",
                "from agent.features import book_images as b; import sys; "
                "b.IMAGE_DIR=b.Path(sys.argv[1]); assert b.fetch_image(sys.argv[2])==b'sample'",
                tmp, key], check=True)
            client = app.test_client()
            url = f"/images/{key}.png"
            self.assertEqual(client.get(url).data, b"sample")
            self.assertEqual(client.head(url).status_code, 200)
            with patch.object(images.time, "time", return_value=now + 86400):
                self.assertEqual(client.get(url).status_code, 404)
            self.assertFalse(path.exists())
            self.assertIsNone(images.fetch_image("../bad"))
