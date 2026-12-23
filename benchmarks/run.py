"""Read the 40 drawings and compare every place with the answers in drawings.json.

    python benchmarks/run.py                     # all of them, in two or three minutes
    python benchmarks/run.py water-079           # one or more, by name
    python benchmarks/run.py --pictures looks    # and save each drawing with its places marked

It also shows what the OCR engine finds by itself, so you can see what the rest of the reader adds.
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "src"))

from callout_reader import Engine, read_drawing  # noqa: E402
from callout_reader.reader import load_picture  # noqa: E402
from callout_reader.rule import label_of  # noqa: E402

NEAR = 15  # pixels between a place and the printed number it is for. The digits are 18 to 25 tall.
GREEN, RED, ORANGE = (60, 160, 40), (40, 40, 220), (0, 130, 255)

Spot = tuple[str, float, float]  # an item, and where


def main() -> None:
    options = argparse.ArgumentParser(description="Compare what the reader finds with the answers.")
    options.add_argument("names", nargs="*", help="only these drawings, such as water-079")
    options.add_argument("--pictures", type=Path, metavar="DIR", help="save each drawing with its places marked")
    options = options.parse_args()

    drawings = json.loads((HERE / "drawings.json").read_text())
    engine = Engine()
    totals = {"the OCR engine by itself": np.zeros(3, int), "callout-reader": np.zeros(3, int)}
    for drawing in drawings:
        name = Path(drawing["file"]).stem
        if options.names and name not in options.names:
            continue
        pixels = load_picture(HERE / "drawings" / drawing["file"])
        items = [*drawing["printed"], *drawing["elsewhere"]]
        printed = [(item, x, y) for item, spots in drawing["printed"].items() for x, y in spots]
        reading = read_drawing(pixels, items, engine)
        found = [(item, place.x, place.y) for item, places in reading.places.items() for place in places]
        for who, spots in zip(totals, (engine_alone(pixels, items, engine), found), strict=True):
            wrong, missed = compare(spots, printed)
            totals[who] += len(printed) - len(missed), len(wrong), len(printed)
        right = f"{len(printed) - len(missed):>3} of {len(printed):>3}"
        print(f"{name:<13} {right}" + told("wrong", wrong) + told("missed", missed), flush=True)
        if options.pictures:
            options.pictures.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(options.pictures / drawing["file"]), marked(pixels, found, wrong, missed))

    print(f"\n{'':<26}{'found':>14}{'wrong':>8}")
    for who, (right, wrong, printed) in totals.items():
        print(f"{who:<26}{f'{right:,} of {printed:,}':>14}{wrong:>8}{right / max(printed, 1):>9.1%}")


def engine_alone(pixels: np.ndarray, items: list[str], engine: Engine) -> list[Spot]:
    """Every text the engine finds that is a number in the list, as it comes."""
    numbers = [(label_of(text.text), text) for text in engine.find_text(pixels)]
    return [(item, (t.left + t.right) / 2, (t.top + t.bottom) / 2) for item, t in numbers if item in items]


def compare(found: list[Spot], printed: list[Spot]) -> tuple[list[Spot], list[Spot]]:
    """The places that are wrong, and the printed numbers that got none."""
    wrong, missed = [], list(printed)
    for item, x, y in found:
        near = [spot for spot in missed if spot[0] == item and max(abs(spot[1] - x), abs(spot[2] - y)) <= NEAR]
        if near:
            missed.remove(near[0])
        else:
            wrong.append((item, x, y))
    return wrong, missed


def told(what: str, spots: list[Spot]) -> str:
    return f"   {what}: " + ", ".join(f"{item} at {x:.0f},{y:.0f}" for item, x, y in spots) if spots else ""


def marked(pixels: np.ndarray, found: list[Spot], wrong: list[Spot], missed: list[Spot]) -> np.ndarray:
    """The drawing with a ring round each place: green if right, red if wrong, orange where one is missing."""
    picture = pixels.copy()
    rings = [(spot, RED if spot in wrong else GREEN) for spot in found] + [(spot, ORANGE) for spot in missed]
    for (item, x, y), colour in rings:
        spot = round(x), round(y)
        cv2.circle(picture, spot, 28, colour, 3, cv2.LINE_AA)
        beside = spot[0] + 24, spot[1] - 22
        cv2.putText(picture, item, beside, cv2.FONT_HERSHEY_SIMPLEX, 0.7, colour, 2, cv2.LINE_AA)
    return picture


if __name__ == "__main__":
    main()
