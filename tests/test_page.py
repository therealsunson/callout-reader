import base64
import json
import re

import cv2
import numpy as np

from callout_reader import Parts, Place, Reading, Row
from callout_reader.page import page_html

READING = Reading(120, 80, {"1": [Place(30.25, 40.0, 10, 12, 0.991)]}, ["2"])
PIXELS = np.full((80, 120), 255, np.uint8)
PIXELS[34:46, 25:35] = 0
ROWS = [Row("1", ["1", "Bolt"]), Row("2", ["2", "Nut"])]


def html(title="Figure 1", rows=ROWS, pixels=PIXELS, **options):
    return page_html(title, pixels, READING, Parts(["Item", "Name"], list(rows)), **options)


def data_of(page):
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S)[1])


def picture_of(page):
    kind, _, encoded = data_of(page)["image"].partition(";base64,")
    return kind, cv2.imdecode(np.frombuffer(base64.b64decode(encoded), np.uint8), cv2.IMREAD_UNCHANGED)


def test_the_page_carries_the_list_and_the_places():
    data = data_of(html())
    assert data["columns"] == ["Item", "Name"]
    assert data["itemColumn"] == 0
    assert data["rows"] == [{"item": "1", "cells": ["1", "Bolt"]}, {"item": "2", "cells": ["2", "Nut"]}]
    assert data["places"] == {"1": [{"x": 30.2, "y": 40.0, "width": 10, "height": 12}]}
    assert (data["width"], data["height"]) == (120, 80)


def test_the_item_column_is_the_one_the_list_named():
    parts = Parts(["Name", "Item"], [Row("1", ["Bolt", "1"])], item_column=1)
    assert data_of(page_html("x", PIXELS, READING, parts))["itemColumn"] == 1


def test_text_from_the_list_cannot_end_the_script_or_become_markup():
    nasty = "</script><script>alert(1)</script><!--"
    page = html(title=f"<b>{nasty}", rows=[Row("1", ["1", nasty])])
    assert data_of(page)["rows"][0]["cells"][1] == nasty
    assert "<script>alert" not in page
    assert "<title>&lt;b&gt;" in page


def test_the_drawing_is_inside_the_page_unchanged():
    kind, pixels = picture_of(html())
    assert kind == "data:image/png"
    assert np.array_equal(pixels, PIXELS)


def test_a_photo_stays_a_jpeg():
    assert picture_of(html(photo=True))[0] == "data:image/jpeg"


def test_a_colour_drawing_keeps_its_colours():
    colour = np.dstack([PIXELS, PIXELS, np.full_like(PIXELS, 255)])
    assert np.array_equal(picture_of(html(pixels=colour))[1], colour)


def test_the_page_asks_the_internet_for_nothing():
    page = html()
    assert not re.search(r"""(src|href)\s*=\s*["']?(https?:)?//""", page)
    assert "@import" not in page and "url(" not in page
