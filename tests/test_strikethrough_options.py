import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from pptx2md.__main__ import parse_args
from pptx2md.outputter import MarkdownFormatter
from pptx2md.types import ConversionConfig, TextRun, TextStyle


class StrikethroughOptionsTest(unittest.TestCase):

    def make_config(self, **overrides):
        tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(tempdir.cleanup)
        base = {
            'pptx_path': Path('input.pptx'),
            'output_path': Path(tempdir.name) / 'out.md',
            'image_dir': Path(tempdir.name) / 'img',
        }
        base.update(overrides)
        return ConversionConfig(**base)

    def format_runs(self, config, runs):
        formatter = MarkdownFormatter(config)
        try:
            return formatter.get_formatted_runs(runs)
        finally:
            formatter.close()

    def test_default_outputs_strikethrough_text_as_normal_text(self):
        config = self.make_config()
        runs = [TextRun(text='deleted', style=TextStyle(is_strikethrough=True))]
        self.assertEqual(self.format_runs(config, runs), 'deleted')

    def test_en_strike_outputs_markdown_strikethrough(self):
        config = self.make_config(en_strike=True)
        runs = [TextRun(text='deleted', style=TextStyle(is_strikethrough=True))]
        self.assertEqual(self.format_runs(config, runs), '~~deleted~~')

    def test_rm_strike_removes_strikethrough_text(self):
        config = self.make_config(rm_strike=True)
        runs = [TextRun(text='deleted', style=TextStyle(is_strikethrough=True))]
        self.assertEqual(self.format_runs(config, runs), '')

    def test_en_strike_and_rm_strike_are_mutually_exclusive(self):
        with self.assertRaises(ValidationError):
            self.make_config(en_strike=True, rm_strike=True)

    def test_parse_args_supports_new_strikethrough_flags(self):
        with patch.object(sys, 'argv', ['pptx2md', 'deck.pptx', '--en-strike']):
            config = parse_args()
        self.assertTrue(config.en_strike)
        self.assertFalse(config.rm_strike)

    def test_parse_args_rejects_both_strikethrough_flags(self):
        with patch.object(sys, 'argv', ['pptx2md', 'deck.pptx', '--en-strike', '--rm-strike']):
            with self.assertRaises(SystemExit):
                parse_args()

    def test_conversion_config_accepts_legacy_field_names(self):
        config = self.make_config(ignore_strikethrough=False, rm_strikethrough=False)
        self.assertTrue(config.en_strike)
        self.assertFalse(config.rm_strike)


if __name__ == '__main__':
    unittest.main()
