"""Shared text helpers for assembling the MyST edition."""

from __future__ import annotations

from functools import partial
import re

from pdf_text import (
    build_vocabulary as build_vocabulary, join_lines as join_lines,
    link_references as _link_references, outside_math as outside_math,
)


# cross references
# --------------------------------------------------------------------------

REFS = [
    (re.compile(r"\b(Figures?|Figs?\.)\s+((?:[A-D]|\d+)\.\d+)"), "fig"),
    (re.compile(r"\b(Tables?)\s+((?:[A-D]|\d+)\.\d+)"), "tab"),
    (re.compile(r"\b(Eqs?\.|Equations?)\s+((?:[A-D]|\d+)\.\d+)"), "eq"),
    (re.compile(r"\b(Boxe?s?)\s+((?:[A-D]|\d+)\.\d+)"), "box"),
    (re.compile(r"\b(Definitions?)\s+((?:[A-D]|\d+)\.\d+\.\d+)"), "def"),
    (re.compile(r"\b(Examples?)\s+((?:[A-D]|\d+)\.\d+\.\d+)"), "ex"),
    (re.compile(r"\b(Sections?|Secs?\.)\s+((?:[A-D]|\d+)\.\d+(?:\.\d+)?)"), "sec"),
    (re.compile(r"\b(Chapters?)\s+(\d+)"), "ch"),
    (re.compile(r"\b(Appendix)\s+([A-D])\b"), "app"),
]

def slug(prefix, number):
    return f"{prefix}-" + str(number).replace(".", "-").lower()


link_references = partial(_link_references, patterns=REFS, slug=slug)
