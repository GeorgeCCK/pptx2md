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

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any, List, Optional, Union

from pydantic import BaseModel, model_validator


class ConversionConfig(BaseModel):
    """Configuration for PowerPoint to Markdown conversion."""

    pptx_path: Path
    """Path to the pptx file to be converted"""

    output_path: Path
    """Path of the output file"""

    image_dir: Optional[Path]
    """Where to put images extracted"""

    safe_output_root: Optional[Path] = None
    """Optional root directory that output files must stay under"""

    title_path: Optional[Path] = None
    """Path to the custom title list file"""

    image_width: Optional[int] = None
    """Maximum image width in px"""

    disable_image: bool = False
    """Disable image extraction"""

    disable_wmf: bool = False
    """Keep wmf formatted image untouched (avoid exceptions under linux)"""

    enable_wmf: bool = False
    """Allow WMF image conversion through Pillow/Wand (unsafe for untrusted files)"""

    disable_color: bool = False
    """Do not add color HTML tags"""

    disable_escaping: bool = False
    """Do not attempt to escape special characters"""

    en_strike: bool = False
    """Output strikethrough text using Markdown strikethrough syntax"""

    rm_strike: bool = False
    """Remove strikethrough text entirely from the output"""

    disable_notes: bool = False
    """Do not add presenter notes"""

    enable_slides: bool = False
    """Deliniate slides with `\n---\n`"""

    is_wiki: bool = False
    """Generate output as wikitext (TiddlyWiki)"""

    is_mdk: bool = False
    """Generate output as madoko markdown"""

    is_qmd: bool = False
    """Generate output as quarto markdown presentation"""

    min_block_size: int = 15
    """The minimum character number of a text block to be converted"""

    max_input_size_bytes: int = 100 * 1024 * 1024
    """Maximum allowed PPTX size in bytes"""

    max_slides: int = 1000
    """Maximum number of slides to parse"""

    max_images: int = 1000
    """Maximum number of images to extract"""

    max_image_bytes: int = 50 * 1024 * 1024
    """Maximum size of one extracted image blob in bytes"""

    max_total_image_bytes: int = 200 * 1024 * 1024
    """Maximum total extracted image bytes across one conversion"""

    max_archive_members: int = 10000
    """Maximum number of files allowed inside the PPTX zip archive"""

    max_archive_uncompressed_bytes: int = 500 * 1024 * 1024
    """Maximum total uncompressed size allowed for PPTX zip members"""

    max_shapes_per_slide_for_multi_column: int = 200
    """Maximum number of shapes allowed before multi-column inference is skipped"""

    page: Optional[int] = None
    """Only convert the specified page"""

    custom_titles: dict[str, int] = {}
    """Mapping of custom titles to their heading levels"""

    try_multi_column: bool = False
    """Try to detect multi-column slides"""

    keep_similar_titles: bool = False
    """Keep similar titles (allow for repeated slide titles - One or more - Add (cont.) to the title)"""

    @model_validator(mode='before')
    @classmethod
    def handle_legacy_strikethrough_options(cls, data: Any):
        if not isinstance(data, dict):
            return data

        data = data.copy()

        if 'ignore_strikethrough' in data:
            legacy_ignore = bool(data.pop('ignore_strikethrough'))
            if 'en_strike' in data and bool(data['en_strike']) != (not legacy_ignore):
                raise ValueError('ignore_strikethrough conflicts with en_strike')
            data.setdefault('en_strike', not legacy_ignore)

        if 'rm_strikethrough' in data:
            legacy_rm = bool(data.pop('rm_strikethrough'))
            if 'rm_strike' in data and bool(data['rm_strike']) != legacy_rm:
                raise ValueError('rm_strikethrough conflicts with rm_strike')
            data.setdefault('rm_strike', legacy_rm)

        if 'disable_wmf' in data:
            legacy_disable_wmf = bool(data.get('disable_wmf'))
            if 'enable_wmf' in data and bool(data['enable_wmf']) != (not legacy_disable_wmf):
                raise ValueError('disable_wmf conflicts with enable_wmf')
            data['enable_wmf'] = not legacy_disable_wmf

        return data

    @model_validator(mode='after')
    def validate_strikethrough_options(self):
        if self.en_strike and self.rm_strike:
            raise ValueError('en_strike and rm_strike are mutually exclusive')
        if self.safe_output_root is not None and self.image_dir is None:
            raise ValueError('image_dir is required when safe_output_root is set')
        if self.max_input_size_bytes <= 0:
            raise ValueError('max_input_size_bytes must be positive')
        if self.max_slides <= 0:
            raise ValueError('max_slides must be positive')
        if self.max_images <= 0:
            raise ValueError('max_images must be positive')
        if self.max_image_bytes <= 0:
            raise ValueError('max_image_bytes must be positive')
        if self.max_total_image_bytes <= 0:
            raise ValueError('max_total_image_bytes must be positive')
        if self.max_archive_members <= 0:
            raise ValueError('max_archive_members must be positive')
        if self.max_archive_uncompressed_bytes <= 0:
            raise ValueError('max_archive_uncompressed_bytes must be positive')
        if self.max_shapes_per_slide_for_multi_column <= 0:
            raise ValueError('max_shapes_per_slide_for_multi_column must be positive')
        return self


class ElementType(str, Enum):
    Title = "Title"
    ListItem = "ListItem"
    Paragraph = "Paragraph"
    Image = "Image"
    Table = "Table"


class TextStyle(BaseModel):
    is_accent: bool = False
    is_strong: bool = False
    is_strikethrough: bool = False
    color_rgb: Optional[tuple[int, int, int]] = None
    hyperlink: Optional[str] = None


class TextRun(BaseModel):
    text: str
    style: TextStyle


class Position(BaseModel):
    left: float
    top: float
    width: float
    height: float


class BaseElement(BaseModel):
    type: ElementType
    position: Optional[Position] = None
    style: Optional[TextStyle] = None


class TitleElement(BaseElement):
    type: ElementType = ElementType.Title
    content: str
    level: int


class ListItemElement(BaseElement):
    type: ElementType = ElementType.ListItem
    content: List[TextRun]
    level: int = 1


class ParagraphElement(BaseElement):
    type: ElementType = ElementType.Paragraph
    content: List[TextRun]


class ImageElement(BaseElement):
    type: ElementType = ElementType.Image
    path: str
    width: Optional[int] = None
    original_ext: str = ""  # For tracking original file extension (e.g. wmf)
    alt_text: str = ""  # For accessibility


class TableElement(BaseElement):
    type: ElementType = ElementType.Table
    content: List[List[List[TextRun]]]  # rows -> cols -> rich text


SlideElement = Union[TitleElement, ListItemElement, ParagraphElement, ImageElement, TableElement]


class SlideType(str, Enum):
    MultiColumn = "MultiColumn"
    General = "General"


class MultiColumnSlide(BaseModel):
    type: SlideType = SlideType.MultiColumn
    preface: List[SlideElement]
    columns: List[SlideElement]
    notes: List[str] = []


class GeneralSlide(BaseModel):
    type: SlideType = SlideType.General
    elements: List[SlideElement]
    notes: List[str] = []


Slide = Union[GeneralSlide, MultiColumnSlide]


class ParsedPresentation(BaseModel):
    slides: List[Slide]
