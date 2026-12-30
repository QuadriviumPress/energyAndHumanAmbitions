"""Render the figures in build/document.json after running extract.py."""
from pathlib import Path

from pdf_figures import render_book

ROOT = Path(__file__).resolve().parents[1]


def main():
    render_book(ROOT / "220222_2.pdf", ROOT / "build/document.json", ROOT / "images",
                right_edge=542.0)


if __name__ == "__main__":
    main()
