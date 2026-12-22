import base64
import os
import sys
import tempfile
import zipfile

from dynaodt import ODTReadError, __version__, dynaODT

TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAFElEQVR4nGM8ISfHgA0wYRUdtBIA0MoBFD5jqJkAAAAASUVORK5CYII="
)

CONTENT_XML = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content
    xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
    xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
    xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
    xmlns:xlink="http://www.w3.org/1999/xlink"
    xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
    xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    office:version="1.3">
  <office:automatic-styles>
    <style:style style:name="T1" style:family="text">
      <style:text-properties fo:color="#ff0000" fo:font-weight="bold"/>
    </style:style>
  </office:automatic-styles>
  <office:body>
    <office:text>
      <text:h text:outline-level="1">Heading One</text:h>
      <text:p>Hello <text:span>ODT</text:span> <text:span text:style-name="T1">styled</text:span> world.</text:p>
      <text:list>
        <text:list-item><text:p>First item</text:p></text:list-item>
        <text:list-item><text:p>Second item</text:p></text:list-item>
      </text:list>
      <table:table>
        <table:table-column table:number-columns-repeated="2"/>
        <table:table-row>
          <table:table-cell><text:p>Cell A</text:p></table:table-cell>
          <table:table-cell><text:p>Cell B</text:p></table:table-cell>
        </table:table-row>
      </table:table>
      <text:p>
        <text:frame svg:width="8px" svg:height="8px">
          <draw:image xlink:href="Pictures/pixel.png" draw:mime-type="image/png"/>
        </text:frame>
      </text:p>
    </office:text>
  </office:body>
</office:document-content>
"""


def write_odt(path, *, content=CONTENT_XML, with_image=True):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        if content is not None:
            archive.writestr("content.xml", content)
        if with_image:
            archive.writestr("Pictures/pixel.png", TINY_PNG)


def expect_odt_error(path):
    try:
        dynaODT(path).convert_to_html()
    except ODTReadError:
        return True
    except Exception as error:  # noqa: BLE001
        return f"wrong error: {type(error).__name__}"
    return False


def main():
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    check("version", __version__ == "1.0.0", __version__)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "sample.odt")
        write_odt(path)
        html = dynaODT(path).convert_to_html()
        check("converts content", "Hello" in html and "ODT" in html, html[:120])
        check("converts heading", "<h1" in html and "Heading One" in html)
        check(
            "converts lists",
            "<ul" in html and "First item" in html and "Second item" in html,
        )
        check(
            "converts tables",
            "<table" in html and "Cell A" in html and "Cell B" in html,
        )
        check(
            "embeds images",
            "data:image/png;base64," in html and "<img" in html,
        )
        check(
            "applies inline styles",
            "color:#ff0000" in html and "font-weight:bold" in html,
        )

        malformed = os.path.join(tmp, "malformed.odt")
        with open(malformed, "wb") as handle:
            handle.write(b"not a zip archive")
        result = expect_odt_error(malformed)
        check("malformed ODT raises ODTReadError", result is True, result)

        no_content = os.path.join(tmp, "empty.odt")
        write_odt(no_content, content=None, with_image=False)
        result = expect_odt_error(no_content)
        check("missing content.xml raises ODTReadError", result is True, result)

        missing = os.path.join(tmp, "missing.odt")
        result = expect_odt_error(missing)
        check("missing file raises ODTReadError", result is True, result)

    passed = sum(results)
    print(f"RESULT: {passed}/{len(results)} CHECKS PASSED")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
