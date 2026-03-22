# Copyright 2024 Liu Siyao
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import html
import os
import re
import urllib.parse
from typing import List

from rapidfuzz import fuzz

from pptx2md.types import ConversionConfig, ElementType, ParsedPresentation, SlideElement, SlideType, TextRun
from pptx2md.utils import rgb_to_hex


class Formatter:
    SAFE_HYPERLINK_SCHEMES = frozenset({'http', 'https', 'mailto'})

    def __init__(self, config: ConversionConfig):
        os.makedirs(config.output_path.parent, exist_ok=True)
        self.ofile = open(config.output_path, 'w', encoding='utf8')
        self.config = config

    def output(self, presentation_data: ParsedPresentation):
        self.put_header()

        last_element = None
        last_title = None
        for slide_idx, slide in enumerate(presentation_data.slides):
            all_elements = []
            if slide.type == SlideType.General:
                all_elements = slide.elements
            elif slide.type == SlideType.MultiColumn:
                all_elements = slide.preface + slide.columns

            for element in all_elements:
                if last_element and last_element.type == ElementType.ListItem and element.type != ElementType.ListItem:
                    self.put_list_footer()

                match element.type:
                    case ElementType.Title:
                        element.content = element.content.strip()
                        if element.content:
                            safe_title = self.sanitize_text(element.content)
                            if last_title and last_title.level == element.level and fuzz.ratio(
                                    last_title.content, element.content, score_cutoff=92):
                                if self.config.keep_similar_titles:
                                    self.put_title(f'{safe_title} (cont.)', element.level)
                            else:
                                self.put_title(safe_title, element.level)
                            last_title = element
                    case ElementType.ListItem:
                        if not (last_element and last_element.type == ElementType.ListItem):
                            self.put_list_header()
                        self.put_list(self.get_formatted_runs(element.content), element.level)
                    case ElementType.Paragraph:
                        self.put_para(self.get_formatted_runs(element.content))
                    case ElementType.Image:
                        self.put_image(element.path, element.width)
                    case ElementType.Table:
                        self.put_table([[self.get_formatted_runs(cell) for cell in row] for row in element.content])
                last_element = element

            if not self.config.disable_notes and slide.notes:
                self.put_para('---')
                for note in slide.notes:
                    self.put_para(self.sanitize_text(note))

            if slide_idx < len(presentation_data.slides) - 1 and self.config.enable_slides:
                self.put_para("\n---\n")

        self.close()

    def put_header(self):
        pass

    def put_title(self, text, level):
        pass

    def put_list(self, text, level):
        pass

    def put_list_header(self):
        self.put_para('')

    def put_list_footer(self):
        self.put_para('')

    def get_formatted_runs(self, runs: List[TextRun]):
        res = ''
        for idx, run in enumerate(runs):
            text = run.text
            if text == '':
                continue
            if self.config.rm_strike and run.style.is_strikethrough:
                continue

            text = self.sanitize_text(text)

            needs_inline_padding = False
            if run.style.hyperlink:
                safe_url = self.get_safe_hyperlink(run.style.hyperlink)
                if safe_url:
                    text = self.get_hyperlink(text, safe_url)
            if run.style.is_accent:
                text = self.get_accent(text)
                needs_inline_padding = True
            elif run.style.is_strong:
                text = self.get_strong(text)
                needs_inline_padding = True
            if run.style.is_strikethrough and self.config.en_strike:
                text = self.get_strikethrough(text)
                needs_inline_padding = True
            if run.style.color_rgb and not self.config.disable_color:
                text = self.get_colored(text, run.style.color_rgb)

            if needs_inline_padding:
                text = self.pad_inline_markup(text, self.get_prev_char(res), self.get_next_char(runs, idx))

            res += text
        return res.strip()

    def put_para(self, text):
        pass

    def put_image(self, path, max_width):
        pass

    def put_table(self, table):
        pass

    def get_accent(self, text):
        pass

    def get_strong(self, text):
        pass

    def get_colored(self, text, rgb):
        pass

    def get_hyperlink(self, text, url):
        pass

    def get_strikethrough(self, text):
        pass

    def get_escaped(self, text):
        pass

    def sanitize_text(self, text):
        if self.config.disable_escaping:
            return text
        return self.get_escaped(text)

    def get_safe_hyperlink(self, url):
        if not url:
            return None

        parsed = urllib.parse.urlsplit(url.strip())
        scheme = parsed.scheme.lower()
        if scheme not in self.SAFE_HYPERLINK_SCHEMES:
            return None

        safe_path = urllib.parse.quote(parsed.path, safe="/@!$&'()*+,;=:-._~")
        safe_query = urllib.parse.quote(parsed.query, safe="=&?/:@!$'()*+,;%-._~")
        safe_fragment = urllib.parse.quote(parsed.fragment, safe="=&?/:@!$'()*+,;%-._~")
        return urllib.parse.urlunsplit((scheme, parsed.netloc, safe_path, safe_query, safe_fragment))

    def escape_html_attr(self, value):
        return html.escape(str(value), quote=True)

    def pad_inline_markup(self, text, prev_char, next_char):
        if self.needs_padding(prev_char):
            text = ' ' + text
        if self.needs_padding(next_char):
            text = text + ' '
        return text

    def needs_padding(self, char):
        return bool(char and re.match(r'\w', char))

    def get_prev_char(self, text):
        if not text:
            return None
        return text[-1]

    def get_next_char(self, runs: List[TextRun], current_idx: int):
        for run in runs[current_idx + 1:]:
            if run.text:
                return run.text[0]
        return None

    def write(self, text):
        self.ofile.write(text)

    def flush(self):
        self.ofile.flush()

    def close(self):
        self.ofile.close()


class MarkdownFormatter(Formatter):
    def __init__(self, config: ConversionConfig):
        super().__init__(config)
        self.esc_re1 = re.compile(r'([\\\*`!_\{\}\[\]\(\)#\+\-\.])')
        self.esc_re2 = re.compile(r'(<[^>]+>)')

    def put_title(self, text, level):
        self.ofile.write('#' * level + ' ' + text + '\n\n')

    def put_list(self, text, level):
        self.ofile.write('  ' * level + '* ' + text.strip() + '\n')

    def put_para(self, text):
        self.ofile.write(text + '\n\n')

    def put_image(self, path, max_width=None):
        if max_width is None:
            self.ofile.write(f'![]({urllib.parse.quote(path)})\n\n')
        else:
            safe_path = self.escape_html_attr(path)
            self.ofile.write(f'<img src="{safe_path}" style="max-width:{int(max_width)}px;" />\n\n')

    def put_table(self, table):
        gen_table_row = lambda row: '| ' + ' | '.join([c.replace('\n', '<br />') for c in row]) + ' |'
        self.ofile.write(gen_table_row(table[0]) + '\n')
        self.ofile.write(gen_table_row([':-:' for _ in table[0]]) + '\n')
        self.ofile.write('\n'.join([gen_table_row(row) for row in table[1:]]) + '\n\n')

    def get_accent(self, text):
        return '_' + text + '_'

    def get_strong(self, text):
        return '__' + text + '__'

    def get_colored(self, text, rgb):
        return '<span style="color:%s">%s</span>' % (rgb_to_hex(rgb), text)

    def get_hyperlink(self, text, url):
        return '[' + text + '](<' + url + '>)'

    def get_strikethrough(self, text):
        return '~~' + text + '~~'

    def esc_repl(self, match):
        return '\\' + match.group(0)

    def get_escaped(self, text):
        text = re.sub(self.esc_re1, self.esc_repl, text)
        text = re.sub(self.esc_re2, self.esc_repl, text)
        return text


class WikiFormatter(Formatter):
    def __init__(self, config: ConversionConfig):
        super().__init__(config)
        self.esc_re = re.compile(r'<([^>]+)>')

    def put_title(self, text, level):
        self.ofile.write('!' * level + ' ' + text + '\n\n')

    def put_list(self, text, level):
        self.ofile.write('*' * (level + 1) + ' ' + text.strip() + '\n')

    def put_para(self, text):
        self.ofile.write(text + '\n\n')

    def put_image(self, path, max_width):
        safe_path = self.escape_html_attr(path)
        if max_width is None:
            self.ofile.write(f'<img src="{safe_path}" />\n\n')
        else:
            self.ofile.write(f'<img src="{safe_path}" width={int(max_width)}px />\n\n')

    def get_accent(self, text):
        return '__' + text + '__'

    def get_strong(self, text):
        return "''" + text + "''"

    def get_colored(self, text, rgb):
        return '@@color:%s; %s @@' % (rgb_to_hex(rgb), text)

    def get_hyperlink(self, text, url):
        return '[[' + text + '|' + url + ']]'

    def get_strikethrough(self, text):
        return '<s>' + text + '</s>'

    def esc_repl(self, match):
        return "''''" + match.group(0)

    def get_escaped(self, text):
        text = re.sub(self.esc_re, self.esc_repl, text)
        return text


class MadokoFormatter(Formatter):
    def __init__(self, config: ConversionConfig):
        super().__init__(config)
        self.ofile.write('[TOC]\n\n')
        self.esc_re1 = re.compile(r'([\\\*`!_\{\}\[\]\(\)#\+\-\.])')
        self.esc_re2 = re.compile(r'(<[^>]+>)')

    def put_title(self, text, level):
        self.ofile.write('#' * level + ' ' + text + '\n\n')

    def put_list(self, text, level):
        self.ofile.write('  ' * level + '* ' + text.strip() + '\n')

    def put_para(self, text):
        self.ofile.write(text + '\n\n')

    def put_image(self, path, max_width):
        safe_path = self.escape_html_attr(path)
        if max_width is None:
            self.ofile.write(f'<img src="{safe_path}" />\n\n')
        elif max_width < 500:
            self.ofile.write(f'<img src="{safe_path}" width={int(max_width)}px />\n\n')
        else:
            self.ofile.write('~ Figure {caption: image caption}\n')
            self.ofile.write('![](%s){width:%spx;}\n' % (urllib.parse.quote(path), int(max_width)))
            self.ofile.write('~\n\n')

    def get_accent(self, text):
        return '_' + text + '_'

    def get_strong(self, text):
        return '__' + text + '__'

    def get_colored(self, text, rgb):
        return '<span style="color:%s">%s</span>' % (rgb_to_hex(rgb), text)

    def get_hyperlink(self, text, url):
        return '[' + text + '](<' + url + '>)'

    def get_strikethrough(self, text):
        return '~~' + text + '~~'

    def esc_repl(self, match):
        return '\\' + match.group(0)

    def get_escaped(self, text):
        text = re.sub(self.esc_re1, self.esc_repl, text)
        text = re.sub(self.esc_re2, self.esc_repl, text)
        return text


class QuartoFormatter(Formatter):
    def __init__(self, config: ConversionConfig):
        super().__init__(config)
        self.esc_re1 = re.compile(r'([\\\*`!_\{\}\[\]\(\)#\+\-\.])')
        self.esc_re2 = re.compile(r'(<[^>]+>)')

    def output(self, presentation_data: ParsedPresentation):
        self.put_header()

        last_title = None

        def put_elements(elements: List[SlideElement]):
            nonlocal last_title

            last_element = None
            for element in elements:
                if last_element and last_element.type == ElementType.ListItem and element.type != ElementType.ListItem:
                    self.put_list_footer()

                match element.type:
                    case ElementType.Title:
                        element.content = element.content.strip()
                        if element.content:
                            safe_title = self.sanitize_text(element.content)
                            if last_title and last_title.level == element.level and fuzz.ratio(
                                    last_title.content, element.content, score_cutoff=92):
                                if self.config.keep_similar_titles:
                                    self.put_title(f'{safe_title} (cont.)', element.level)
                            else:
                                self.put_title(safe_title, element.level)
                            last_title = element
                    case ElementType.ListItem:
                        if not (last_element and last_element.type == ElementType.ListItem):
                            self.put_list_header()
                        self.put_list(self.get_formatted_runs(element.content), element.level)
                    case ElementType.Paragraph:
                        self.put_para(self.get_formatted_runs(element.content))
                    case ElementType.Image:
                        self.put_image(element.path, element.width)
                    case ElementType.Table:
                        self.put_table([[self.get_formatted_runs(cell) for cell in row] for row in element.content])
                last_element = element

        for slide_idx, slide in enumerate(presentation_data.slides):
            if slide.type == SlideType.General:
                put_elements(slide.elements)
            elif slide.type == SlideType.MultiColumn:
                put_elements(slide.preface)
                if len(slide.columns) == 2:
                    width = '50%'
                elif len(slide.columns) == 3:
                    width = '33%'
                else:
                    raise ValueError(f'Unsupported number of columns: {len(slide.columns)}')

                self.put_para(':::: {.columns}')
                for column in slide.columns:
                    self.put_para(f'::: {{.column width="{width}"}}')
                    put_elements(column)
                    self.put_para(':::')
                self.put_para('::::')

            if not self.config.disable_notes and slide.notes:
                self.put_para('::: {.notes}')
                for note in slide.notes:
                    self.put_para(self.sanitize_text(note))
                self.put_para(':::')

            if slide_idx < len(presentation_data.slides) - 1 and self.config.enable_slides:
                self.put_para("\n---\n")

        self.close()

    def put_header(self):
        self.ofile.write('''---
title: "Presentation Title"
author: "Author"
format: 
  revealjs:
    slide-number: c/t
    width: 1600
    height: 900
    logo: img/logo.png
    footer: "Organization"
    incremental: true
    theme: [simple]
---
''')

    def put_title(self, text, level):
        self.ofile.write('#' * level + ' ' + text + '\n\n')

    def put_list(self, text, level):
        self.ofile.write('  ' * level + '* ' + text.strip() + '\n')

    def put_para(self, text):
        self.ofile.write(text + '\n\n')

    def put_image(self, path, max_width=None):
        if max_width is None:
            self.ofile.write(f'![]({urllib.parse.quote(path)})\n\n')
        else:
            safe_path = self.escape_html_attr(path)
            self.ofile.write(f'<img src="{safe_path}" style="max-width:{int(max_width)}px;" />\n\n')

    def put_table(self, table):
        gen_table_row = lambda row: '| ' + ' | '.join([c.replace('\n', '<br />') for c in row]) + ' |'
        self.ofile.write(gen_table_row(table[0]) + '\n')
        self.ofile.write(gen_table_row([':-:' for _ in table[0]]) + '\n')
        self.ofile.write('\n'.join([gen_table_row(row) for row in table[1:]]) + '\n\n')

    def get_accent(self, text):
        return '_' + text + '_'

    def get_strong(self, text):
        return '__' + text + '__'

    def get_colored(self, text, rgb):
        return '<span style="color:%s">%s</span>' % (rgb_to_hex(rgb), text)

    def get_hyperlink(self, text, url):
        return '[' + text + '](<' + url + '>)'

    def get_strikethrough(self, text):
        return '~~' + text + '~~'

    def esc_repl(self, match):
        return '\\' + match.group(0)

    def get_escaped(self, text):
        text = re.sub(self.esc_re1, self.esc_repl, text)
        text = re.sub(self.esc_re2, self.esc_repl, text)
        return text
