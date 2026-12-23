import json

import pytest
from PIL import Image

from callout_reader.cli import main


@pytest.fixture
def files(tmp_path, drawing):
    for label, x, y in [("1", 180, 120), ("2", 700, 120), ("7", 1220, 120), ("12", 180, 880)]:
        drawing.number(label, x, y)
    drawing.image.save(tmp_path / "axle.png")
    (tmp_path / "parts.csv").write_text("Item,Name\n1,Bolt\n2,Nut\n7,Pin\n12,Shim\n20,Cover\n")
    return tmp_path


def run(*args):
    return main([str(a) for a in args])


def test_it_writes_a_page_and_says_what_it_did_not_find(files, capsys):
    assert run(files / "axle.png", files / "parts.csv") == 0
    said = capsys.readouterr().out
    assert "4 of 5 parts found. Not found: 20" in said
    assert "axle.html" in said
    page = (files / "axle.html").read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>")
    assert "<title>axle</title>" in page


def test_the_page_can_be_named_and_titled(files):
    assert run(files / "axle.png", files / "parts.csv", "-o", files / "out.html", "--title", "Rear axle") == 0
    assert "<title>Rear axle</title>" in (files / "out.html").read_text(encoding="utf-8")
    assert not (files / "axle.html").exists()


def test_the_places_can_be_saved_for_another_program(files):
    assert run(files / "axle.png", files / "parts.csv", "--json", files / "axle.json") == 0
    saved = json.loads((files / "axle.json").read_text())
    assert saved["missing"] == ["20"]
    assert sorted(saved["places"]) == ["1", "12", "2", "7"]
    place = saved["places"]["1"][0]
    assert abs(place["x"] - 180) < 6 and abs(place["y"] - 120) < 6
    assert place["score"] >= 0.95


def test_a_page_of_a_pdf(files, capsys):
    with Image.open(files / "axle.png") as picture:
        Image.new("L", (1400, 1000), 255).save(
            files / "manual.pdf", save_all=True, append_images=[picture], resolution=200
        )
    assert run(files / "manual.pdf", files / "parts.csv", "--page", 2) == 0
    assert "4 of 5 parts found" in capsys.readouterr().out
    assert (files / "manual-p2.html").exists()


@pytest.mark.parametrize("args, says", [
    (["nowhere.png", "parts.csv"], "nowhere.png is not there"),
    (["axle.png", "nowhere.csv"], "nowhere.csv is not there"),
    (["parts.csv", "parts.csv"], "parts.csv is not a picture"),
    (["axle.png", "names.csv"], "names.csv has no item numbers"),
    (["axle.png", "parts.csv", "--page", "2"], "--page is for a PDF"),
    (["manual.pdf", "parts.csv"], "has 2 pages. Say which one: --page 1"),
    (["manual.pdf", "parts.csv", "--page", "3"], "has 2 pages, so there is no page 3"),
    (["broken.pdf", "parts.csv"], "broken.pdf can't be opened"),
])  # fmt: skip
def test_what_it_cannot_use_is_said_in_a_sentence(files, capsys, monkeypatch, args, says):
    monkeypatch.chdir(files)
    (files / "names.csv").write_text("Name\nBolt\n")
    (files / "broken.pdf").write_bytes(b"%PDF-1.7 nothing here")
    blank = Image.new("L", (300, 300), 255)
    blank.save(files / "manual.pdf", save_all=True, append_images=[blank])
    assert run(*args) == 2
    error = capsys.readouterr().err
    assert says in error
    assert "Traceback" not in error


def test_it_does_not_write_over_a_page_it_did_not_make(files, capsys):
    (files / "axle.html").write_text("my own page")
    assert run(files / "axle.png", files / "parts.csv") == 2
    assert "axle.html is already there" in capsys.readouterr().err
    assert (files / "axle.html").read_text() == "my own page"


def test_it_writes_over_its_own_page(files):
    assert run(files / "axle.png", files / "parts.csv") == 0
    assert run(files / "axle.png", files / "parts.csv") == 0
