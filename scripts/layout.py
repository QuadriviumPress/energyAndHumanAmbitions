"""Layout-aware reading of the source PDF.

The book is set with a ``tufte``-style two-column geometry: a wide *main* text
column and a narrow *margin* column holding sidenotes, small figures and
tables.  Which side the margin sits on alternates with page parity, and
PyMuPDF's own block segmentation happily merges the two columns into a single
block, so the columns have to be separated by hand before any text is
assembled.

Everything here works at the level of PyMuPDF *lines*: lines never straddle the
gutter, while blocks routinely do.  A single visual line of body text is often
broken into several PyMuPDF lines (a sidenote interrupting the baseline, an
equation number set flush right, a superscript sitting in its own fragment), so
fragments sharing a baseline are re-joined afterwards.
"""

from __future__ import annotations

import re
from functools import partial

from pdf_layout import (
    Char, Fragment, artwork_clusters as _artwork_clusters,
    attach_figure_text as attach_figure_text,
)


# --------------------------------------------------------------------------
# page geometry (points; page is 554.17 x 715.04)
# --------------------------------------------------------------------------

HEADER_Y = 42.0        # running heads live above this
FOOTER_Y = 688.0       # copyright/URL lines live below this
LEADING = 12.8         # body-text baseline separation
PARA_GAP = 15.6        # baseline separation that implies a new paragraph

# (main_x0, main_x1, margin_x0, margin_x1) keyed by ``page_index % 2``
COLUMNS = {
    0: (60.0, 375.0, 375.0, 540.0),    # margin on the right
    1: (180.0, 500.0, 14.0, 180.0),    # margin on the left
}

# heading sizes, largest first
SIZE_PART = 24.0
SIZE_PART_LABEL = 18.6
SIZE_CHAPTER = 20.0
SIZE_SECTION = 13.9
SIZE_SUBSECTION = 11.6
SIZE_BODY = 9.8
SIZE_MARGIN = 7.8

# fill colours of the shaded call-out rectangles
BOX_COLORS = {
    (0.83, 0.87, 0.95): "box",
    (1.0, 0.95, 0.75): "example",
    (0.99, 0.88, 0.93): "definition",
    (0.8, 1.0, 0.8): "explore",
}


def columns_for(page_index: int):
    return COLUMNS[page_index % 2]


# --------------------------------------------------------------------------
# data model
# --------------------------------------------------------------------------


class Frag(Fragment):
    body_size = SIZE_BODY


def _classify_column(x0, x1, geom):
    m0, m1, g0, g1 = geom
    in_main = x0 >= m0 - 6 and x1 <= m1 + 10
    in_margin = x0 >= g0 - 6 and x1 <= g1 + 10
    if in_main and not in_margin:
        return "main"
    if in_margin and not in_main:
        return "margin"
    if in_main and in_margin:
        return "main" if abs(x0 - m0) < abs(x0 - g0) else "margin"
    return "wide"


#: geometry of the back-matter pages, which run the full measure
WIDE_COLUMNS = (60.0, 502.0, 506.0, 545.0)


def page_frags(page, page_index, wide=False):
    geom = WIDE_COLUMNS if wide else columns_for(page_index)
    out = []
    for block in page.get_text("rawdict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            chars = []
            for span in line["spans"]:
                for ch in span["chars"]:
                    if ch["c"] == "�":
                        continue
                    chars.append(Char(ch["c"], ch["origin"][0], ch["origin"][1],
                                      span["size"], span["font"], span.get("color", 0),
                                      ch["bbox"][2] - ch["bbox"][0]))
            if not chars:
                continue
            bbox = tuple(line["bbox"])
            if bbox[3] < HEADER_Y or bbox[1] > FOOTER_Y:
                continue
            chars.sort(key=lambda c: c.x)
            out.append(Frag(chars, bbox, _classify_column(bbox[0], bbox[2], geom)))
    out.sort(key=lambda f: (f.bbox[1], f.bbox[0]))
    return out


# --------------------------------------------------------------------------
# shaded call-out rectangles
# --------------------------------------------------------------------------


def shaded_boxes(page):
    """Rectangles that mark Boxes, Examples, Definitions and margin call-outs."""
    found = []
    for dr in page.get_drawings():
        fill = dr.get("fill")
        if fill is None:
            continue
        key = tuple(round(v, 2) for v in fill)
        kind = BOX_COLORS.get(key)
        if kind is None:
            continue
        r = dr["rect"]
        if r.width < 100 or r.height < 14:
            continue
        found.append((kind, (r.x0, r.y0, r.x1, r.y1)))
    # a box is drawn as a body rectangle plus a title strip; keep the largest
    merged = []
    for kind, rect in sorted(found, key=lambda kr: -(kr[1][3] - kr[1][1])):
        if any(k == kind and rect[0] >= m[0] - 2 and rect[2] <= m[2] + 2
               and rect[1] >= m[1] - 2 and rect[3] <= m[3] + 2 for k, m in merged):
            continue
        merged.append((kind, rect))
    return merged


# --------------------------------------------------------------------------
# figure artwork
# --------------------------------------------------------------------------

CAPTION_RE = re.compile(r"^(Figure|Table)\s+((?:[A-D]|\d+)\.\d+):")


artwork_clusters = partial(_artwork_clusters, header_y=HEADER_Y, footer_y=FOOTER_Y)
