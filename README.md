# callout-reader

Turn a scanned parts drawing and its parts list into a page you can click.

![A parts drawing beside its parts list. Pressing a part lights up its number on the drawing, and pressing a number shows its part.](docs/demo.gif)

In a parts manual the drawing says 14, the list on the next page says what 14 is, and your finger does the rest. callout-reader reads the numbers off the drawing and writes one HTML file in which each part and its number point at each other. The file works offline and needs no server.

## Use it

```bash
pip install git+https://github.com/therealsunson/callout-reader
callout-reader drawing.png parts.csv
```

The drawing is a picture (PNG, JPEG or TIFF) or a page of a PDF (`--page 12`). The parts list is a CSV file with a column of item numbers, called Item, Ref, No, Key or Callout. Its other columns are shown as they are. To try it, clone this repository and run it on the example:

```bash
callout-reader examples/axle.png examples/axle.csv
```

`--json FILE` saves the places for your own program. Or call it from Python:

```python
from callout_reader import load_parts, read_drawing

parts = load_parts("examples/axle.csv")
reading = read_drawing("examples/axle.png", parts.items)

reading.places["14"]  # both places: [Place(x=1030.0, y=738.5, width=22, height=23, score=0.9999), Place(...)]
reading.missing  # the items it did not find: []
```

It needs Python 3.10 or newer and about 800 MB of memory. It takes about two seconds a drawing without a graphics card. Nothing is uploaded: the OCR models are part of the install.

## How it works

1. **A first look** with ordinary OCR over the whole drawing. OCR is made for words, so it misses many lone digits. But the numbers it is sure of show what this drawing's digits look like: how tall, how thick, how far apart, and the shape of each one.
2. **A second look** at every separate mark of that size. Each is read by itself, once alone and once as three copies in a row, because the OCR is often unsure of a lone 7 and sure of 777. It counts if it looks like this drawing's own digits. A bolt or a dash can read as a digit, but it doesn't look like these.
3. **When it isn't sure, it leaves the number out** and says so. A wrong place is worse than a missing one.

The reader is about 400 lines, in [reader.py](src/callout_reader/reader.py).

## How good it is

The rules were set on nine US Army parts manuals, then measured once on four others: 40 drawings with 1,032 item numbers printed on them.

|  | Numbers found | Wrong places |
|---|---|---|
| The OCR engine by itself | 818 (79.3%) | 16 |
| callout-reader | 1,016 (98.4%) | 8 |

Of the 746 parts on those sheets, 743 were found at least once. Five of the eight wrong places had one cause, which has since been fixed, so the command below now shows three. The drawings and the answers are in [benchmarks](benchmarks), so you can check it yourself:

```bash
python benchmarks/run.py
```

## What it doesn't do

- **Read the parts list off the scan.** You bring that as a CSV file.
- **Find every number.** One that touches the drawing's lines, or is much smaller or lighter than the others, is often left out. A number printed in several places may be found in only some of them.
- **Follow ranges.** "2 THRU 7" is not linked to its parts.
- **Turn the page.** The drawing has to be the right way up. Photos and handwriting are not supported.
- **Promise the same for other books.** It has been measured on US Army manuals only. Numbers in circles work on made-up drawings, but I have not measured real ones.

## Working on it

```bash
pip install -e . --group dev && pytest             # the reader
cd viewer && npm ci && npm test && npm run build   # the page, which is built into the package
```

## Credits

The page is built on [react-viewbox-panzoom](https://github.com/therealsunson/react-viewbox-panzoom), my pan and zoom library. The OCR is [RapidOCR](https://github.com/RapidAI/RapidOCR) with PaddleOCR's models. The drawings come from US Army technical manuals marked "Approved for public release; distribution is unlimited."

If you find a mistake in the code or in the benchmark, please open an issue.

[MIT](LICENSE)
