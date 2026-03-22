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

import logging
from pathlib import Path

import pptx2md.outputter as outputter
from pptx2md.parser import parse, reset_runtime_counters
from pptx2md.types import ConversionConfig
from pptx2md.utils import ensure_within_root, load_pptx, prepare_titles

logger = logging.getLogger(__name__)


def convert(config: ConversionConfig):
    if config.title_path:
        config.custom_titles = prepare_titles(config.title_path)

    if config.disable_escaping:
        logger.warning('disable_escaping is unsafe for untrusted presentations and may emit raw HTML/Markdown.')
    if config.enable_wmf:
        logger.warning('enable_wmf increases exposure to image parser vulnerabilities for untrusted presentations.')

    repair_output_dir = None
    if config.safe_output_root is not None:
        safe_root = Path(config.safe_output_root)
        safe_root.mkdir(parents=True, exist_ok=True)
        config.output_path = ensure_within_root(config.output_path, safe_root, 'output_path')
        if config.image_dir is not None:
            config.image_dir = ensure_within_root(config.image_dir, safe_root, 'image_dir')
        repair_output_dir = ensure_within_root(safe_root / 'repaired', safe_root, 'repair_output_dir')

    prs = load_pptx(config.pptx_path,
                    max_input_size_bytes=config.max_input_size_bytes,
                    repair_output_dir=repair_output_dir,
                    max_archive_members=config.max_archive_members,
                    max_archive_uncompressed_bytes=config.max_archive_uncompressed_bytes)

    logger.info("conversion started")

    reset_runtime_counters()
    ast = parse(config, prs)

    if str(config.output_path).endswith('.json'):
        with open(config.output_path, 'w') as f:
            f.write(ast.model_dump_json(indent=2))
        logger.info(f'presentation data saved to {config.output_path}')
        return

    if config.is_wiki:
        out = outputter.WikiFormatter(config)
    elif config.is_mdk:
        out = outputter.MadokoFormatter(config)
    elif config.is_qmd:
        out = outputter.QuartoFormatter(config)
    else:
        out = outputter.MarkdownFormatter(config)

    out.output(ast)
    logger.info(f'converted document saved to {config.output_path}')
