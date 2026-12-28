"""Run all validation cases. Expected values are written by hand below."""
import contextlib, csv, hashlib, io, json, platform, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import sensor_logic as s

ORIG, SYN = "input/original/", "input/synthetic/"

def run(rel):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = s.main([str(ROOT / rel), "--out", str(ROOT / "output")])
    return code, buf.getvalue().strip()

def rows(rel):
    return s.evaluate(s.load(ROOT / rel))

def outcome(rel):
    r, _ = rows(rel)
    return [x["issues"] or x["result"] for x in r]

def summary(rel):
    code, out = run(rel)
    d = json.loads(out)
    return f"exit={code} rows={d['rows']} normal={d['normal']} above={d['above_threshold']} rejected={d['rejected']} missing={d['missing_samples']}"

def alarms(rel):
    return [int(x["sample_id"][-2:]) for x in rows(rel)[0] if x["result"] == "ABOVE_THRESHOLD"]

def gaps(rel):
    run(rel)
    return [(e["after"], e["before"], e["missing_count"]) for e in rows(rel)[1]]

def error(rel):
    code, out = run(rel)
    return f"exit={code} {out}"

def issues(rel):
    run(rel)
    return outcome(rel)

CASES = [
 ("T01", "Normal input", ORIG+"practice-data.csv", summary,
  "exit=0 rows=24 normal=11 above=13 rejected=0 missing=0"),
 ("T02", "Missing or empty input: empty file", SYN+"synthetic_empty.csv", error,
  "exit=2 INPUT ERROR: EMPTY_INPUT"),
 ("T03", "Constraint violation: outside 0-100, plus boundaries", SYN+"synthetic_out_of_range.csv", issues,
  ["OUT_OF_RANGE_VALUE", "OUT_OF_RANGE_VALUE", "OUT_OF_RANGE_THRESHOLD", "NORMAL", "ABOVE_THRESHOLD", "NORMAL"]),
 ("T04", "Header only, no samples", SYN+"synthetic_header_only.csv", error,
  "exit=2 INPUT ERROR: EMPTY_INPUT"),
 ("T05", "Missing fields are reported, not filled", SYN+"synthetic_missing_fields.csv", issues,
  ["MISSING_VALUE", "MISSING_THRESHOLD", "MISSING_SENSOR", "MISSING_TIMESTAMP", "NORMAL"]),
 ("T06", "Missing samples (rows 5, 6, 12 removed)", SYN+"synthetic_missing_samples.csv", gaps,
  [("SAMPLE-0004", "SAMPLE-0007", 2), ("SAMPLE-0011", "SAMPLE-0013", 1)]),
 ("T07", "Invalid type, timestamp, sensor, duplicate ID", SYN+"synthetic_invalid_values.csv", issues,
  ["INVALID_NUMBER_VALUE", "INVALID_NUMBER_VALUE", "INVALID_NUMBER_VALUE", "BAD_TIMESTAMP",
   "UNKNOWN_SENSOR", "NORMAL", "DUPLICATE_ID"]),
 ("T08", "Above-threshold sample numbers", ORIG+"practice-data.csv", alarms,
  [3, 4, 7, 8, 9, 12, 14, 15, 18, 19, 21, 23, 24]),
 ("T09", "JSON input matches CSV input", ORIG+"mock-input.json",
  lambda rel: rows(rel) == rows(ORIG+"practice-data.csv"), True),
]

def main():
    print(f"Python {platform.python_version()} | range {s.RANGE_MIN}-{s.RANGE_MAX} | interval {s.INTERVAL}")
    for f in sorted((ROOT / ORIG).iterdir()):
        print(f"sha256 {hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}")
    table = []
    for tid, name, rel, fn, expected in CASES:
        try:
            observed = fn(rel)
        except Exception as e:
            observed = f"EXCEPTION {type(e).__name__}: {e}"
        verdict = "PASS" if observed == expected else "FAIL"
        table.append(dict(test_id=tid, test_case=name, expected=str(expected), observed=str(observed),
                          pass_fail=verdict, evidence=f"output/test_log.txt [{tid}]; input {rel}"))
        print(f"\n[{tid}] {verdict} - {name}\n  input:    {rel}\n  expected: {expected}\n  observed: {observed}")
    s.write_csv(ROOT / "output" / "validation-results.csv", list(table[0]), table)
    passed = sum(t["pass_fail"] == "PASS" for t in table)
    print(f"\n{passed}/{len(table)} passed")
    return 0 if passed == len(table) else 1

if __name__ == "__main__":
    sys.exit(main())
