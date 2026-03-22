import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pptx2md.__main__ import parse_args
from pptx2md.entry import convert
from pptx2md.parser import process_picture, reset_runtime_counters
from pptx2md.types import ConversionConfig
from pptx2md.utils import ensure_within_root, prepare_titles, validate_file_size, validate_zip_archive


class SecurityLimitsTest(unittest.TestCase):

    def make_config(self, **overrides):
        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        base = {
            'pptx_path': Path(tempdir.name) / 'input.pptx',
            'output_path': Path(tempdir.name) / 'out.md',
            'image_dir': Path(tempdir.name) / 'img',
        }
        base.update(overrides)
        return ConversionConfig(**base)

    def test_parse_args_supports_safe_output_root_and_limits(self):
        with patch.object(
                sys, 'argv',
            ['pptx2md', 'deck.pptx', '--safe-output-root', '/tmp/safe', '--max-slides', '5', '--max-images', '7']):
            config = parse_args()
        self.assertEqual(config.safe_output_root, Path('/tmp/safe'))
        self.assertEqual(config.max_slides, 5)
        self.assertEqual(config.max_images, 7)

    def test_ensure_within_root_rejects_escape(self):
        with tempfile.TemporaryDirectory() as tempdir:
            safe_root = Path(tempdir) / 'safe'
            safe_root.mkdir()
            with self.assertRaises(ValueError):
                ensure_within_root(safe_root.parent / 'escape.txt', safe_root, 'output_path')

    def test_validate_file_size_rejects_large_input(self):
        with tempfile.TemporaryDirectory() as tempdir:
            pptx_path = Path(tempdir) / 'input.pptx'
            pptx_path.write_bytes(b'123456')
            with self.assertRaises(ValueError):
                validate_file_size(pptx_path, 5, 'pptx_path')

    def test_validate_zip_archive_rejects_too_many_members(self):
        with tempfile.TemporaryDirectory() as tempdir:
            archive_path = Path(tempdir) / 'input.pptx'
            import zipfile
            with zipfile.ZipFile(archive_path, 'w') as archive:
                archive.writestr('a.txt', 'a')
                archive.writestr('b.txt', 'b')
            with self.assertRaises(ValueError):
                validate_zip_archive(archive_path, max_members=1, max_uncompressed_bytes=100)

    def test_prepare_titles_ignores_blank_lines(self):
        with tempfile.TemporaryDirectory() as tempdir:
            title_path = Path(tempdir) / 'titles.txt'
            title_path.write_text('Heading 1\n\n  Heading 1.1\n', encoding='utf8')
            titles = prepare_titles(title_path)
        self.assertEqual(titles['Heading 1'], 1)
        self.assertEqual(titles['Heading 1.1'], 2)

    def test_process_picture_rejects_too_many_images(self):
        reset_runtime_counters()
        config = self.make_config(max_images=1)
        shape = SimpleNamespace(image=SimpleNamespace(ext='png', blob=b'img'))

        first = process_picture(config, shape, 1)
        self.assertIsNotNone(first)
        with self.assertRaises(ValueError):
            process_picture(config, shape, 1)

    def test_process_picture_rejects_large_image_blob(self):
        reset_runtime_counters()
        config = self.make_config(max_image_bytes=2)
        shape = SimpleNamespace(image=SimpleNamespace(ext='png', blob=b'abc'))

        with self.assertRaises(ValueError):
            process_picture(config, shape, 1)

    def test_convert_rejects_output_path_outside_safe_root(self):
        with tempfile.TemporaryDirectory() as tempdir:
            tempdir_path = Path(tempdir)
            pptx_path = tempdir_path / 'deck.pptx'
            pptx_path.write_bytes(b'not-a-real-pptx')
            config = ConversionConfig(
                pptx_path=pptx_path,
                output_path=tempdir_path / 'outside.md',
                image_dir=tempdir_path / 'img',
                safe_output_root=tempdir_path / 'safe',
            )

            config.output_path = tempdir_path.parent / 'outside.md'
            with self.assertRaises(ValueError):
                convert(config)


if __name__ == '__main__':
    unittest.main()
