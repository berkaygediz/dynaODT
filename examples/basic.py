"""Convert an in-memory ODT package to an HTML fragment."""

import tempfile
import zipfile
from pathlib import Path

from dynaodt import ODTReadError, dynaODT

CONTENT_XML = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
    xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
    xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
    xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    office:version="1.3">
  <office:automatic-styles>
    <style:style style:name="Strong" style:family="text">
      <style:text-properties fo:color="#0e211d" fo:font-weight="bold"/>
    </style:style>
  </office:automatic-styles>
  <office:body>
    <office:text>
      <text:h text:outline-level="1">Example report</text:h>
      <text:p>Hello <text:span text:style-name="Strong">Segmentillion</text:span>.</text:p>
      <text:list>
        <text:list-item><text:p>First item</text:p></text:list-item>
        <text:list-item><text:p>Second item</text:p></text:list-item>
      </text:list>
      <table:table>
        <table:table-column table:number-columns-repeated="2"/>
        <table:table-row>
          <table:table-cell><text:p>Name</text:p></table:table-cell>
          <table:table-cell><text:p>Value</text:p></table:table-cell>
        </table:table-row>
      </table:table>
    </office:text>
  </office:body>
</office:document-content>
"""


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "example.odt"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(
                "mimetype", "application/vnd.oasis.opendocument.text"
            )
            archive.writestr("content.xml", CONTENT_XML)
        try:
            html = dynaODT(path).convert_to_html()
        except ODTReadError as error:
            raise SystemExit(f"Could not convert ODT: {error}") from error
    print(html)


if __name__ == "__main__":
    main()
