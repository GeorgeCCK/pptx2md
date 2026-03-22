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

import argparse
import logging
from pathlib import Path

from pptx2md.entry import convert
from pptx2md.log import setup_logging
from pptx2md.types import ConversionConfig

setup_logging(compat_tqdm=True)
logger = logging.getLogger(__name__)


def parse_args() -> ConversionConfig:
    arg_parser = argparse.ArgumentParser(description='Convert pptx to markdown')
    arg_parser.add_argument('pptx_path', type=Path, help='path to the pptx file to be converted')
    arg_parser.add_argument('-t', '--title', type=Path, help='path to the custom title list file')
    arg_parser.add_argument('-o', '--output', type=Path, help='path of the output file')
    arg_parser.add_argument('-i', '--image-dir', type=Path, help='where to put images extracted')
    arg_parser.add_argument('--safe-output-root',
                            type=Path,
                            help='optional root directory that all generated files must stay under')
    arg_parser.add_argument('--image-width', type=int, help='maximum image with in px')
    arg_parser.add_argument('--disable-image', action="store_true", help='disable image extraction')
    wmf_group = arg_parser.add_mutually_exclusive_group()
    wmf_group.add_argument('--enable-wmf',
                           action="store_true",
                           help='enable WMF to PNG conversion (unsafe for untrusted presentations)')
    wmf_group.add_argument('--disable-wmf',
                           action="store_true",
                           help='deprecated alias that keeps WMF files untouched')
    arg_parser.add_argument('--disable-color', action="store_true", help='do not add color HTML tags')
    arg_parser.add_argument('--disable-escaping',
                            action="store_true",
                            help='do not attempt to escape special characters')
    strike_group = arg_parser.add_mutually_exclusive_group()
    strike_group.add_argument('--en-strike',
                              action="store_true",
                              help='output strikethrough text using Markdown strikethrough syntax')
    strike_group.add_argument('--rm-strike', action="store_true", help='remove strikethrough text entirely')
    arg_parser.add_argument('--disable-notes', action="store_true", help='do not add presenter notes')
    arg_parser.add_argument('--enable-slides', action="store_true", help='deliniate slides `\n---\n`')
    arg_parser.add_argument('--try-multi-column', action="store_true", help='try to detect multi-column slides')
    arg_parser.add_argument('--wiki', action="store_true", help='generate output as wikitext(TiddlyWiki)')
    arg_parser.add_argument('--mdk', action="store_true", help='generate output as madoko markdown')
    arg_parser.add_argument('--qmd', action="store_true", help='generate output as quarto markdown presentation')
    arg_parser.add_argument('--min-block-size',
                            type=int,
                            default=15,
                            help='the minimum character number of a text block to be converted')
    arg_parser.add_argument('--max-input-size-bytes',
                            type=int,
                            default=100 * 1024 * 1024,
                            help='maximum allowed pptx size in bytes')
    arg_parser.add_argument('--max-slides', type=int, default=1000, help='maximum number of slides to convert')
    arg_parser.add_argument('--max-images', type=int, default=1000, help='maximum number of images to extract')
    arg_parser.add_argument('--max-image-bytes',
                            type=int,
                            default=50 * 1024 * 1024,
                            help='maximum size of one extracted image in bytes')
    arg_parser.add_argument('--max-total-image-bytes',
                            type=int,
                            default=200 * 1024 * 1024,
                            help='maximum total extracted image bytes across one conversion')
    arg_parser.add_argument('--max-archive-members',
                            type=int,
                            default=10000,
                            help='maximum number of files allowed inside the pptx zip archive')
    arg_parser.add_argument('--max-archive-uncompressed-bytes',
                            type=int,
                            default=500 * 1024 * 1024,
                            help='maximum total uncompressed bytes allowed inside the pptx zip archive')
    arg_parser.add_argument('--max-shapes-per-slide-for-multi-column',
                            type=int,
                            default=200,
                            help='maximum number of shapes before multi-column inference is skipped')
    arg_parser.add_argument("--page", type=int, default=None, help="only convert the specified page")
    arg_parser.add_argument(
        "--keep-similar-titles",
        action="store_true",
        help="keep similar titles (allow for repeated slide titles - One or more - Add (cont.) to the title)")

    args = arg_parser.parse_args()

    # Determine output path if not specified
    if args.output is None:
        extension = '.tid' if args.wiki else '.qmd' if args.qmd else '.md'
        args.output = Path(f'out{extension}')

    config_kwargs = dict(
        pptx_path=args.pptx_path,
        output_path=args.output,
        image_dir=args.image_dir or args.output.parent / 'img',
        safe_output_root=args.safe_output_root,
        title_path=args.title,
        image_width=args.image_width,
        disable_image=args.disable_image,
        enable_wmf=args.enable_wmf,
        disable_color=args.disable_color,
        disable_escaping=args.disable_escaping,
        en_strike=args.en_strike,
        rm_strike=args.rm_strike,
        disable_notes=args.disable_notes,
        enable_slides=args.enable_slides,
        try_multi_column=args.try_multi_column,
        is_wiki=args.wiki,
        is_mdk=args.mdk,
        is_qmd=args.qmd,
        min_block_size=args.min_block_size,
        max_input_size_bytes=args.max_input_size_bytes,
        max_slides=args.max_slides,
        max_images=args.max_images,
        max_image_bytes=args.max_image_bytes,
        max_total_image_bytes=args.max_total_image_bytes,
        max_archive_members=args.max_archive_members,
        max_archive_uncompressed_bytes=args.max_archive_uncompressed_bytes,
        max_shapes_per_slide_for_multi_column=args.max_shapes_per_slide_for_multi_column,
        page=args.page,
        keep_similar_titles=args.keep_similar_titles,
    )
    if args.disable_wmf:
        config_kwargs['disable_wmf'] = True

    return ConversionConfig(**config_kwargs)


def main():
    config = parse_args()
    convert(config)


if __name__ == '__main__':
    main()
