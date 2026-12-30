import errno
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from resources.mediaprocessor import MediaProcessor


class RestoreFromOutputTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.input = root / "movie.mkv"
        self.output = root / "scratch" / "movie.mp4"
        self.output.parent.mkdir()
        self.output.write_bytes(b"converted")
        self.target = root / "movie.mp4"
        settings = Mock(output_dir=str(self.output.parent), moveto=None)
        with patch("resources.mediaprocessor.Converter"):
            self.mp = MediaProcessor(settings, logger=Mock())

    def restore_across_mounts(self):
        with patch("os.name", "posix"), patch("os.rename", side_effect=OSError(errno.EXDEV, "Cross-device link")):
            return self.mp.restoreFromOutput(str(self.input), str(self.output))

    def test_metadata_denied_after_copy(self):
        with patch("shutil.copystat", side_effect=PermissionError(errno.EPERM, "Operation not permitted")), \
                patch("shutil.copyfile", wraps=shutil.copyfile) as copy:
            result = self.restore_across_mounts()
        self.assertEqual(result, str(self.target))
        self.assertEqual(copy.call_count, 1)
        self.assertEqual(self.target.read_bytes(), b"converted")
        self.assertFalse(self.output.exists())

    def test_data_copy_denied_keeps_source(self):
        with patch("shutil.copyfile", side_effect=PermissionError(errno.EPERM, "Operation not permitted")):
            result = self.restore_across_mounts()
        self.assertEqual(result, str(self.output))
        self.assertEqual(self.output.read_bytes(), b"converted")
        self.assertFalse(self.target.exists())
