"""Constructor OOXML reutilizable para reportes y actas de la Práctica 6."""
from __future__ import annotations

import shutil
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree
from PIL import Image

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"
XML_NS = "http://www.w3.org/XML/1998/namespace"

W = f"{{{W_NS}}}"
R = f"{{{R_NS}}}"
WP = f"{{{WP_NS}}}"
A = f"{{{A_NS}}}"
PIC = f"{{{PIC_NS}}}"

C_NAVY = "1F3B57"
C_BLUE = "2A6F97"
C_PURPLE = "6A4C93"
C_ROW_ALT = "EAF2F8"
C_CODE_BG = "F4F6F8"
C_CALLOUT_BG = "EBF5FB"
C_BORDER = "CBD5E1"
C_MUTED = "5A6570"
C_TEXT = "1E293B"

CONTENT_WIDTH_CM = 17.19
TWIPS_PER_CM = 566.9291
EMU_PER_CM = 360000


def cm_to_twips(cm: float) -> int:
    return int(round(cm * TWIPS_PER_CM))


def cm_to_emu(cm: float) -> int:
    return int(round(cm * EMU_PER_CM))


def sub(parent: etree._Element, tag: str, attrib: dict[str, str] | None = None, text: str | None = None) -> etree._Element:
    node = etree.SubElement(parent, tag, attrib or {})
    if text is not None:
        node.text = text
    return node


class DocxBuilder:
    def __init__(self, *, doc_title: str, header_text: str) -> None:
        self.doc_title = doc_title
        self.header_text = header_text
        nsmap = {"w": W_NS, "r": R_NS, "wp": WP_NS, "a": A_NS, "pic": PIC_NS}
        self.doc = etree.Element(W + "document", nsmap=nsmap)
        self.body = sub(self.doc, W + "body")
        self.images: list[tuple[str, str, bytes]] = []
        self.next_rid = 10
        self.next_img_id = 1

    def _add_rpr(self, r, *, font="Calibri", size_pt=None, bold=False, italic=False, color=None):
        rpr = sub(r, W + "rPr")
        sub(rpr, W + "rFonts", {W + "ascii": font, W + "hAnsi": font, W + "cs": font})
        if bold:
            sub(rpr, W + "b")
        if italic:
            sub(rpr, W + "i")
        if color:
            sub(rpr, W + "color", {W + "val": color})
        if size_pt is not None:
            hp = str(int(round(size_pt * 2)))
            sub(rpr, W + "sz", {W + "val": hp})
            sub(rpr, W + "szCs", {W + "val": hp})

    def add_heading(self, text: str, level: int = 1) -> None:
        style_map = {1: "Heading1", 2: "Heading2", 3: "Heading3"}
        size_map = {1: 15.0, 2: 12.2, 3: 10.8}
        color_map = {1: C_NAVY, 2: C_BLUE, 3: C_PURPLE}
        before_map = {1: 220, 2: 170, 3: 120}
        p = sub(self.body, W + "p")
        ppr = sub(p, W + "pPr")
        sub(ppr, W + "pStyle", {W + "val": style_map[level]})
        sub(ppr, W + "keepNext")
        sub(ppr, W + "keepLines")
        sub(ppr, W + "spacing", {W + "before": str(before_map[level]), W + "after": "75"})
        if level == 1:
            pbdr = sub(ppr, W + "pBdr")
            sub(pbdr, W + "bottom", {W + "val": "single", W + "sz": "8", W + "space": "3", W + "color": C_BLUE})
        r = sub(p, W + "r")
        self._add_rpr(r, size_pt=size_map[level], bold=True, color=color_map[level])
        t = sub(r, W + "t", text=text)
        t.set(f"{{{XML_NS}}}space", "preserve")

    def add_para(self, text="", *, bold=False, italic=False, size_pt=10.0, align="both", color=C_TEXT, space_before=0, space_after=85, keep_next=False):
        p = sub(self.body, W + "p")
        ppr = sub(p, W + "pPr")
        if keep_next:
            sub(ppr, W + "keepNext")
        sub(ppr, W + "spacing", {W + "before": str(space_before), W + "after": str(space_after), W + "line": "265", W + "lineRule": "auto"})
        if align:
            sub(ppr, W + "jc", {W + "val": align})
        if text:
            for idx, part in enumerate(text.split("\n")):
                r = sub(p, W + "r")
                self._add_rpr(r, size_pt=size_pt, bold=bold, italic=italic, color=color)
                if idx > 0:
                    sub(r, W + "br")
                t = sub(r, W + "t", text=part)
                t.set(f"{{{XML_NS}}}space", "preserve")

    def add_bullet(self, lead: str, body: str = "", *, numbered: bool = False) -> None:
        p = sub(self.body, W + "p")
        ppr = sub(p, W + "pPr")
        sub(ppr, W + "pStyle", {W + "val": "ListParagraph"})
        numpr = sub(ppr, W + "numPr")
        sub(numpr, W + "ilvl", {W + "val": "0"})
        sub(numpr, W + "numId", {W + "val": "2" if numbered else "1"})
        sub(ppr, W + "spacing", {W + "before": "0", W + "after": "52", W + "line": "258", W + "lineRule": "auto"})
        sub(ppr, W + "jc", {W + "val": "both"})
        if body:
            r1 = sub(p, W + "r")
            self._add_rpr(r1, size_pt=9.7, bold=True, color=C_NAVY)
            t1 = sub(r1, W + "t", text=lead)
            t1.set(f"{{{XML_NS}}}space", "preserve")
            r2 = sub(p, W + "r")
            self._add_rpr(r2, size_pt=9.7, bold=False, color=C_TEXT)
            t2 = sub(r2, W + "t", text=body)
            t2.set(f"{{{XML_NS}}}space", "preserve")
        else:
            r = sub(p, W + "r")
            self._add_rpr(r, size_pt=9.7, bold=False, color=C_TEXT)
            t = sub(r, W + "t", text=lead)
            t.set(f"{{{XML_NS}}}space", "preserve")

    def add_callout(self, title: str, text: str, *, bg: str = C_CALLOUT_BG, border_color: str = C_BLUE) -> None:
        tbl = sub(self.body, W + "tbl")
        tblpr = sub(tbl, W + "tblPr")
        sub(tblpr, W + "tblW", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM)), W + "type": "dxa"})
        sub(tblpr, W + "jc", {W + "val": "center"})
        borders = sub(tblpr, W + "tblBorders")
        for s in ("top", "bottom", "right"):
            sub(borders, W + s, {W + "val": "single", W + "sz": "4", W + "space": "0", W + "color": C_BORDER})
        sub(borders, W + "left", {W + "val": "single", W + "sz": "24", W + "space": "0", W + "color": border_color})
        sub(sub(tbl, W + "tblGrid"), W + "gridCol", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM))})
        tr = sub(tbl, W + "tr")
        sub(sub(tr, W + "trPr"), W + "cantSplit")
        tc = sub(tr, W + "tc")
        tcpr = sub(tc, W + "tcPr")
        sub(tcpr, W + "tcW", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM)), W + "type": "dxa"})
        sub(tcpr, W + "shd", {W + "val": "clear", W + "color": "auto", W + "fill": bg})
        tcmar = sub(tcpr, W + "tcMar")
        for side, val in (("top", 90), ("bottom", 90), ("left", 150), ("right", 140)):
            sub(tcmar, W + side, {W + "w": str(val), W + "type": "dxa"})
        p = sub(tc, W + "p")
        ppr = sub(p, W + "pPr")
        sub(ppr, W + "spacing", {W + "before": "0", W + "after": "30", W + "line": "250", W + "lineRule": "auto"})
        sub(ppr, W + "jc", {W + "val": "both"})
        r1 = sub(p, W + "r")
        self._add_rpr(r1, size_pt=9.5, bold=True, color=C_NAVY)
        t1 = sub(r1, W + "t", text=title + " ")
        t1.set(f"{{{XML_NS}}}space", "preserve")
        for idx, part in enumerate(text.split("\n")):
            r2 = sub(p, W + "r")
            self._add_rpr(r2, size_pt=9.4, bold=False, color=C_TEXT)
            if idx > 0:
                sub(r2, W + "br")
            t2 = sub(r2, W + "t", text=part)
            t2.set(f"{{{XML_NS}}}space", "preserve")
        self.add_para("", space_after=55)

    def add_code(self, code: str, *, caption: str | None = None, font_size: float = 7.2) -> None:
        if caption:
            self.add_para(caption, bold=True, size_pt=8.7, color=C_BLUE, align="left", space_before=35, space_after=25, keep_next=True)
        tbl = sub(self.body, W + "tbl")
        tblpr = sub(tbl, W + "tblPr")
        sub(tblpr, W + "tblW", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM)), W + "type": "dxa"})
        sub(tblpr, W + "jc", {W + "val": "center"})
        borders = sub(tblpr, W + "tblBorders")
        for b in ("top", "bottom", "left", "right"):
            sub(borders, W + b, {W + "val": "single", W + "sz": "4", W + "space": "0", W + "color": C_BORDER})
        sub(sub(tbl, W + "tblGrid"), W + "gridCol", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM))})
        tr = sub(tbl, W + "tr")
        lines_list = code.strip("\n").splitlines()
        if len(lines_list) <= 22:
            sub(sub(tr, W + "trPr"), W + "cantSplit")
        tc = sub(tr, W + "tc")
        tcpr = sub(tc, W + "tcPr")
        sub(tcpr, W + "tcW", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM)), W + "type": "dxa"})
        sub(tcpr, W + "shd", {W + "val": "clear", W + "color": "auto", W + "fill": C_CODE_BG})
        tcmar = sub(tcpr, W + "tcMar")
        for side, val in (("top", 75), ("bottom", 75), ("left", 110), ("right", 110)):
            sub(tcmar, W + side, {W + "w": str(val), W + "type": "dxa"})
        p = sub(tc, W + "p")
        sub(p, W + "pPr")
        for i, line in enumerate(lines_list):
            r = sub(p, W + "r")
            self._add_rpr(r, font="DejaVu Sans Mono", size_pt=font_size, color="1E293B")
            if i > 0:
                sub(r, W + "br")
            t = sub(r, W + "t", text=line)
            t.set(f"{{{XML_NS}}}space", "preserve")
        self.add_para("", space_after=55)

    def add_table(self, headers, rows, widths_cm=None, *, font_size=8.3, right_align_cols=None):
        ncols = len(headers)
        if widths_cm is None:
            widths_cm = [CONTENT_WIDTH_CM / ncols] * ncols
        else:
            tot = sum(widths_cm)
            widths_cm = [w * CONTENT_WIDTH_CM / tot for w in widths_cm]
        right_align_cols = right_align_cols or set()
        tbl = sub(self.body, W + "tbl")
        tblpr = sub(tbl, W + "tblPr")
        sub(tblpr, W + "tblW", {W + "w": str(cm_to_twips(CONTENT_WIDTH_CM)), W + "type": "dxa"})
        sub(tblpr, W + "tblLayout", {W + "type": "fixed"})
        sub(tblpr, W + "jc", {W + "val": "center"})
        borders = sub(tblpr, W + "tblBorders")
        for b in ("top", "bottom", "left", "right", "insideH", "insideV"):
            sub(borders, W + b, {W + "val": "single", W + "sz": "4", W + "space": "0", W + "color": C_BORDER})
        grid = sub(tbl, W + "tblGrid")
        for w in widths_cm:
            sub(grid, W + "gridCol", {W + "w": str(cm_to_twips(w))})

        def add_row(vals, is_header=False, alt=False):
            tr = sub(tbl, W + "tr")
            trpr = sub(tr, W + "trPr")
            sub(trpr, W + "cantSplit")
            if is_header:
                sub(trpr, W + "tblHeader")
            for ci, val in enumerate(vals):
                tc = sub(tr, W + "tc")
                tcpr = sub(tc, W + "tcPr")
                sub(tcpr, W + "tcW", {W + "w": str(cm_to_twips(widths_cm[ci])), W + "type": "dxa"})
                sub(tcpr, W + "vAlign", {W + "val": "center"})
                if is_header:
                    sub(tcpr, W + "shd", {W + "val": "clear", W + "color": "auto", W + "fill": C_NAVY})
                elif alt:
                    sub(tcpr, W + "shd", {W + "val": "clear", W + "color": "auto", W + "fill": C_ROW_ALT})
                tcmar = sub(tcpr, W + "tcMar")
                for side, v in (("top", 48), ("bottom", 48), ("left", 75), ("right", 75)):
                    sub(tcmar, W + side, {W + "w": str(v), W + "type": "dxa"})
                p = sub(tc, W + "p")
                ppr = sub(p, W + "pPr")
                sub(ppr, W + "spacing", {W + "before": "0", W + "after": "0", W + "line": "228", W + "lineRule": "auto"})
                sub(ppr, W + "jc", {W + "val": "right" if (ci in right_align_cols and not is_header) else "left"})
                for li, part in enumerate(str(val).split("\n")):
                    r = sub(p, W + "r")
                    self._add_rpr(r, size_pt=font_size, bold=is_header, color="FFFFFF" if is_header else C_TEXT)
                    if li > 0:
                        sub(r, W + "br")
                    t = sub(r, W + "t", text=part)
                    t.set(f"{{{XML_NS}}}space", "preserve")

        add_row(headers, is_header=True)
        for ri, row in enumerate(rows):
            add_row(row, is_header=False, alt=(ri % 2 == 1))
        self.add_para("", space_after=65)

    def add_image(self, path: Path, caption: str, *, max_width_cm=16.4, max_height_cm=9.8):
        img_bytes = path.read_bytes()
        with Image.open(path) as im:
            w_px, h_px = im.size
        aspect = h_px / w_px
        width_cm = min(max_width_cm, CONTENT_WIDTH_CM)
        height_cm = width_cm * aspect
        if height_cm > max_height_cm:
            height_cm = max_height_cm
            width_cm = height_cm / aspect
        cx, cy = cm_to_emu(width_cm), cm_to_emu(height_cm)
        rid = f"rId{self.next_rid}"
        self.next_rid += 1
        img_id = self.next_img_id
        self.next_img_id += 1
        media_name = f"image_{img_id:02d}.png"
        self.images.append((rid, media_name, img_bytes))

        p = sub(self.body, W + "p")
        ppr = sub(p, W + "pPr")
        sub(ppr, W + "jc", {W + "val": "center"})
        sub(ppr, W + "keepNext")
        sub(ppr, W + "spacing", {W + "before": "60", W + "after": "30"})
        r = sub(p, W + "r")
        inline = sub(sub(r, W + "drawing"), WP + "inline", {"distT": "0", "distB": "0", "distL": "0", "distR": "0"})
        sub(inline, WP + "extent", {"cx": str(cx), "cy": str(cy)})
        sub(inline, WP + "effectExtent", {"l": "0", "t": "0", "r": "0", "b": "0"})
        sub(inline, WP + "docPr", {"id": str(img_id), "name": f"Picture {img_id}"})
        sub(sub(inline, WP + "cNvGraphicFramePr"), A + "graphicFrameLocks", {"noChangeAspect": "1"})
        gdata = sub(sub(inline, A + "graphic"), A + "graphicData", {"uri": "http://schemas.openxmlformats.org/drawingml/2006/picture"})
        pic = sub(gdata, PIC + "pic")
        nvpic = sub(pic, PIC + "nvPicPr")
        sub(nvpic, PIC + "cNvPr", {"id": str(img_id), "name": media_name})
        sub(nvpic, PIC + "cNvPicPr")
        blipfill = sub(pic, PIC + "blipFill")
        sub(blipfill, A + "blip", {R + "embed": rid})
        sub(sub(blipfill, A + "stretch"), A + "fillRect")
        sppr = sub(pic, PIC + "spPr")
        xfrm = sub(sppr, A + "xfrm")
        sub(xfrm, A + "off", {"x": "0", "y": "0"})
        sub(xfrm, A + "ext", {"cx": str(cx), "cy": str(cy)})
        sub(sub(sppr, A + "prstGeom", {"prst": "rect"}), A + "avLst")
        self.add_para(caption, italic=True, size_pt=8.4, color=C_MUTED, align="center", space_before=0, space_after=95)

    def add_page_break(self) -> None:
        sub(sub(sub(self.body, W + "p"), W + "r"), W + "br", {W + "type": "page"})

    def save_and_pdf(self, out_docx: Path) -> Path:
        sectpr = sub(self.body, W + "sectPr")
        sub(sectpr, W + "headerReference", {W + "type": "default", R + "id": "rId4"})
        sub(sectpr, W + "footerReference", {W + "type": "default", R + "id": "rId5"})
        sub(sectpr, W + "pgSz", {W + "w": "12240", W + "h": "15840"})
        sub(sectpr, W + "pgMar", {
            W + "top": str(cm_to_twips(2.0)), W + "right": str(cm_to_twips(2.2)),
            W + "bottom": str(cm_to_twips(2.0)), W + "left": str(cm_to_twips(2.2)),
            W + "header": "720", W + "footer": "720", W + "gutter": "0",
        })
        sub(sectpr, W + "titlePg")

        doc_xml = etree.tostring(self.doc, xml_declaration=True, encoding="UTF-8", standalone=True)
        rels = etree.Element("Relationships", xmlns="http://schemas.openxmlformats.org/package/2006/relationships")
        for rid, rtype, target in [
            ("rId1", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles", "styles.xml"),
            ("rId2", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering", "numbering.xml"),
            ("rId4", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/header", "header1.xml"),
            ("rId5", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer", "footer1.xml"),
        ]:
            etree.SubElement(rels, "Relationship", Id=rid, Type=rtype, Target=target)
        for rid, media_name, _ in self.images:
            etree.SubElement(rels, "Relationship", Id=rid, Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", Target=f"media/{media_name}")
        rels_xml = etree.tostring(rels, xml_declaration=True, encoding="UTF-8", standalone=True)

        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with zipfile.ZipFile(out_docx, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>
  <Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>
  <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>""")
            z.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>""")
            z.writestr("docProps/core.xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>{self.doc_title}</dc:title>
  <dc:creator>Hernández Espinoza Ricardo; Sáenz Buttanda Héctor Arturo</dc:creator>
  <dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>
</cp:coreProperties>""")
            z.writestr("docProps/app.xml", """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>Python OOXML Builder</Application></Properties>""")
            z.writestr("word/styles.xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W_NS}">
  <w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:color w:val="{C_TEXT}"/><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:color w:val="{C_NAVY}"/><w:sz w:val="30"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:color w:val="{C_BLUE}"/><w:sz w:val="24"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/><w:color w:val="{C_PURPLE}"/><w:sz w:val="22"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/></w:style>
</w:styles>""")
            z.writestr("word/numbering.xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:numbering xmlns:w="{W_NS}">
  <w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="420" w:hanging="220"/></w:pPr></w:lvl></w:abstractNum>
  <w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="440" w:hanging="260"/></w:pPr></w:lvl></w:abstractNum>
  <w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>
  <w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>
</w:numbering>""")
            z.writestr("word/header1.xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:hdr xmlns:w="{W_NS}"><w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="4" w:space="3" w:color="{C_BORDER}"/></w:pBdr><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:i/><w:color w:val="{C_MUTED}"/><w:sz w:val="16"/></w:rPr><w:t>{self.header_text}</w:t></w:r></w:p></w:hdr>""")
            z.writestr("word/footer1.xml", f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="{W_NS}"><w:p><w:pPr><w:pBdr><w:top w:val="single" w:sz="4" w:space="3" w:color="{C_BORDER}"/></w:pBdr><w:tabs><w:tab w:val="right" w:pos="{cm_to_twips(CONTENT_WIDTH_CM)}"/></w:tabs></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{C_MUTED}"/><w:sz w:val="16"/></w:rPr><w:t>Equipo 5AM1 · Hernández Espinoza · Sáenz Buttanda</w:t></w:r><w:r><w:tab/></w:r><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{C_MUTED}"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">Página </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:rPr><w:color w:val="{C_MUTED}"/><w:sz w:val="16"/></w:rPr><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:color w:val="{C_MUTED}"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve"> de </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> NUMPAGES </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:rPr><w:color w:val="{C_MUTED}"/><w:sz w:val="16"/></w:rPr><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>""")
            z.writestr("word/_rels/document.xml.rels", rels_xml)
            z.writestr("word/document.xml", doc_xml)
            for _rid, media_name, img_bytes in self.images:
                z.writestr(f"word/media/{media_name}", img_bytes)

        out_pdf = out_docx.with_suffix(".pdf")
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice:
            lo_profile = Path("/tmp/lo_profile_p06")
            lo_profile.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [soffice, f"-env:UserInstallation={lo_profile.as_uri()}", "--headless", "--convert-to", "pdf", "--outdir", str(out_docx.parent), str(out_docx)],
                check=True,
            )
        return out_pdf
