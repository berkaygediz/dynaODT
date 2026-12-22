# dynaodt

OpenDocument Text (`.odt`) to HTML converter written in pure standard-library
Python.

`dynaodt` reads `styles.xml` and `content.xml` from an ODT package, resolves
named, automatic, and inherited styles, and emits a self-contained HTML
fragment with inline CSS. Images are embedded as Base64 data URIs, so the
output requires no external files and can be inserted directly into Qt rich
text documents or web views.

## Features

- Named and automatic paragraph/text styles with parent-style inheritance.
- Headings via `text:outline-level` and heading style names.
- Bullet and numbered lists, including nested lists and list styles.
- Tables with column groups, repeated columns, and row/column spans.
- Inline spans with color, font, weight, style, decoration, super/subscript,
  line breaks, tabs, and explicit spaces.
- Inline images from `draw:frame` / `draw:image` as Base64 data URIs (SVG is
  preferred when both SVG and raster representations exist).
- Hyperlinks, paragraphs, and page-break/empty paragraph handling.

## Requirements

- Python **3.14+**
- Runtime dependencies: **none** (standard library only)

## Installation

Once published on PyPI:

```bash
pip install dynaodt
# or
uv add dynaodt
```

From the package directory:

```bash
pip install .
```

Editable development install from the repository root:

```bash
pip install -e packages/dynaodt
```

## Usage

```python
from dynaodt import ODTReadError, dynaODT

try:
    html = dynaODT("report.odt").convert_to_html()
except ODTReadError as error:
    print(f"Could not read document: {error}")
```

`convert_to_html()` returns an HTML fragment without a wrapper element. Empty
paragraphs become `<br>` and content elements are converted in document order.
The returned string is suitable for `QTextDocument.setHtml`, a browser
fragment, or further sanitisation by the calling application.

## API

| Symbol | Description |
| --- | --- |
| `dynaODT(odt_file_path)` | Reader object for an ODT package. |
| `.convert_to_html()` | Convert the package and return the HTML fragment. |
| `ODTReadError` | Raised for unreadable, malformed, or incomplete ODT packages. |
| `__version__` | Package version (`1.0.0`). |

`ODTReadError` covers missing files, non-ZIP data, invalid XML, and packages
that lack `content.xml`.

## Examples

A self-contained example is included in `examples/basic.py`. Run it from the
package directory:

```bash
python examples/basic.py
```

The example builds a minimal ODT package in a temporary directory, converts it with `dynaODT`, and prints the resulting HTML fragment.

## Building and releasing with uv

The package is self-contained and can be moved to its own repository without
changes. Build distributions with uv from the package directory:

```bash
uv build
```

This writes the 1.0.0 wheel and source distribution (`dist/*.whl` and
`dist/*.tar.gz`). The source distribution includes `src/`, `tests/`,
`examples/`, `README.md`, `LICENSE`, `SECURITY.md`, and `pyproject.toml`.

Upload to PyPI manually when a release is ready. Use an account-scoped API
token for a package's first upload and a project-scoped token afterwards:

```bash
UV_PUBLISH_TOKEN=... uv publish --trusted-publishing never
```

A tag matching `v*`, or a manual workflow run with a tag, triggers the
included `.github/workflows/release.yml`. The workflow tests the package on
Ubuntu and Windows, runs Ruff, runs the tests and example, builds the
distributions, and attaches the wheel and source distribution to the GitHub
release. It does not upload to PyPI.

## Security

Report security issues privately as described in [SECURITY.md](SECURITY.md).

## Tests

From the package directory:

```bash
python tests/run_all.py
```

The suite passes **10/10 checks**: version metadata, text and
heading conversion, lists, tables, embedded images, inline automatic styles,
malformed ZIP handling, missing `content.xml`, and missing-file handling.

## Notes and limits

- ODT packages are read with `zipfile` and `xml.etree.ElementTree`; macros and
  embedded scripts are not executed.
- CSS extraction covers the formatting properties used by common word
  processors rather than the complete ODF style vocabulary.
- The converter emits inline CSS for portability; document-level layout such
  as editing page geometry is handled by the consuming application.

## License

Apache License 2.0. See [LICENSE](LICENSE).
