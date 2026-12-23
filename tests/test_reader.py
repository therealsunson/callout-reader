import math
from pathlib import Path

import numpy as np
import pytest

from callout_reader import DrawingError, read_drawing, reader
from callout_reader.engine import Text

DRAWINGS = Path(__file__).parent / "drawings"
SPOTS = [(180, 120), (430, 120), (700, 120), (960, 120), (1220, 120), (150, 400),
         (150, 640), (1250, 400), (1250, 640), (180, 880), (560, 880), (1000, 880)]  # fmt: skip


def fill(drawing, labels):
    for label, spot in zip(labels, SPOTS, strict=False):
        drawing.number(label, *spot)
    return drawing


def off_by(reading, drawing):
    """How far each placed number is from where it was printed, worst first."""
    placed = [(item, p.x, p.y) for item, places in reading.places.items() for p in places]
    assert sorted(item for item, _, _ in placed) == sorted(label for label, _, _ in drawing.printed)
    return max(min(math.hypot(x - px, y - py) for label, px, py in drawing.printed if label == item)
               for item, x, y in placed)  # fmt: skip


def test_every_number_is_placed_where_it_is_printed(drawing, engine):
    labels = [str(n) for n in range(1, 13)]
    reading = read_drawing(fill(drawing, labels).pixels, labels, engine)
    assert reading.missing == []
    assert off_by(reading, drawing) < 6
    assert (reading.width, reading.height) == (1400, 1000)


def test_a_place_is_as_big_as_the_ink(drawing, engine):
    labels = [str(n) for n in range(1, 13)]
    reading = read_drawing(fill(drawing, labels).pixels, labels, engine)
    heights = {p.height for places in reading.places.values() for p in places}
    assert max(heights) - min(heights) <= 2  # whichever look found them
    assert 22 <= min(heights) <= 26


def test_a_number_printed_twice_has_two_places(drawing, engine):
    reading = read_drawing(
        fill(drawing, ["1", "2", "7", "4", "7", "12", "2"]).pixels, ["1", "2", "4", "7", "12"], engine
    )
    assert {item: len(places) for item, places in reading.places.items()} == {"1": 1, "2": 2, "4": 1, "7": 2, "12": 1}


def test_numbers_in_circles_are_found(drawing, engine):
    labels = [str(n) for n in range(1, 13)]
    for x, y in SPOTS:
        drawing.pen.ellipse((x - 32, y - 32, x + 32, y + 32), outline=0, width=3)
    reading = read_drawing(fill(drawing, labels).pixels, labels, engine)
    assert reading.missing == []
    assert off_by(reading, drawing) < 6


def test_an_item_that_is_not_on_the_drawing_is_missing(drawing, engine):
    reading = read_drawing(fill(drawing, ["1", "2", "3"]).pixels, ["1", "2", "3", "9"], engine)
    assert reading.missing == ["9"]
    assert "9" not in reading.places


def test_a_number_that_is_not_in_the_list_is_left_out(drawing, engine):
    reading = read_drawing(fill(drawing, ["1", "2", "3", "48"]).pixels, ["1", "2", "3"], engine)
    assert sorted(reading.places) == ["1", "2", "3"]


def test_the_dashes_of_a_hidden_line_are_not_ones(drawing, engine):
    fill(drawing, ["2", "3", "4", "5"]).dashes(380, 330).dashes(1060, 330)
    reading = read_drawing(drawing.pixels, ["1", "2", "3", "4", "5"], engine)
    assert reading.missing == ["1"]


def test_a_number_inside_a_note_is_not_a_callout(drawing, engine):
    fill(drawing, ["1", "2", "3"]).note("INCLUDES ITEMS 3 AND 4", 700, 780)
    reading = read_drawing(drawing.pixels, ["1", "2", "3", "4"], engine)
    assert reading.missing == ["4"]
    assert len(reading.places["3"]) == 1


def test_items_written_with_zeros_are_the_same_items(drawing, engine):
    reading = read_drawing(fill(drawing, ["01", "02", "03"]).pixels, ["1", "2", "3"], engine)
    assert sorted(reading.places) == ["1", "2", "3"]


def test_a_colour_picture_reads_like_a_grey_one(drawing, engine):
    grey = fill(drawing, ["1", "2", "3"]).pixels
    colour = np.dstack([grey] * 3)
    assert read_drawing(colour, ["1", "2", "3"], engine).places == read_drawing(grey, ["1", "2", "3"], engine).places


def test_a_drawing_without_numbers_misses_everything(drawing, engine):
    reading = read_drawing(drawing.pixels, ["1", "2"], engine)
    assert reading.places == {}
    assert reading.missing == ["1", "2"]


def test_a_file_reads_like_its_pixels(tmp_path, drawing, engine):
    fill(drawing, ["1", "2", "3"]).image.save(tmp_path / "Zeichnung Ø.png")
    assert read_drawing(tmp_path / "Zeichnung Ø.png", ["1", "2", "3"], engine).missing == []


@pytest.mark.parametrize("content", [b"", b"this is not a picture"])
def test_a_file_that_is_not_a_picture_says_so(tmp_path, content):
    (tmp_path / "notes.png").write_bytes(content)
    with pytest.raises(DrawingError, match=r"notes\.png is not a picture"):
        read_drawing(tmp_path / "notes.png", ["1"])


def test_a_long_line_beside_a_number_is_not_a_digit_of_it(drawing):
    fill(drawing, ["30", "31", "13"]).pen.line((148, 96, 148, 144), fill=0, width=3)
    texts = [
        Text(label, 1.0, x - 36, y - 26, x + 30, y + 26) for label, x, y in drawing.printed
    ]  # the first holds the line
    ink = reader._Ink(drawing.pixels)
    digits = reader._Digits(ink, [(text.text, ink.inside(text)) for text in texts])
    assert len(ink.inside(texts[0])) == 3
    assert all(digits.believes(text) for text in texts)


@pytest.mark.parametrize("number", ["0002-86", "0003 00-4", "2-15", "0012", "409-1537", "4091537"])
def test_a_page_or_part_number_is_not_cut_into_callouts(drawing, engine, number):
    fill(drawing, ["1", "3", "5"]).note(number, 700, 940)
    items = ["1", "2", "3", "4", "5", "15", "37", "40", "86", "91", "409", "537"]
    reading = read_drawing(drawing.pixels, items, engine)
    assert {item: len(places) for item, places in reading.places.items()} == {"1": 1, "3": 1, "5": 1}


# Real corners of US Army parts manuals, each with a trap in it: harness and chassis from TM 5-3805-262-24P, views,
# seat, hose, bracket and pump from TM 9-2320-280-24P (which sets its digits much farther apart), injection from
# TM 10-3930-660-24P, relay and form from TM 9-6115-642-24P, flange from TM 5-4310-452-24P, starter from
# TM 9-2815-254-24P.


def test_a_small_drawing_of_a_bolt_is_not_a_9(engine):
    places = read_drawing(DRAWINGS / "harness.png", ["8", "9"], engine).places
    assert [(round(p.x, -1), round(p.y, -1)) for p in places["9"]] == [(330, 270)]
    assert len(places["8"]) == 1


def test_a_dash_among_dashes_is_not_a_1(engine):
    places = read_drawing(DRAWINGS / "chassis.png", ["1", "5", "24"], engine).places
    assert [(round(p.x, -1), round(p.y, -1)) for p in places["1"]] == [(670, 420)]
    assert len(places["5"]) == len(places["24"]) == 1


def test_digits_set_far_apart_are_one_number(engine):
    items = [str(n) for n in range(1, 34)]
    places = read_drawing(DRAWINGS / "seat.png", items, engine).places
    assert "1" not in places  # it has 10 to 19 all over it, but no 1
    assert [(round(p.x, -1), round(p.y, -1)) for p in places["8"]] == [(560, 260)]  # and not in its four 18s
    assert len(places["9"]) == 2 and len(places["3"]) == 3
    assert "1" not in read_drawing(DRAWINGS / "views.png", items, engine).places


def test_a_number_with_a_digit_cut_off_is_left_out(engine):
    places = read_drawing(DRAWINGS / "hose.png", ["1", "11", "13", "14", "15"], engine).places
    assert "1" not in places  # the scan ends in the middle of a 15
    assert len(places["13"]) == len(places["14"]) == 1


def test_a_hole_in_a_plate_is_not_a_9(engine):
    places = read_drawing(DRAWINGS / "bracket.png", ["2", "3", "4", "8", "9"], engine).places
    assert [(round(p.x, -1), round(p.y, -1)) for p in places["9"]] == [(670, 530)]


def test_a_number_far_smaller_than_the_others_is_part_of_the_drawing(drawing, engine):
    fill(drawing, ["1", "2", "3", "5", "6", "7", "8"])
    drawing.font = drawing.font.font_variant(size=16)
    drawing.note("4", 700, 640)
    assert read_drawing(drawing.pixels, [str(n) for n in range(1, 9)], engine).missing == ["4"]


def test_lone_digits_are_found_when_the_ocr_sees_none_of_them(engine):
    places = read_drawing(DRAWINGS / "pump.png", ["2", "3", "4", "5", "6", "7"], engine).places
    assert {item: len(at) for item, at in places.items()} == {"2": 1, "3": 1, "4": 1, "5": 1, "6": 1, "7": 1}


def test_the_dashes_of_a_page_without_numbers_are_not_ones(engine):
    assert read_drawing(DRAWINGS / "form.png", ["1", "2", "3"], engine).places == {}


def test_two_numbers_side_by_side_are_two_numbers(engine):
    places = read_drawing(DRAWINGS / "injection.png", [str(n) for n in range(1, 130)], engine).places
    assert [(round(p.x, -1), round(p.y, -1)) for item in ("13", "14") for p in places[item]] == [(290, 150), (320, 150)]
    assert not {"1", "3", "4"} & set(places)


def test_digits_that_touch_are_still_two_digits(engine):
    places = read_drawing(DRAWINGS / "relay.png", [str(n) for n in range(1, 70)], engine).places
    assert {item: len(places.get(item, [])) for item in ("40", "48", "49", "55")} == {
        "40": 1,
        "48": 3,
        "49": 1,
        "55": 1,
    }


def test_two_lines_that_meet_are_not_two_digits(engine):
    places = read_drawing(DRAWINGS / "flange.png", ["1", "8", "10"], engine).places
    assert {item: len(at) for item, at in places.items()} == {"8": 1, "10": 1}


def test_a_chapter_number_is_not_cut_beside_its_narrow_1(engine):
    places = read_drawing(DRAWINGS / "starter.png", ["1", "2", "12", "25", "26", "28"], engine).places
    assert {item: len(at) for item, at in places.items()} == {"25": 1, "26": 1, "28": 1}  # and none in the 0012 on top
