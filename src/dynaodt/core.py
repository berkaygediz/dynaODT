import base64
import logging
import mimetypes
import xml.etree.ElementTree as ET
import zipfile

logger = logging.getLogger(__name__)


class ODTReadError(Exception):
    """ODT parsing error."""


class dynaODT:
    def __init__(self, odt_file_path):
        self.odt_file_path = odt_file_path

        self.namespaces = {
            "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
            "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
            "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
            "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
            "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
            "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
            "xlink": "http://www.w3.org/1999/xlink",
            "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
        }

        self.zip_archive = None
        self.font_families = {}
        self.default_styles = {"paragraph": {}, "text": {}}
        self.custom_styles = {}
        self.list_styles = {}

    def get_full_xml_tag(self, namespace_prefix, tag_name):
        return f"{{{self.namespaces[namespace_prefix]}}}{tag_name}"

    def get_tag_name(self, xml_element):
        return xml_element.tag.split("}")[-1]

    def convert_to_html(self):
        try:
            with zipfile.ZipFile(self.odt_file_path, "r") as self.zip_archive:
                self.load_all_styles()

                xml_tree = ET.parse(self.zip_archive.open("content.xml"))
                root_element = xml_tree.getroot()
                document_body = root_element.find(".//office:text", self.namespaces)

                if document_body is None:
                    return ""

                html_parts = []
                for element in document_body:
                    html_parts.append(self.convert_element_to_html(element))

                return "".join(html_parts)

        except (
            OSError,
            ValueError,
            KeyError,
            zipfile.BadZipFile,
            ET.ParseError,
        ) as error:
            raise ODTReadError(f"ODT reading error: {error!s}") from error

    def load_all_styles(self):
        for file_name in ["styles.xml", "content.xml"]:
            try:
                xml_tree = ET.parse(self.zip_archive.open(file_name))

                for font_node in xml_tree.findall(
                    ".//style:font-face", self.namespaces
                ):
                    font_name = font_node.get(
                        self.get_full_xml_tag("style", "name")
                    )
                    font_family = font_node.get(
                        self.get_full_xml_tag("svg", "font-family")
                    )
                    if font_name and font_family:
                        self.font_families[font_name] = font_family

                for default_style in xml_tree.findall(
                    ".//style:default-style", self.namespaces
                ):
                    style_family = default_style.get(
                        self.get_full_xml_tag("style", "family")
                    )
                    if style_family in self.default_styles:
                        paragraph_node = default_style.find(
                            "style:paragraph-properties", self.namespaces
                        )
                        text_node = default_style.find(
                            "style:text-properties", self.namespaces
                        )

                        if paragraph_node is not None and style_family == "paragraph":
                            for attribute in ["margin-bottom", "line-height"]:
                                value = paragraph_node.get(
                                    self.get_full_xml_tag("fo", attribute)
                                )
                                if value:
                                    self.default_styles["paragraph"][attribute] = value

                        if text_node is not None:
                            font_name = text_node.get(
                                self.get_full_xml_tag("style", "font-name")
                            )
                            font_size = text_node.get(
                                self.get_full_xml_tag("fo", "font-size")
                            )
                            if font_name:
                                self.default_styles["text"]["font-family"] = font_name
                            if font_size:
                                self.default_styles["text"]["font-size"] = font_size

                for style_node in xml_tree.findall(".//style:style", self.namespaces):
                    style_name = style_node.get(
                        self.get_full_xml_tag("style", "name")
                    )
                    if not style_name:
                        continue

                    css_properties = self.extract_css_from_node(style_node)
                    self.custom_styles[style_name] = {
                        "css": css_properties,
                        "parent": style_node.get(
                            self.get_full_xml_tag("style", "parent-style-name")
                        ),
                        "outline_level": style_node.get(
                            self.get_full_xml_tag("style", "default-outline-level")
                        ),
                    }

                for list_style in xml_tree.findall(
                    ".//text:list-style", self.namespaces
                ):
                    list_name = list_style.get(
                        self.get_full_xml_tag("style", "name")
                    )
                    if not list_name:
                        continue

                    list_levels = {}
                    for level_node in list_style:
                        level_number = int(
                            level_node.get(self.get_full_xml_tag("text", "level"), "1")
                        )
                        level_info = {
                            "type": "ul",
                            "list_style_type": "disc",
                            "margin_left": "0.5in",
                        }

                        if level_node.tag.endswith("list-level-style-bullet"):
                            bullet_char = level_node.get(
                                self.get_full_xml_tag("text", "bullet-char")
                            )
                            level_info["list_style_type"] = {
                                "o": "circle",
                                "\uf0b7": "disc",
                            }.get(bullet_char, "square")

                        elif level_node.tag.endswith("list-level-style-number"):
                            level_info["type"] = "ol"
                            number_format = level_node.get(
                                self.get_full_xml_tag("style", "num-format")
                            )
                            level_info["list_style_type"] = {
                                "1": "decimal",
                                "a": "lower-alpha",
                                "i": "lower-roman",
                            }.get(number_format, "decimal")

                        level_properties_node = level_node.find(
                            "style:list-level-properties", self.namespaces
                        )
                        if level_properties_node is not None:
                            space_before = level_properties_node.get(
                                self.get_full_xml_tag("text", "space-before"), "0in"
                            )
                            min_label_width = level_properties_node.get(
                                self.get_full_xml_tag("text", "min-label-width"),
                                "0.25in",
                            )
                            level_info["margin_left"] = level_properties_node.get(
                                self.get_full_xml_tag("fo", "margin-left"),
                                f"calc({space_before} + {min_label_width})",
                            )

                        list_levels[level_number] = level_info
                    self.list_styles[list_name] = list_levels
            except Exception:
                logger.debug("list styles skipped", exc_info=True)

    def extract_css_from_node(self, style_node):
        css_properties = {}

        paragraph_node = style_node.find("style:paragraph-properties", self.namespaces)
        if paragraph_node is not None:
            for attribute in [
                "text-align",
                "margin",
                "margin-left",
                "margin-top",
                "margin-bottom",
                "text-indent",
                "line-height",
                "border",
                "padding",
            ]:
                value = paragraph_node.get(self.get_full_xml_tag("fo", attribute))
                if value and value != "none":
                    css_properties[attribute] = value

        text_node = style_node.find("style:text-properties", self.namespaces)
        if text_node is not None:
            for attribute in ["font-size", "color", "background-color"]:
                value = text_node.get(self.get_full_xml_tag("fo", attribute))
                if value:
                    css_properties[attribute] = value

            if text_node.get(self.get_full_xml_tag("fo", "font-weight")) == "bold":
                css_properties["font-weight"] = "bold"
            if text_node.get(self.get_full_xml_tag("fo", "font-style")) == "italic":
                css_properties["font-style"] = "italic"

            has_underline = (
                text_node.get(self.get_full_xml_tag("style", "text-underline-style"))
                == "solid"
                or text_node.get(self.get_full_xml_tag("style", "text-underline-type"))
                == "single"
            )
            if has_underline:
                css_properties["text-decoration"] = "underline"

            has_strikethrough = (
                text_node.get(self.get_full_xml_tag("style", "text-line-through-style"))
                == "solid"
                or text_node.get(
                    self.get_full_xml_tag("style", "text-line-through-type")
                )
                == "single"
            )
            if has_strikethrough:
                css_properties["text-decoration"] = "line-through"

            font_name = text_node.get(self.get_full_xml_tag("style", "font-name"))
            if font_name:
                real_font_family = self.font_families.get(font_name, font_name)
                css_properties["font-family"] = f"'{real_font_family}'"

            position_value = text_node.get(self.get_full_xml_tag("style", "position"))
            if position_value:
                if "super" in position_value:
                    css_properties["vertical-align"] = "super"
                elif "sub" in position_value:
                    css_properties["vertical-align"] = "sub"

        table_node = style_node.find("style:table-properties", self.namespaces)
        if table_node is not None:
            table_width = table_node.get(self.get_full_xml_tag("style", "width"))
            if table_width:
                css_properties["width"] = table_width

        column_node = style_node.find("style:table-column-properties", self.namespaces)
        if column_node is not None:
            column_width = column_node.get(
                self.get_full_xml_tag("style", "column-width")
            )
            if column_width:
                css_properties["column-width"] = column_width

        return css_properties

    def combine_parent_and_own_css(self, style_name):
        if not style_name or style_name not in self.custom_styles:
            final_css = self.default_styles["paragraph"].copy()
            final_css.update(self.default_styles["text"])
            return final_css

        style_chain = []
        current_style_name = style_name

        while current_style_name and current_style_name in self.custom_styles:
            style_chain.append(current_style_name)
            current_style_name = self.custom_styles[current_style_name].get("parent")

        final_css = self.default_styles["paragraph"].copy()
        final_css.update(self.default_styles["text"])

        for name in reversed(style_chain):
            final_css.update(self.custom_styles[name]["css"])

        return final_css

    def create_html_style_attribute(self, style_name):
        css_properties = self.combine_parent_and_own_css(style_name)
        if not css_properties:
            return ""

        text_decorations = []
        if css_properties.get("text-decoration") == "underline":
            text_decorations.append("underline")
        if css_properties.get("text-decoration") == "line-through":
            text_decorations.append("line-through")

        if text_decorations:
            css_properties["text-decoration"] = " ".join(text_decorations)

        css_string = ";".join(f"{key}:{value}" for key, value in css_properties.items())
        return f' style="{css_string}"' if css_string else ""

    def find_heading_level(self, style_name):
        if not style_name:
            return None

        visited_styles = set()
        current_style_name = style_name

        while (
            current_style_name
            and current_style_name in self.custom_styles
            and current_style_name not in visited_styles
        ):
            style_data = self.custom_styles[current_style_name]

            if style_data["outline_level"]:
                try:
                    return int(style_data["outline_level"])
                except Exception:
                    logger.debug("no outline level", exc_info=True)

            lower_name = current_style_name.lower().replace("_20_", " ")
            if lower_name == "title":
                return 1
            if lower_name == "subtitle":
                return 2
            if lower_name.startswith("heading"):
                try:
                    return int(lower_name.split(" ")[1])
                except ValueError:
                    return 1

            visited_styles.add(current_style_name)
            current_style_name = style_data["parent"]

        return None

    def convert_element_to_html(self, element, list_depth=0):
        tag_name = self.get_tag_name(element)

        if tag_name in ("p", "h"):
            inner_html = self.convert_inline_elements_to_html(element)
            style_name = element.get(self.get_full_xml_tag("text", "style-name"))
            style_attribute = self.create_html_style_attribute(style_name)

            if tag_name == "h":
                outline_level = element.get(
                    self.get_full_xml_tag("text", "outline-level"), "1"
                )
                html_tag = f"h{outline_level}"
            else:
                heading_level = self.find_heading_level(style_name)
                html_tag = f"h{heading_level}" if heading_level else "p"

            if inner_html.strip():
                return f"<{html_tag}{style_attribute}>{inner_html}</{html_tag}>"
            else:
                return "<br>"

        elif tag_name == "list":
            list_items_html = []
            has_paragraph_inside = False

            for list_item in element.findall("text:list-item", self.namespaces):
                paragraph_parts = []
                nested_list_parts = []

                for child in list_item:
                    child_tag = self.get_tag_name(child)
                    if child_tag == "list":
                        nested_list_parts.append(
                            self.convert_element_to_html(child, list_depth + 1)
                        )
                    elif child_tag in ("p", "h"):
                        has_paragraph_inside = True
                        paragraph_parts.append(
                            self.convert_element_to_html(child, list_depth + 1)
                        )

                if paragraph_parts:
                    list_items_html.append(
                        f"<li>{''.join(paragraph_parts + nested_list_parts)}</li>"
                    )
                else:
                    list_items_html.extend(nested_list_parts)

            if not has_paragraph_inside:
                return "".join(list_items_html)

            list_name = element.get(self.get_full_xml_tag("text", "style-name"))
            default_level_info = {
                "type": "ul",
                "list_style_type": "disc",
                "margin_left": "0.5in",
            }
            level_info = self.list_styles.get(list_name, {}).get(
                list_depth + 1, default_level_info
            )

            list_type = level_info["type"]
            list_margin = level_info["margin_left"]
            list_bullet_style = level_info["list_style_type"]

            return f'<{list_type} style="margin-left:{list_margin};padding-left:0.5em;list-style-type:{list_bullet_style};">{"".join(list_items_html)}</{list_type}>'

        elif tag_name == "table":
            table_rows_html = [
                '<table border="1" style="border-collapse:collapse;width:100%;">'
            ]

            column_elements = element.findall("table:table-column", self.namespaces)
            if column_elements:
                table_rows_html.append("<colgroup>")
                for col_element in column_elements:
                    col_style_name = col_element.get(
                        self.get_full_xml_tag("table", "style-name")
                    )
                    col_css = self.combine_parent_and_own_css(col_style_name)
                    col_width = col_css.get("column-width", "")

                    repeat_count = int(
                        col_element.get(
                            self.get_full_xml_tag("table", "number-columns-repeated"),
                            "1",
                        )
                    )

                    for _ in range(repeat_count):
                        if col_width:
                            table_rows_html.append(
                                f'<col style="width:{col_width};min-width:{col_width};">'
                            )
                        else:
                            table_rows_html.append("<col>")
                table_rows_html.append("</colgroup>")

            for row in element.findall(".//table:table-row", self.namespaces):
                table_rows_html.append("<tr>")
                for cell in row.findall(".//table:table-cell", self.namespaces):
                    cell_content = "".join(
                        self.convert_inline_elements_to_html(paragraph)
                        for paragraph in cell.findall(".//text:p", self.namespaces)
                    )

                    cell_attributes = ""
                    colspan = cell.get(
                        self.get_full_xml_tag("table", "number-columns-spanned")
                    )
                    if colspan:
                        cell_attributes += f' colspan="{colspan}"'
                    rowspan = cell.get(
                        self.get_full_xml_tag("table", "number-rows-spanned")
                    )
                    if rowspan:
                        cell_attributes += f' rowspan="{rowspan}"'

                    table_rows_html.append(
                        f'<td{cell_attributes} style="word-wrap:break-word; overflow-wrap:break-word;">{cell_content}</td>'
                    )
                table_rows_html.append("</tr>")

            table_rows_html.append("</table>")
            return "".join(table_rows_html)
        return ""

    def convert_inline_elements_to_html(self, element):
        parts = [element.text] if element.text else []

        for child in element:
            child_tag = self.get_tag_name(child)

            if child_tag == "line-break":
                parts.append("<br>")
            elif child_tag == "tab":
                parts.append("&emsp;&emsp;")
            elif child_tag == "s":
                space_count = int(child.get(self.get_full_xml_tag("text", "c"), "1"))
                parts.append("&nbsp;" * space_count)
            elif child_tag == "frame":
                image_list = child.findall("draw:image", self.namespaces)
                if image_list:
                    image_node = image_list[0]
                    for img in image_list:
                        if (
                            img.get(self.get_full_xml_tag("draw", "mime-type"))
                            == "image/svg+xml"
                        ):
                            image_node = img
                            break

                    image_path = image_node.get(
                        self.get_full_xml_tag("xlink", "href"), ""
                    ).lstrip("./")
                    if image_path in self.zip_archive.namelist():
                        with self.zip_archive.open(image_path) as image_file:
                            image_base64_data = base64.b64encode(
                                image_file.read()
                            ).decode()
                            image_mime_type = (
                                image_node.get(
                                    self.get_full_xml_tag("draw", "mime-type")
                                )
                                or mimetypes.guess_type(image_path)[0]
                                or "image/png"
                            )

                            width_value = child.get(
                                self.get_full_xml_tag("svg", "width"), ""
                            )
                            height_value = child.get(
                                self.get_full_xml_tag("svg", "height"), ""
                            )

                            image_style = "max-width:100%;height:auto;"
                            if width_value:
                                image_style += f"width:{width_value};"
                            if height_value:
                                image_style += f"height:{height_value};"

                            parts.append(
                                f'<img src="data:{image_mime_type};base64,{image_base64_data}" style="{image_style}"/>'
                            )

            elif child_tag == "a":
                link_url = child.get(self.get_full_xml_tag("xlink", "href"))
                link_text = self.convert_inline_elements_to_html(child)
                parts.append(f'<a href="{link_url}">{link_text}</a>')

            elif child_tag == "span":
                style_name = child.get(self.get_full_xml_tag("text", "style-name"))
                style_attribute = self.create_html_style_attribute(style_name)
                inner_text = self.convert_inline_elements_to_html(child)

                css_properties = self.combine_parent_and_own_css(style_name)
                if css_properties.get("vertical-align") == "super":
                    parts.append(f"<sup>{inner_text}</sup>")
                elif css_properties.get("vertical-align") == "sub":
                    parts.append(f"<sub>{inner_text}</sub>")
                else:
                    if style_attribute:
                        parts.append(f"<span{style_attribute}>{inner_text}</span>")
                    else:
                        parts.append(inner_text)
            else:
                parts.append(self.convert_inline_elements_to_html(child))

            if child.tail:
                parts.append(child.tail)

        return "".join(parts)


# Usage:
