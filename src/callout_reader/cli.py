"""The command: callout-reader DRAWING PARTS"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .page import MADE_BY, page_html
from .parts import load_parts
from .reader import DrawingError, load_picture, read_drawing

_DPI = 200  # a letter-size page comes out 1,700 by 2,200 pixels


def main(argv: list[str] | None = None) -> int:
    options = _options(argv)
    try:
        return _run(options)
    except (DrawingError, ValueError, OSError) as error:
        print(f"callout-reader: {_in_words(error)}", file=sys.stderr)
        return 2


def _options(argv: list[str] | None) -> argparse.Namespace:
    command = argparse.ArgumentParser(
        prog="callout-reader",
        description="Turn a scanned parts drawing and its parts list into a page you can click.",
    )
    command.add_argument("drawing", type=Path, help="the drawing: a picture (PNG, JPEG, TIFF) or a PDF")
    command.add_argument("parts", type=Path, help="its parts list: a CSV file with a column of item numbers")
    command.add_argument(
        "-o", "--output", type=Path, metavar="PAGE", help="the page to write (default: beside the drawing)"
    )
    command.add_argument("--page", type=int, metavar="N", help="which page of the PDF the drawing is on")
    command.add_argument("--title", help="the page's title (default: the drawing's file name)")
    command.add_argument("--json", type=Path, metavar="FILE", help="also save the places, for another program")
    command.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return command.parse_args(argv)


def _run(options: argparse.Namespace) -> int:
    for path in (options.drawing, options.parts):
        if not path.is_file():
            raise ValueError(f"{path} is not there.")
    parts = load_parts(options.parts)
    pdf = options.drawing.suffix.lower() == ".pdf"
    if pdf:
        pixels, page = _pdf_page(options.drawing, options.page)
    else:
        if options.page is not None:
            raise ValueError(f"--page is for a PDF, and {options.drawing.name} is not one.")
        pixels = load_picture(options.drawing)
    name = f"{options.drawing.stem}-p{page}" if pdf else options.drawing.stem
    output = options.output or options.drawing.with_name(f"{name}.html")
    if output.exists() and MADE_BY not in output.read_text(encoding="utf-8", errors="replace"):
        raise ValueError(f"{output} is already there, and this didn't make it. Name another page with -o.")

    print(f"Reading {options.drawing.name} ...", flush=True)
    reading = read_drawing(pixels, parts.items)
    photo = options.drawing.suffix.lower() in {".jpg", ".jpeg"}
    html = page_html(options.title or name, pixels, reading, parts, photo=photo)
    output.write_text(html, encoding="utf-8")
    if options.json:
        saved = {"drawing": options.drawing.name, "page": page if pdf else None, **asdict(reading)}
        options.json.write_text(json.dumps(saved, indent=2), encoding="utf-8")

    total, missing = len(parts.items), reading.missing
    print(f"{total - len(missing)} of {total} parts found." + (f" Not found: {', '.join(missing)}" if missing else ""))
    print(f"Wrote {output}")
    return 0


def _pdf_page(path: Path, number: int | None):
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(path)
    except pdfium.PdfiumError as error:
        raise DrawingError(f"{path.name} can't be opened. It may be damaged, or need a password.") from error
    with pdf:
        count = len(pdf)
        pages = "1 page" if count == 1 else f"{count} pages"
        if number is None and count > 1:
            raise DrawingError(f"{path.name} has {pages}. Say which one: --page 1 to --page {count}.")
        number = number or 1
        if not 1 <= number <= count:
            raise DrawingError(f"{path.name} has {pages}, so there is no page {number}.")
        return pdf[number - 1].render(scale=_DPI / 72, grayscale=True).to_numpy().squeeze(), number


def _in_words(error: Exception) -> str:
    if isinstance(error, OSError) and error.filename:
        return f"{error.filename}: {error.strerror}"
    return str(error)
