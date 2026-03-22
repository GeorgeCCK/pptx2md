# Security Best Practices Report

Project: `pptx2md`
Review date: 2026-03-22
Reviewer: Codex

## Executive Summary

This repository is a Python CLI/library that converts untrusted `.pptx` content into Markdown, Quarto, Madoko, and TiddlyWiki output, and can also extract and transform embedded images. The main security risks are not classic server-side injection bugs, but unsafe handling of attacker-controlled presentation content that is later re-emitted into rich markup or passed into complex image parsers.

Current status after remediation work on 2026-03-22:

- 2 previously High severity findings have been substantially mitigated in code and documentation.
- 1 Medium severity finding related to denial-of-service from unbounded parsing and image extraction work.
- 1 Low severity finding related to arbitrary file writes when the library is embedded into larger automation or service contexts.

The project still does not define a hard trust boundary for input PPTX files. The current defaults are materially safer than before, but service-style or internet-facing use still needs resource limits and output-path confinement.

## Scope and Method

Reviewed local source code in:

- `pptx2md/__main__.py`
- `pptx2md/entry.py`
- `pptx2md/parser.py`
- `pptx2md/outputter.py`
- `pptx2md/utils.py`
- `pptx2md/image.py`
- `pptx2md/multi_column.py`
- `pptx2md/types.py`
- `pyproject.toml`

This was a code and configuration review only. I did not verify the latest third-party CVEs from the internet in this pass.

## Remediated High Severity

### SEC-001: Untrusted presentation content is emitted into Markdown/HTML without safe output encoding

Status: Mitigated on 2026-03-22.

Impact: Before remediation, a malicious PPTX could inject active links or raw HTML into generated documents, which could become XSS or content-injection when the output was rendered or published by downstream tools.

Affected code:

- `pptx2md/outputter.py:55`
- `pptx2md/outputter.py:78`
- `pptx2md/outputter.py:109`
- `pptx2md/outputter.py:113`
- `pptx2md/outputter.py:161`
- `pptx2md/outputter.py:166`
- `pptx2md/outputter.py:180`
- `pptx2md/outputter.py:229`
- `pptx2md/outputter.py:280`
- `pptx2md/outputter.py:326`
- `pptx2md/outputter.py:384`
- `pptx2md/outputter.py:426`
- `pptx2md/outputter.py:459`
- `pptx2md/parser.py:114`
- `README.md:81`
- `README.md:83`
- `pptx2md/entry.py:29`

Remediation:

- Titles and presenter notes are now sanitized before being emitted.
- Hyperlink URLs are now allowlisted to `http`, `https`, and `mailto`; other schemes are neutralized by dropping the link wrapper.
- Raw HTML `<img>` attribute values are HTML-escaped before emission.
- The CLI and README now explicitly warn that `--disable-escaping` is unsafe for untrusted input.

Residual risk:

- `--disable-escaping` still intentionally re-enables unsafe output for compatibility, so this remains dangerous if callers process untrusted presentations.
- Colored text is still rendered using raw HTML `<span>` tags, although the text payload now passes through escaping first and the color value is derived from RGB tuples rather than free-form user input.

Verification evidence:

- `sanitize_text()` is applied to titles, notes, and text runs before emission.
- `get_safe_hyperlink()` filters schemes and percent-encodes URL components.
- `escape_html_attr()` is used before writing HTML image tags.
- Regression coverage exists in `tests/test_security_hardening.py`.

### SEC-002: WMF conversion sends untrusted embedded files into high-risk image parsing/delegate chains

Status: Mitigated on 2026-03-22.

Impact: Before remediation, processing attacker-controlled embedded WMF images through Pillow/Wand/ImageMagick could expose the host to parser bugs, delegate abuse, or command-execution-class vulnerabilities in the underlying imaging stack.

Affected code:

- `pptx2md/parser.py:161`
- `pptx2md/parser.py:184`
- `pptx2md/parser.py:191`
- `pptx2md/parser.py:196`
- `pptx2md/image.py:19`
- `pptx2md/image.py:33`
- `pptx2md/__main__.py:35`
- `pptx2md/types.py:45`
- `pptx2md/entry.py:31`
- `README.md:85`
- `README.md:98`

Remediation:

- WMF conversion is no longer attempted by default.
- Conversion is now gated behind an explicit `--enable-wmf` / `enable_wmf=True` opt-in.
- If conversion is not enabled, WMF files are extracted but left unparsed.
- Documentation and runtime logging now call out the risk of enabling WMF conversion for untrusted inputs.

Residual risk:

- The opt-in path still uses Pillow and may fall back to Wand/ImageMagick, so enabling WMF conversion on untrusted files remains high risk.
- `pptx2md/image.py` still exposes a helper that imports Wand directly; it is not on the main CLI path, but it remains part of the library surface.

Recommendations:

- Keep WMF conversion opt-in.
- If conversion is required, document or enforce a hardened deployment model with restrictive ImageMagick policy, disabled dangerous coders/delegates, and sandboxed execution.
- Consider deprecating or removing the direct Wand helper in `pptx2md/image.py` unless there is a maintained use case.

## Medium Severity

### SEC-003: Unbounded parsing, extraction, and rendering work can be abused for denial of service

Impact: A malicious or simply huge PPTX can drive excessive CPU, memory, and disk usage during parsing, image extraction, archive repair, and multi-column inference.

Affected code:

- `pptx2md/utils.py:29`
- `pptx2md/utils.py:30`
- `pptx2md/utils.py:62`
- `pptx2md/parser.py:170`
- `pptx2md/parser.py:176`
- `pptx2md/parser.py:187`
- `pptx2md/multi_column.py:73`
- `pptx2md/multi_column.py:78`
- `pptx2md/multi_column.py:83`
- `pptx2md/multi_column.py:216`
- `pptx2md/multi_column.py:221`

Details:

- `Presentation(file_path)` parses a user-controlled zip/XML document with no size or member-count limits.
- `fix_null_rels()` unpacks the full archive to disk, which increases exposure to decompression bombs and storage exhaustion.
- Embedded image blobs are written directly to disk with no size cap.
- WMF conversion can amplify CPU and memory usage.
- Multi-column detection runs numerical fitting over slide geometry and is documented as "very slow"; there is no input-based cutoff.

Recommendations:

- Define and enforce maximum input file size, maximum extracted media size, maximum slide count, and maximum image count.
- Refuse to repair or unpack archives above a configured threshold.
- Add a safe mode that disables `--try-multi-column` and WMF conversion for untrusted input.
- Consider timeouts or worker isolation if this library is used in automation or services.

## Low Severity

### SEC-004: Caller-controlled output paths enable arbitrary file writes in embedded/service use cases

Impact: If this library is wrapped by a higher-privilege service and paths are derived from untrusted user input, an attacker could overwrite arbitrary writable files on the host.

Affected code:

- `pptx2md/__main__.py:31`
- `pptx2md/__main__.py:32`
- `pptx2md/entry.py:36`
- `pptx2md/outputter.py:29`
- `pptx2md/outputter.py:30`
- `pptx2md/parser.py:170`
- `pptx2md/parser.py:173`
- `pptx2md/utils.py:51`

Details:

- The tool intentionally allows arbitrary `output_path` and `image_dir` values.
- This is normal for a local CLI, but unsafe if these values are taken from remote requests without validation.
- The repair flow for corrupt PPTX files writes a sibling `*_purged.pptx` file next to the original source path.

Recommendations:

- If this package is embedded into a service, constrain outputs to a dedicated working directory.
- Resolve and validate all paths before write operations.
- Reject parent-directory traversal and absolute paths when the caller is untrusted.
- Consider adding an optional safe output root in `ConversionConfig`.

## Additional Observations

- Broad bare `except:` blocks in `pptx2md/parser.py:116`, `pptx2md/parser.py:249`, `pptx2md/parser.py:264`, and `pptx2md/utils.py:70` reduce visibility into malformed-input behavior. This is mostly an auditability and incident-response concern rather than a direct vulnerability.
- `pptx2md/utils.py:84` through `pptx2md/utils.py:87` can crash on empty lines in the title file. This is a reliability issue and minor denial-of-service vector for service wrappers.

## Recommended Remediation Order

1. Add resource limits for PPTX size, extracted media, and expensive parsing paths.
2. Add optional path confinement for service/embedded use cases.
3. Decide whether `--disable-escaping` should remain available, or be replaced with a more explicit legacy/unsafe mode.
4. Decide whether the unused direct Wand helper in `pptx2md/image.py` should be deprecated or removed.

## Closing Note

For a local developer CLI used only on trusted presentations, the current defaults are in much better shape than the original review baseline. For CI pipelines, document ingestion systems, or any workflow that processes untrusted PPTX files and publishes the result, the remaining Medium and Low severity items still matter and should be addressed before treating the tool as safe-by-default.
