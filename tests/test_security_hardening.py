import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pptx2md.outputter import MarkdownFormatter
from pptx2md.parser import process_picture
from pptx2md.types import ConversionConfig, GeneralSlide, ParsedPresentation, TextRun, TextStyle, TitleElement


class SecurityHardeningTest(unittest.TestCase):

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

    def read_output(self, formatter):
        formatter.flush()
        return formatter.config.output_path.read_text(encoding='utf8')

    def test_drops_unsafe_hyperlinks(self):
        config = self.make_config()
        formatter = MarkdownFormatter(config)
        try:
            text = formatter.get_formatted_runs([
                TextRun(text='click', style=TextStyle(hyperlink='javascript:alert(1)')),
            ])
        finally:
            formatter.close()
        self.assertEqual(text, 'click')

    def test_escapes_titles_notes_and_html_image_attributes(self):
        config = self.make_config()
        formatter = MarkdownFormatter(config)
        try:
            formatter.output(
                ParsedPresentation(slides=[
                    GeneralSlide(elements=[
                        TitleElement(content='<script>alert(1)</script>', level=1),
                    ], notes=['<img src="x" onerror="alert(1)">']),
                ]))
            output = config.output_path.read_text(encoding='utf8')
        finally:
            formatter.close()

        self.assertIn('# \\<script>alert\\(1\\)\\</script>', output)
        self.assertIn('\\<img src="x" onerror="alert\\(1\\)">', output)

    def test_image_html_escapes_attribute_breakout_characters(self):
        config = self.make_config(image_width=320)
        formatter = MarkdownFormatter(config)
        try:
            formatter.put_image('img/pic".png', 320)
            output = self.read_output(formatter)
        finally:
            formatter.close()

        self.assertIn('<img src="img/pic&quot;.png" style="max-width:320px;" />', output)

    def test_wmf_is_not_converted_by_default(self):
        config = self.make_config()
        shape = SimpleNamespace(image=SimpleNamespace(ext='wmf', blob=b'wmf-bytes'))

        with patch('pptx2md.parser.PILImage.open') as image_open:
            result = process_picture(config, shape, 1)

        image_open.assert_not_called()
        self.assertIsNotNone(result)
        self.assertTrue(result.path.endswith('.wmf'))
        self.assertEqual(result.original_ext, 'wmf')

    def test_enable_wmf_attempts_conversion(self):
        config = self.make_config(enable_wmf=True)
        shape = SimpleNamespace(image=SimpleNamespace(ext='wmf', blob=b'wmf-bytes'))

        self.assertTrue(config.enable_wmf)
        with patch('pptx2md.parser.PILImage.open') as image_open:
            image_open.return_value.save.return_value = None
            result = process_picture(config, shape, 1)

        image_open.assert_called_once()
        self.assertIsNotNone(result)
        self.assertTrue(result.path.endswith('.png'))


if __name__ == '__main__':
    unittest.main()
