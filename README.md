# Sensor monitor (simulated): test of sensor logic

All data is synthetic. Files under `input/synthetic/` and IDs starting `SYN-` were created for this test.

## Result
9 of 9 validation cases pass. On the supplied 24 rows: 11 normal, 13 above threshold, 0 rejected, no missing samples.
Evidence: `output/test_log.txt` and `output/validation-results.csv`.

## Reproduce
Requires Python 3.8 or later (tested on 3.13); no packages to install. Run from this folder:

    python3 tests/run_tests.py
    python3 src/sensor_logic.py input/original/practice-data.csv --out output

On Windows use `python` instead of `python3`. `run_tests.py` rewrites the result CSVs; it prints the log, so
use `python3 tests/run_tests.py > output/test_log.txt` to save it again.
Exit codes of `sensor_logic.py`: 0 = clean (threshold alarms allowed), 1 = rejected rows or timeline problems,
2 = input unusable.

## Workflow (original to output)
1. Supplied files are kept unchanged in `input/original/` (SHA-256 hashes are in the log).
2. No preceding task output was available, so a baseline was built from the supplied input.
3. Each row is validated, then compared with its threshold.
4. Timestamps are checked for missing samples.
5. Results are written to `output/*_results.csv` and `output/*_timeline.csv`.

## Assumptions and decisions
These are my choices; the supplied files do not define them.

| Topic | Decision | Reason |
|---|---|---|
| Valid range | value and threshold must be 0-100 inclusive, all sensors | No units or limits supplied; all supplied data falls inside |
| Alarm | value > threshold; equal is NORMAL | Needs a fixed rule; confirm with the system owner |
| Out of range vs alarm | Out of range means invalid data (rejected); above threshold is a valid reading | Keeps sensor faults apart from alarms |
| Missing field | Row is rejected and the field named; nothing is filled in | Learning guide: do not silently replace missing values |
| Missing sample | One sample per hour across the whole stream; larger gaps are counted | Matches the supplied timestamps |
| Sensor / status | voltage, current, temperature / open, pending, closed | Values seen in the supplied data |
| status | Does not affect the alarm result | Its meaning is not defined |
| Duplicate ID | Later occurrence is rejected | IDs should identify one sample |

## Validation cases
| ID | Case | Input |
|---|---|---|
| T01 | Normal input | practice data |
| T02 | Empty file | synthetic |
| T03 | Out of range and boundaries (-1, 101, -5, 0, 100, equal to threshold) | synthetic |
| T04 | Header only | synthetic |
| T05 | Missing fields | synthetic |
| T06 | Missing samples: rows 5, 6 and 12 removed | synthetic, from practice data |
| T07 | Text, NaN, infinity, bad timestamp, unknown sensor, duplicate ID | synthetic |
| T08 | Which samples exceed their threshold | practice data |
| T09 | JSON input gives the same result as CSV | supplied JSON |

Sensitivity check, done once by hand and not part of `run_tests.py`: changing `>` to `>=` made T03 fail, and
disabling the range check also made T03 fail.

## Limitations
- Missing samples before the first or after the last timestamp cannot be detected.
- A gap in one sensor's own series is not detected; the check covers the combined stream.
- A row with a missing or bad timestamp also shows up as a gap if it was between other samples.
- One shared range for all sensors is a placeholder, not a physical specification.
- Batch files only: no hardware, live streaming, noise filtering or hysteresis was tested.
