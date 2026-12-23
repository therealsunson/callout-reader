# Benchmark

40 drawings from four US Army parts manuals, and every place an item number is printed on them.

```bash
python benchmarks/run.py                     # compare, in two or three minutes
python benchmarks/run.py --pictures looks    # and save each drawing with its places ringed
```

| Drawings | Manual | What it is about |
|---|---|---|
| `tractor-…` | TM 9-2320-363-24P | a truck tractor |
| `engine-…` | TM 9-2815-254-24P | a diesel engine |
| `scoop-…` | TM 5-3805-255-24P | a scoop loader |
| `water-…` | TM 10-4610-240-24P | a water purification unit |

All four are marked "Approved for public release; distribution is unlimited."

## How the drawings were picked

A script took ten figures from each manual, spread evenly from the first to the last, before the reader had seen any of them. It could only take figures whose parts list it could read from the PDF. They are saved in black and white at 200 dpi.

## The answers

They are in [drawings.json](drawings.json). `printed` has every place a number is printed, as x and y in the drawing's pixels. `elsewhere` has the items of the parts list that are not on this sheet: a large figure can run over several.

A number counts when it stands for one item, also inside a short note such as "3 AND 4". The ends of a range ("2 THRU 7"), page numbers and part numbers don't.

To make them, every place the reader gave was compared with the drawing, and every drawing was searched for numbers it had left out. If you find a mistake, please open an issue.

## The first run

On 22 December 2026 the reader found 1,016 of the 1,032 numbers and put 8 in a wrong place. Five of the eight were the same fault: it took a chapter number like 0012 apart and called its "001" item 1. That has been fixed, and the same drawings now give three wrong places.

The fix was made after seeing these drawings, so they no longer count as unseen. The first run is the fair number. A new manual would be the next honest test.

## The manuals the rules were set on

None of these are in the benchmark: TM 5-2420-230-24P, TM 5-3805-262-24P, TM 5-3810-306-24P, TM 5-4310-452-24P, TM 9-2320-280-24P, TM 9-6115-642-24P, TM 10-3930-660-24P, TM 10-3930-671-24P and TM 10-3930-673-24P.
