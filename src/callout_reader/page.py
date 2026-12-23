"""Write the page: the drawing, the parts list and the places, with the viewer from viewer/, all in one file."""

import base64
import json
from html import escape
from importlib import resources

import cv2
import numpy as np

from .parts import Parts
from .reader import Reading

MADE_BY = '<meta name="generator" content="callout-reader">'


def page_html(title: str, pixels: np.ndarray, reading: Reading, parts: Parts, *, photo: bool = False) -> str:
    """The whole page as text. `photo` keeps a photographed drawing as a JPEG, which is far smaller."""
    data = {
        "title": title,
        "image": _data_address(pixels, photo),
        "width": reading.width,
        "height": reading.height,
        "columns": parts.columns,
        "itemColumn": parts.item_column,
        "rows": [{"item": row.item, "cells": row.cells} for row in parts.rows],
        "places": {
            item: [
                {"x": round(p.x, 1), "y": round(p.y, 1), "width": round(p.width), "height": round(p.height)}
                for p in places
            ]
            for item, places in reading.places.items()
        },
    }
    # Text from the parts list must not be able to end the script it sits in.
    safe = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    viewer = resources.files(__package__) / "viewer"
    return "\n".join([
        "<!doctype html>",
        '<html lang="en">',
        '<head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        MADE_BY,
        f"<title>{escape(title)}</title>",
        f"<style>{(viewer / 'style.css').read_text(encoding='utf-8')}</style></head>",
        '<body><div id="root"></div>',
        f'<script id="data" type="application/json">{safe}</script>',
        f"<script>{(viewer / 'viewer.js').read_text(encoding='utf-8')}</script>",
        "</body></html>\n",
    ])  # fmt: skip


def _data_address(pixels: np.ndarray, photo: bool) -> str:
    if pixels.ndim == 3 and (pixels == pixels[:, :, :1]).all():
        pixels = pixels[:, :, 0]  # grey, so store it as grey
    kind, options = (".jpg", [cv2.IMWRITE_JPEG_QUALITY, 90]) if photo else (".png", [cv2.IMWRITE_PNG_COMPRESSION, 9])
    encoded = cv2.imencode(kind, pixels, options)[1].tobytes()
    mime = "image/jpeg" if photo else "image/png"
    return f"data:{mime};base64,{base64.b64encode(encoded).decode('ascii')}"
