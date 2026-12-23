"""Find the item numbers printed on a parts drawing.

Two looks. The first is ordinary OCR over the whole drawing. It misses many lone digits, because text
finders are made for words. But the numbers it is sure of show what this drawing's own digits look like:
how tall they are, how thick, how far apart, and what its 7 is. So the second look goes through every
separate mark of that size, reads each by itself, and keeps the ones that look like them. A bolt or a
dash can read as a digit. It doesn't look like this drawing's.

Where it can't tell, it leaves the number out and says so. A wrong place is worse than a missing one.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .engine import Engine, Text
from .rule import SURE, agreed, label_of

# All sizes are shares of the drawing's own digit height. benchmarks/ says which manuals they were set on.
_HEIGHT_OFF = 0.16  # a digit is as tall as the others, give or take this much
_NARROW, _WIDE = 0.225, 0.95  # how wide a digit is: a 1 with its flag is wider than a dash
_PIECE = 0.40  # a mark from this height can be part of a digit
_STEP = 0.80  # from the middle of one digit to the middle of the next, where the drawing doesn't show it
_LEAST_STEP = 0.50  # and at least this, where it does
_REACH = 1.25  # digits of one number stand this many steps apart, or less
_SPACE = 1.15  # a step this much wider than the next widest has a space in it
_BESIDE = -0.35, 0.05  # where the near side of a next digit would be, from one step away
_HALF = 0.35  # a digit with this share of ink there is half a number
_RING = 0.30  # look this far around a number for other lines
_CROWDED = 0.15  # and take no number with a larger share of ink than this around it
_LEVEL = 0.07, 0.13  # how far off level two digits of one number are: at their tops or their feet, and at the other
_ALIKE = 0.90  # how much a digit looks like the same digit elsewhere on the drawing, 1 being exactly
_THIN, _THICK = 0.80, 1.35  # how thick its lines are next to the others'
_SURER = 0.998  # the score a number needs where the drawing has nothing to compare it with


class DrawingError(ValueError):
    """The drawing can't be read. The message says why, in words for the person who sent it."""


@dataclass(frozen=True)
class Place:
    """Where a number is printed: its centre and size in the drawing's pixels, and how sure the read is."""

    x: float
    y: float
    width: float
    height: float
    score: float


@dataclass
class Reading:
    width: int
    height: int
    places: dict[str, list[Place]] = field(default_factory=dict)
    """Every place each item number is printed. An item that was not found is not in it."""
    missing: list[str] = field(default_factory=list)


def read_drawing(drawing: str | Path | np.ndarray, items: list[str], engine: Engine | None = None) -> Reading:
    """Find where each item of a parts list is printed on a drawing.

    `drawing` is a picture file or its pixels. An item is only placed where the reads are sure;
    the rest come back in `missing`, so nobody has to guess what was left out.
    """
    grey = _grey(load_picture(drawing) if isinstance(drawing, (str, Path)) else drawing)
    engine = engine or Engine()
    listed = {label_of(item) or item.upper(): item for item in items}
    reading = Reading(width=grey.shape[1], height=grey.shape[0])

    ink = _Ink(grey)
    texts = engine.find_text(cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR))
    numbers = [text for text in texts if text.score >= SURE and _is_number(text, listed)]
    words = [text for text in texts if _is_words(text.text)]
    ink.cut_pairs(_height(ink, [ink.inside(text) for text in numbers]))
    digits = _Digits(ink, [(_printed(text), ink.inside(text)) for text in numbers] or _lone_digits(ink, engine, words))
    found, done, doubted = [], words, []
    for text in numbers:
        if digits.believes(text):
            found.append((label_of(text.text), digits.place(text)))
            done.append(text)
        else:
            doubted.append(digits.marks_in(text))
    found += _second_look(ink, engine, digits, done, doubted)

    for label, place in sorted(found, key=lambda pair: (pair[1].y, pair[1].x)):
        if label in listed:
            reading.places.setdefault(listed[label], []).append(place)
    reading.missing = [item for item in dict.fromkeys(listed.values()) if item not in reading.places]
    return reading


def load_picture(path: str | Path) -> np.ndarray:
    """A picture file's pixels. (cv2.imread can't open some file names on Windows, so it gets the bytes.)"""
    data = np.frombuffer(Path(path).read_bytes(), np.uint8)
    pixels = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if pixels is None:
        raise DrawingError(f"{Path(path).name} is not a picture this can open. Use a PNG, JPEG, TIFF or PDF.")
    return pixels


def _grey(pixels: np.ndarray) -> np.ndarray:
    return pixels if pixels.ndim == 2 else cv2.cvtColor(pixels, cv2.COLOR_BGR2GRAY)


def _is_words(text: str) -> bool:
    """A note or a title, or a number with a dash in it: a range ("12-15"), a page or a part number. No callouts."""
    return sum(letter.isalpha() for letter in text) >= 2 or re.search(r"\d ?- ?\d", text) is not None


def _is_number(text: Text, listed: dict[str, str]) -> bool:
    label = label_of(text.text)
    return label is not None and (label != "0" or "0" in listed)  # any small circle reads as a 0


def _printed(text: Text) -> str:
    """The marks a number is made of: "03" and "(3)" are both item 3."""
    return text.text.strip().rstrip(".")


@dataclass
class _Box:
    left: float
    top: float
    right: float
    bottom: float

    def inside(self, texts: list[Text]) -> bool:
        x, y = (self.left + self.right) / 2, (self.top + self.bottom) / 2
        return any(text.left <= x <= text.right and text.top <= y <= text.bottom for text in texts)

    def place(self, score: float) -> Place:
        x, y = (self.left + self.right) / 2, (self.top + self.bottom) / 2
        return Place(x, y, width=self.right - self.left, height=self.bottom - self.top, score=score)


class _Ink:
    """The drawing in black and white, and each separate mark on it."""

    def __init__(self, grey: np.ndarray):
        self.grey = grey
        _, self.black = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        self._find_marks()

    def _find_marks(self) -> None:
        _, self.marks, sizes, self.middles = cv2.connectedComponentsWithStats(self.black, connectivity=8)
        sizes[0] = 0  # the paper
        self.left, self.top, self.wide, self.tall = sizes[:, :4].T
        self.middle = self.left + self.wide / 2

    def cut_pairs(self, height: float) -> None:
        """Two digits often touch in a scan, and are one mark. Cut it in two where it has the least ink, if both
        halves are then as tall as a digit."""
        widest = _WIDE * height
        pairs = (abs(self.tall - height) <= _HEIGHT_OFF * height) & (self.wide > widest) & (self.wide <= 2 * widest)
        for mark in np.flatnonzero(pairs):
            shape = self.shape(mark)
            first, last = round(0.25 * shape.shape[1]), round(0.75 * shape.shape[1])
            column = first + int(np.argmin(shape[:, first:last].sum(axis=0)))
            halves = shape[:, :column], shape[:, column + 1 :]
            if min(_rows_with_ink(half) for half in halves) >= (1 - _HEIGHT_OFF) * height:
                rows = self.top[mark] + np.flatnonzero(shape[:, column])
                self.black[rows, self.left[mark] + column] = 0
        self._find_marks()

    def inside(self, text: Text) -> np.ndarray:
        """The marks in a text's box that are no taller than the box, from left to right."""
        x, y = self.middles.T
        inside = (x >= text.left) & (x <= text.right) & (y >= text.top) & (y <= text.bottom)
        marks = np.flatnonzero(inside & (self.tall > 0) & (self.tall <= 1.2 * (text.bottom - text.top)))
        return marks[np.argsort(self.left[marks], kind="stable")]

    def shape(self, mark: int) -> np.ndarray:
        """A mark on its own, True where there is ink."""
        left, top, wide, tall = self.left[mark], self.top[mark], self.wide[mark], self.tall[mark]
        return self.marks[top : top + tall, left : left + wide] == mark

    def box(self, marks: np.ndarray) -> _Box:
        left, top, right, bottom = self.left, self.top, self.left + self.wide, self.top + self.tall
        return _Box(
            *(int(edge) for edge in (left[marks].min(), top[marks].min(), right[marks].max(), bottom[marks].max()))
        )

    def share(self, box: _Box, without: np.ndarray) -> float:
        """How much of a box is ink, from 0 to 1, leaving out these marks."""
        cut = np.s_[
            max(0, round(box.top)) : max(0, round(box.bottom)), max(0, round(box.left)) : max(0, round(box.right))
        ]
        others = (self.black[cut] > 0) & ~np.isin(self.marks[cut], without)
        return float(others.mean()) if others.size else 0.0


def _rows_with_ink(shape: np.ndarray) -> int:
    rows = np.flatnonzero(shape.any(axis=1))
    return int(rows[-1] - rows[0]) + 1 if len(rows) else 0


def _height(ink: _Ink, numbers: list[np.ndarray]) -> float:
    """How tall this drawing's digits are, by the marks of its sure numbers."""
    tallest = [ink.tall[marks].max() for marks in numbers if len(marks)]
    return float(np.median(tallest)) if tallest else 0.0


class _Digits:
    """What this drawing's digits look like, by its sure numbers: each as printed, and the marks it is made of."""

    def __init__(self, ink: _Ink, numbers: list[tuple[str, np.ndarray]]):
        self.ink = ink
        self.height = _height(ink, [marks for _, marks in numbers])
        self.stroke = self.step = 0.0
        self.samples: dict[str, dict[int, np.ndarray]] = {}
        if not self.height:
            return
        strokes, steps = [], [_LEAST_STEP * self.height]
        for printed, marks in numbers:
            marks = self._as_tall(marks, len(printed))
            if len(marks):
                strokes.append(_thickness(ink, marks))
            if len(marks) == len(printed):
                steps += list(np.diff(ink.middle[marks]))
                for digit, mark in zip(printed, marks, strict=True):
                    self.samples.setdefault(digit, {})[mark] = _portrait(ink.shape(mark))
        self.stroke = float(np.median(strokes)) if strokes else 0.0
        self.step = float(max(steps)) if len(steps) > 1 else _STEP * self.height

    def _as_tall(self, marks: np.ndarray, digits: int) -> np.ndarray:
        right_height = abs(self.ink.tall[marks] - self.height) <= _HEIGHT_OFF * self.height
        return marks[right_height & (self.ink.wide[marks] <= digits * _WIDE * self.height)]

    def marks_in(self, text: Text) -> np.ndarray:
        """The marks in a number's box that are its digits. Two that touch are one mark."""
        return self._as_tall(self.ink.inside(text), len(_printed(text)))

    def believes(self, text: Text) -> bool:
        """Is what the first look read here a whole number, printed like the others?"""
        printed, inside, marks = _printed(text), self.ink.inside(text), self.marks_in(text)
        if not len(marks):  # its digits touch the drawing's lines, or it is far too small
            return len(printed) > 1 and not len(inside)  # a hole or a washer reads as one digit, never as two
        tall, wide = self.ink.tall[inside] / self.height, self.ink.wide[inside] / self.height
        pieces = (tall >= _PIECE) & (tall <= 1 + _HEIGHT_OFF) & (wide <= _WIDE)
        if len(marks) >= len(printed) and pieces.sum() > len(printed):
            return False  # more is printed here than was read: the 1 of a 15 whose 5 is cut off
        if len(printed) == 1 and self.half_a_number(marks):
            return False
        alike = self.likeness(printed, marks)
        return alike is None or alike >= _ALIKE or self.same_stroke(marks)

    def place(self, text: Text) -> Place:
        """Where a number is, by its ink. The box the OCR draws round a text is a loose one."""
        marks = self.marks_in(text)
        box = self.ink.box(marks) if len(marks) else _Box(text.left, text.top, text.right, text.bottom)
        if len(marks) < len(_printed(text)) and box.right - box.left < 0.45 * (text.right - text.left):
            box.left, box.right = text.left, text.right  # one of its digits touches a line, so that mark isn't here
        return box.place(text.score)

    def half_a_number(self, marks: np.ndarray) -> bool:
        """Does a single digit have so much ink beside it that a second one may stand there?"""
        if len(marks) > 1:
            return False
        middle, box = self.ink.middle[marks[0]], self.ink.box(marks)
        near, far = (self.step + share * self.height for share in _BESIDE)
        beside = (
            _Box(middle - far, box.top, middle - near, box.bottom),
            _Box(middle + near, box.top, middle + far, box.bottom),
        )
        return max(self.ink.share(place, without=marks) for place in beside) >= _HALF

    def likeness(self, printed: str, marks: np.ndarray) -> float | None:
        """How much these marks look like the same digits elsewhere on the drawing, by the one that does least.
        None where there is nothing to compare."""
        if len(marks) != len(printed):
            return None
        least = 1.0
        for digit, mark in zip(printed, marks, strict=True):
            others = [sample for other, sample in self.samples.get(digit, {}).items() if other != mark]
            if not others:
                return None
            portrait = _portrait(self.ink.shape(mark))
            least = min(least, max(_overlap(portrait, sample) for sample in others))
        return least

    def same_stroke(self, marks: np.ndarray) -> bool:
        return _THIN * self.stroke <= _thickness(self.ink, marks) <= _THICK * self.stroke


def _lone_digits(ink: _Ink, engine: Engine, words: list[Text]) -> list[tuple[str, np.ndarray]]:
    """Digits to start from on a drawing where the OCR saw no number: marks that stand alone and surely read as
    a digit. The height most of them share is the height of its numbers."""
    height = ink.black.shape[0]
    fits = (
        (ink.tall >= height / 250)
        & (ink.tall <= height / 25)
        & (ink.wide >= _NARROW * ink.tall)
        & (ink.wide <= _WIDE * ink.tall)
    )
    sure = []
    for mark in np.flatnonzero(fits):
        marks, tall = np.array([mark]), float(ink.tall[mark])
        box = ink.box(marks)
        if not box.inside(words) and not _crowded(ink, marks, box, tall):
            number = agreed(*(engine.read_line(copies) for copies in _copies(ink, marks, box, tall)))
            if number and len(number[0]) == 1 and number[0] != "0":
                sure.append((number[0], marks, tall))
    alike = [[one for one in sure if abs(one[2] - tall) <= _HEIGHT_OFF * tall] for _, _, tall in sure]
    digits = max(alike, key=lambda group: len({digit for digit, _, _ in group}), default=[])
    if all(digit == "1" for digit, _, _ in digits):
        return []  # any short line reads as a 1, so on their own they prove nothing
    return [(digit, marks) for digit, marks, _ in digits]


def _second_look(
    ink: _Ink, engine: Engine, digits: _Digits, done: list[Text], doubted: list[np.ndarray]
) -> list[tuple[str, Place]]:
    """The numbers the first look missed. `done` is what it has read, `doubted` the marks it read wrong."""
    if not digits.height:
        return []
    found = []
    for marks in _rows(ink, digits):
        box = ink.box(marks)
        if box.inside(done) or any(np.array_equal(marks, others) for others in doubted):
            continue
        if _crowded(ink, marks, box, digits.height) or digits.half_a_number(marks):
            continue
        number = agreed(*(engine.read_line(copies) for copies in _copies(ink, marks, box, digits.height)))
        if number is None:
            continue
        label, score = number
        alike = digits.likeness(label.zfill(len(marks)), marks)
        if alike >= _ALIKE if alike is not None else score >= _SURER and digits.same_stroke(marks):
            found.append((label, box.place(score)))
    return found


def _rows(ink: _Ink, digits: _Digits) -> list[np.ndarray]:
    """The separate marks as tall as a digit, those that stand like the digits of one number together."""
    height, reach = digits.height, _REACH * digits.step
    fits = (
        (abs(ink.tall - height) <= _HEIGHT_OFF * height) & (ink.wide >= _NARROW * height) & (ink.wide <= _WIDE * height)
    )
    foot = ink.top + ink.tall

    def next_to(mark: int, last: int) -> bool:
        off = sorted((abs(ink.top[mark] - ink.top[last]) / height, abs(foot[mark] - foot[last]) / height))
        beside = ink.left[mark] >= ink.left[last] + ink.wide[last] and ink.middle[mark] - ink.middle[last] <= reach
        return beside and off[0] <= _LEVEL[0] and off[1] <= _LEVEL[1]

    rows: list[list[int]] = []
    for mark in sorted(np.flatnonzero(fits), key=lambda i: ink.left[i]):
        for row in rows:
            if next_to(mark, row[-1]):
                row.append(mark)
                break
        else:
            rows.append([mark])
    return [np.array(number) for row in rows for number in _numbers_in(ink, row)]


def _numbers_in(ink: _Ink, row: list[int]) -> list[list[int]]:
    """A row of up to three digits is a number. A longer one may be two, side by side: in "13 14", one step from
    digit to digit is much wider than the others. Otherwise it is a page number or the like, and no callout."""
    if len(row) <= 3:
        return [row]
    steps = np.diff(ink.middle[row])
    second, widest = np.sort(steps)[-2:]
    if widest < _SPACE * second:
        return []
    cut = int(np.argmax(steps)) + 1
    return _numbers_in(ink, row[:cut]) + _numbers_in(ink, row[cut:])


def _crowded(ink: _Ink, marks: np.ndarray, box: _Box, height: float) -> bool:
    """A callout stands in white space. The pieces of a dashed line, a hatch or a bolt do not."""
    reach = max(1, round(_RING * height))
    around = _Box(box.left - reach, box.top - reach, box.right + reach, box.bottom + reach)
    return ink.share(around, without=marks) > _CROWDED


def _copies(ink: _Ink, marks: np.ndarray, box: _Box, height: float) -> tuple[np.ndarray, np.ndarray]:
    """These marks alone on white paper, once and three times in a row."""
    cut = np.s_[box.top : box.bottom, box.left : box.right]
    one = np.where(np.isin(ink.marks[cut], marks), ink.grey[cut], 255).astype(np.uint8)
    space = np.full((one.shape[0], max(3, round(0.18 * height))), 255, np.uint8)
    edge = round(0.45 * height)
    images = one, np.hstack([one, space, one, space, one])
    return tuple(
        cv2.cvtColor(cv2.copyMakeBorder(i, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=255), cv2.COLOR_GRAY2BGR)
        for i in images
    )


def _thickness(ink: _Ink, marks: np.ndarray) -> float:
    """How thick the lines of these marks are: a line's area is half its outline times its thickness."""
    area = outline = 0.0
    for mark in marks:
        shape = np.pad(ink.shape(mark), 1).astype(np.uint8)
        edges, _ = cv2.findContours(shape, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        area += float(shape.sum())
        outline += sum(cv2.arcLength(edge, True) for edge in edges)
    return 2 * area / max(outline, 1.0)


def _portrait(shape: np.ndarray, size: int = 32) -> np.ndarray:
    """A digit drawn to one height and a little blurred, so two of them can be laid over each other."""
    height, width = shape.shape
    width = min(2 * size, max(1, round(width * size / height)))
    portrait = np.zeros((size, 2 * size), np.float32)
    left = size - width // 2
    portrait[:, left : left + width] = cv2.resize(shape.astype(np.float32), (width, size), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(portrait, (0, 0), 1.2)


def _overlap(one: np.ndarray, other: np.ndarray) -> float:
    """1 for the same picture, 0 for two that share nothing."""
    return float((one * other).sum() / np.sqrt((one * one).sum() * (other * other).sum()))
