"""The one file that talks to the OCR library: RapidOCR, with the models it ships. Nothing leaves the computer."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Text:
    """A piece of text on an image, and the box around it in the image's pixels."""

    text: str
    score: float
    left: float
    top: float
    right: float
    bottom: float


class Engine:
    """Loading the models takes about a second, so make one and use it for every drawing."""

    def __init__(self):
        from rapidocr import RapidOCR

        self._ocr = RapidOCR(params={"Global.log_level": "critical"})

    # The library remembers the switches of the last call, so every call names all three.
    # use_cls is its upside-down check. It stays off: it turned a printed 9 into a 6.

    def find_text(self, image: np.ndarray) -> list[Text]:
        """Every piece of text it finds on a drawing."""
        found = self._ocr(image, use_det=True, use_cls=False, use_rec=True)
        if found.boxes is None or found.txts is None:
            return []
        texts = []
        for box, text, score in zip(found.boxes, found.txts, found.scores, strict=True):
            xs, ys = np.asarray(box, dtype=float).T
            texts.append(Text(text, float(score), xs.min(), ys.min(), xs.max(), ys.max()))
        return texts

    def read_line(self, image: np.ndarray) -> tuple[str, float]:
        """What a small image says, taken as one line of text: (text, score)."""
        read = self._ocr(image, use_det=False, use_cls=False, use_rec=True)
        if not read.txts:
            return "", 0.0
        return read.txts[0], float(read.scores[0])
