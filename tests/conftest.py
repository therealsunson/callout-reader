import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from callout_reader.engine import Engine


@pytest.fixture(scope="session")
def engine():
    return Engine()


class Drawing:
    """A made-up parts drawing. It remembers where it printed each number."""

    def __init__(self, width=1400, height=1000, size=34):
        self.image = Image.new("L", (width, height), 255)
        self.pen = ImageDraw.Draw(self.image)
        self.font = ImageFont.load_default(size)
        self.printed: list[tuple[str, float, float]] = []
        self.pen.rounded_rectangle((480, 330, 920, 670), 40, outline=0, width=4)
        self.pen.ellipse((600, 400, 800, 600), outline=0, width=4)

    def number(self, label, x, y):
        """Print a number and its leader line, which stops short of it."""
        self.pen.text((x, y), label, fill=0, font=self.font, anchor="mm")
        self.printed.append((label, x, y))
        toward = 1 if x < 700 else -1
        self.pen.line((x + toward * 45, y, x + toward * 150, y + (500 - y) * 0.3), fill=0, width=3)
        return self

    def note(self, text, x, y):
        self.pen.text((x, y), text, fill=0, font=self.font, anchor="mm")
        return self

    def dashes(self, x, y, count=9, length=24):
        """A dashed vertical line whose dashes are as tall as a digit."""
        for i in range(count):
            self.pen.line((x, y + i * (length + 10), x, y + i * (length + 10) + length), fill=0, width=3)
        return self

    @property
    def pixels(self):
        return np.asarray(self.image)


@pytest.fixture
def drawing():
    return Drawing()
