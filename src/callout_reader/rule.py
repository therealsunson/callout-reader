"""What counts as an item number. No images here, only what the OCR said about them."""

import re

SURE = 0.95
"""A read counts from this score. The OCR's scores run from 0 to 1."""

_LABEL = re.compile(r"\(?([0-9]{1,3}[A-Za-z]?)\)?\.?")


def label_of(text: str) -> str | None:
    """The item number a piece of text is, as the parts list and the drawing both know it, or None.

    "(3)", "3." and "03" are all "3". Text with anything else in it ("M10", "3/8", "24 V") is not one.
    """
    match = _LABEL.fullmatch(text.strip())
    if match is None:
        return None
    return match[1].upper().lstrip("0") or "0"


def agreed(one: tuple[str, float], three: tuple[str, float]) -> tuple[str, float] | None:
    """The number a mark shows, from two reads of it: once alone, and as three copies in a row.

    OCR is trained on words, so a digit on its own is its weak spot. It is often unsure of a lone 7, and
    now and then takes it for a 1, while it is sure of 777. Each read is (text, score). At least one has to
    be sure, and the other may not be sure of something else.
    """
    alone, alone_score = label_of(one[0]), one[1]
    copies, copies_score = _repeated(three[0]), three[1]
    if alone is not None and alone == copies:
        return (alone, max(alone_score, copies_score)) if max(alone_score, copies_score) >= SURE else None
    if copies is not None and copies_score >= SURE and not (alone_score >= SURE and alone is not None):
        return copies, copies_score
    if alone is not None and alone_score >= SURE and copies is None:
        return alone, alone_score
    return None


def _repeated(text: str) -> str | None:
    """The number that `text` holds three times over: "282828" is "28"."""
    text = "".join(text.split())
    size, left = divmod(len(text), 3)
    if left or not size or text != text[:size] * 3:
        return None
    return label_of(text[:size])
