"""Convert PyMuPDF character runs from the source PDF into Markdown + LaTeX.

The source PDF is pdfTeX output using the ``newpx``/``TeX Gyre Pagella`` font
set.  Mathematics is encoded with Unicode Mathematical Alphanumeric Symbols
(U+1D400..U+1D7FF) drawn from the ``NewPXMI`` family, while operators come from
``pxsys``/``pxmiaX``.  Superscripts and subscripts carry no structural markup at
all: they are ordinary characters set at a smaller size and a shifted baseline.

This module rebuilds that structure from character geometry.
"""

from __future__ import annotations

import re
from functools import partial
import pdf_equations
from pdf_math import LineRenderer, MATH_WORDS, char_to_latex as _char_to_latex

# --------------------------------------------------------------------------
# font classification
# --------------------------------------------------------------------------

#: fonts used by the book's body text
TEXT_FONTS = {
    "TeXGyrePagellaX-Regular",
    "TeXGyrePagellaX-Bold",
    "TeXGyrePagellaX-Italic",
    "TeXGyrePagellaX-BoldItal",
    "TeXGyrePagella-Regular",
    "TeXGyrePagella-Italic",
    "TeXGyreHeros-Regular",
    "TeXGyreHeros-Bold",
}

#: fonts that only ever carry mathematics
MATH_FONTS = {
    "NewPXMI",
    "NewPXMI_gnu",
    "pxmiaX",
    "pxsys",
    "txexs",
    "Cmmi10",
    "Cmr10",
    "wasy9",
    "Symbol",
}

#: typewriter font, used for URLs and file paths; never mathematics
MONO_FONTS = {"BeraSansMono-Roman"}

#: glyph fonts used only to draw the margin's information/caution symbols
ICON_FONTS = {"CalistoMT-BoldItalic", "MSAM10", "txsya"}

#: fonts that only appear *inside* figures (matplotlib, screenshots, logos)
FIGURE_FONTS = {
    "BitstreamVeraSans-Roman",
    "MyriadPro-Regular",
    "MyriadPro-Bold",
    "MyriadPro-Semibold",
    "MyriadPro-It",
    "ArialMT",
    "Arial-BoldMT",
    "Arial-ItalicMT",
    "Arial-Black,Bold",
    "ArialNarrow-Bold",
    "ArialNarrow-Italic",
    "ACaslonPro-Semibold",
    "NewsGothicMT",
    "NewsGothicMT-Bold",
    "CalistoMT-BoldItalic",
    "CopperplateGothic-Light",
}


def font_class(font: str) -> str:
    if font in ICON_FONTS:
        return "icon"
    if font in MONO_FONTS:
        return "mono"
    if font in MATH_FONTS:
        return "math"
    if font in FIGURE_FONTS:
        return "figure"
    if font in TEXT_FONTS:
        return "text"
    # unknown fonts default to text so nothing is silently dropped
    return "text"


# --------------------------------------------------------------------------
# Unicode math alphanumerics -> LaTeX
# --------------------------------------------------------------------------

SYMBOL_MAP = {
    "×": r"\times", "·": r"\cdot", "−": "-", "–": "--", "—": "---",
    "∼": r"\sim", "≈": r"\approx", "≡": r"\equiv", "≠": r"\neq",
    "≤": r"\le", "≥": r"\ge", "≪": r"\ll", "≫": r"\gg",
    "→": r"\rightarrow", "←": r"\leftarrow", "⇒": r"\Rightarrow",
    "↔": r"\leftrightarrow", "∝": r"\propto", "∞": r"\infty",
    "±": r"\pm", "∓": r"\mp", "÷": r"\div", "√": r"\sqrt",
    "∫": r"\int", "∑": r"\sum", "∏": r"\prod", "∂": r"\partial",
    "∇": r"\nabla", "∈": r"\in", "∘": r"\circ", "◦": r"\circ",
    "°": r"\circ", "⊕": r"\oplus", "⊙": r"\odot", "♂": r"\mars",
    "ℎ": "h", "ℓ": r"\ell", "ℏ": r"\hbar", "µ": r"\mu", "μ": r"\mu",
    "Δ": r"\Delta", "Σ": r"\Sigma", "Ξ": r"\Xi", "Γ": r"\Gamma",
    "Π": r"\Pi", "Θ": r"\Theta", "Υ": r"\Upsilon", "Φ": r"\Phi",
    "Λ": r"\Lambda", "Ψ": r"\Psi", "Ω": r"\Omega",
    "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta",
    "ε": r"\epsilon", "ζ": r"\zeta", "η": r"\eta", "θ": r"\theta",
    "λ": r"\lambda", "ν": r"\nu", "ξ": r"\xi", "π": r"\pi", "ρ": r"\rho",
    "σ": r"\sigma", "τ": r"\tau", "φ": r"\phi", "χ": r"\chi",
    "ψ": r"\psi", "ω": r"\omega",
    "⟨": r"\langle", "⟩": r"\rangle", "‖": r"\|",
    "′": "'", "″": "''",
    "▶": r"\blacktriangleright", "✓": r"\checkmark",
    "\u0010": "(", "\u0011": ")", "\u0012": "[", "\u0013": "]",
    "\u0000": "(", "\u0001": ")",
}

char_to_latex = partial(_char_to_latex, symbols=SYMBOL_MAP)


# --------------------------------------------------------------------------
# multi-letter operator names that should be typeset upright
# --------------------------------------------------------------------------

_OPNAMES = ["ln", "log", "exp", "sin", "cos", "tan", "max", "min", "arctan"]


def _tidy_math(s: str) -> str:
    """Cosmetic clean-up of a generated math fragment."""
    s = s.replace("\u2009", r"\,").replace("\u2005", r"\,").replace("\u200a", "")
    s = re.sub(r"\s+", " ", s).strip()
    # upright operator names
    for op in _OPNAMES:
        s = re.sub(rf"(?<![\\A-Za-z]){op}(?![A-Za-z])", "\\\\" + op + " ", s)
    s = re.sub(r"\\(ln|log|exp|sin|cos|tan|max|min|arctan)\s+", r"\\\1 ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace(" }", "}")
    s = re.sub(r"\\dot\{\}\s*(\\?[A-Za-z]+)", r"\\dot{\1}", s)
    for _ in range(6):
        merged = re.sub(r"\\mathrm\{([^{}]*)\}([./,-]?)\\mathrm\{",
                        lambda m: "\\mathrm{" + m.group(1) + m.group(2), s)
        if merged == s:
            break
        s = merged
    s = re.sub(r"\\sqrt\s*(\d+(?:\.\d+)?|\\?[A-Za-z]+(?:\^\{[^}]*\})?)", r"\\sqrt{\1}", s)
    s = re.sub(r"\s+([)\]}.,;])", r"\1", s)
    s = re.sub(r"([([{])\s+", r"\1", s)
    s = re.sub(r"\s*\^\{\s*\\circ\s*\}", "^{\\\\circ}", s)
    s = re.sub(r"(?<![{^])\\circ", "^{\\\\circ}", s)
    return s


# --------------------------------------------------------------------------
# line rendering: characters -> Markdown with embedded LaTeX
# --------------------------------------------------------------------------

DELIM_FONTS = {"txexs", "Symbol"}
FLAT_FONTS = DELIM_FONTS | MONO_FONTS


_script_levels = partial(pdf_equations.script_levels, flat_fonts=FLAT_FONTS)


def _is_mathchar(ch):
    if font_class(ch.font) == "math":
        return True
    cp = ord(ch.c[0])
    return 0x1D400 <= cp <= 0x1D7FF or (0xD400 <= cp <= 0xD7FF and font_class(ch.font) != "figure")


def _style_of(ch):
    bold = "Bold" in ch.font
    italic = "Ital" in ch.font
    return ("**" if bold and not italic else
            "***" if bold and italic else
            "*" if italic else "")


def _emit_math(atoms):
    out = []
    open_paths = []
    upright = []

    def flush_upright():
        if upright:
            word = "".join(upright)
            out.append("\\" + word + " " if word in MATH_WORDS
                       else "\\mathrm{" + word + "}")
            upright.clear()

    for ch, path, _ in atoms:
        path = list(path)
        if path != open_paths[:len(path)] or len(path) != len(open_paths):
            flush_upright()
        while len(open_paths) > len(path) or (open_paths and path[:len(open_paths)] != open_paths):
            out.append("}")
            open_paths.pop()
        while len(open_paths) < len(path):
            kind = path[len(open_paths)]
            out.append(kind + "{")
            open_paths.append(kind)
        c = ch.c
        if not c.strip():
            flush_upright()
            out.append(" ")
            continue
        if len(c) != 1:
            flush_upright()
            out.append(c)
            continue
        if c == "\u00a4":
            flush_upright()
            out.append("\\dot{}")
            continue
        if font_class(ch.font) == "text" and c.isalpha():
            upright.append(c)
            continue
        flush_upright()
        piece = char_to_latex(c)
        out.append(piece + " " if re.fullmatch(r"\\[a-zA-Z]+", piece) else piece)
    flush_upright()
    out.extend("}" * len(open_paths))
    return _tidy_math("".join(out))


_renderer = LineRenderer(
    font_class, _is_mathchar, _script_levels, _style_of, _emit_math,
)
render_line = _renderer.render_line
render_math_only = _renderer.render_math_only


def render_fraction_region(chars, bars):
    return pdf_equations.render_fraction_region(chars, bars, render_math_only, _tidy_math)
