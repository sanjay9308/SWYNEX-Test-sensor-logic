"""Sensor monitor logic (simulated). Python 3.8+, standard library only."""
import argparse, csv, json, re, sys
from datetime import datetime, timedelta
from pathlib import Path

FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]
# Assumptions (not defined by the supplied files), see README.
RANGE_MIN, RANGE_MAX = 0, 100
INTERVAL = timedelta(hours=1)
SENSORS = {"voltage", "current", "temperature"}
STATUSES = {"open", "pending", "closed"}
NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")


class InputError(Exception):
    """The whole input is unusable."""


def text(x):
    return "" if x is None else str(x).strip()


def load(path):
    path = Path(path)
    if not path.is_file():
        raise InputError("FILE_NOT_FOUND")
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.strip():
        raise InputError("EMPTY_INPUT")
    if path.suffix.lower() == ".json":
        try:
            rows = json.loads(raw)
        except json.JSONDecodeError:
            raise InputError("BAD_JSON")
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise InputError("BAD_STRUCTURE")
    else:
        reader = csv.DictReader(raw.splitlines())
        missing = [f for f in FIELDS if f not in (reader.fieldnames or [])]
        if missing:
            raise InputError("MISSING_COLUMNS:" + "|".join(missing))
        rows = list(reader)
    if not rows:
        raise InputError("EMPTY_INPUT")
    return rows


def number(x):
    """Return (number, problem). Booleans, text, NaN and infinity are invalid."""
    s = text(x)
    if isinstance(x, bool) or not NUMBER.fullmatch(s):
        return None, "INVALID_NUMBER"
    n = float(s)
    if not RANGE_MIN <= n <= RANGE_MAX:   # also catches overflow to infinity
        return None, "OUT_OF_RANGE"
    return n, None


def timestamp(x):
    try:
        t = datetime.fromisoformat(text(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else None


def evaluate(rows):
    results, times, seen = [], [], set()
    for i, row in enumerate(rows, 1):
        issues = [f"MISSING_{f.upper()}" for f in FIELDS if not text(row.get(f))]
        if None in row:
            issues.append("EXTRA_COLUMNS")
        sid = text(row.get("sample_id"))
        if sid:
            if sid in seen:
                issues.append("DUPLICATE_ID")
            seen.add(sid)
        nums = {}
        for f in ("value", "threshold"):
            if text(row.get(f)):
                nums[f], problem = number(row.get(f))
                if problem:
                    issues.append(f"{problem}_{f.upper()}")
        for f, allowed in (("sensor", SENSORS), ("status", STATUSES)):
            if text(row.get(f)) and text(row.get(f)) not in allowed:
                issues.append(f"UNKNOWN_{f.upper()}")
        if text(row.get("timestamp")):
            t = timestamp(row.get("timestamp"))
            if t is None:
                issues.append("BAD_TIMESTAMP")
            else:
                times.append((t, sid or f"row {i}"))
        if issues:
            result = "REJECTED"      # never guess or fill in a value
        else:
            result = "ABOVE_THRESHOLD" if nums["value"] > nums["threshold"] else "NORMAL"
        results.append({"row": i, **{f: text(row.get(f)) for f in FIELDS},
                        "result": result, "issues": ";".join(issues)})
    return results, check_timeline(times)


def check_timeline(times):
    events = []
    times = sorted(times)
    for (a, a_id), (b, b_id) in zip(times, times[1:]):
        step = b - a
        if step == INTERVAL:
            continue
        missing = 0
        if not step:
            kind = "DUPLICATE_TIMESTAMP"
        elif step % INTERVAL:
            kind = "OFF_CADENCE"
            missing = step // INTERVAL
        else:
            kind = "MISSING_SAMPLES"
            missing = step // INTERVAL - 1
        events.append({"type": kind, "after": a_id, "before": b_id,
                       "from": a.isoformat(), "to": b.isoformat(), "missing_count": missing})
    return events


def summarise(results, events):
    count = lambda r: sum(x["result"] == r for x in results)
    return {"rows": len(results), "normal": count("NORMAL"),
            "above_threshold": count("ABOVE_THRESHOLD"), "rejected": count("REJECTED"),
            "missing_samples": sum(e["missing_count"] for e in events),
            "timeline_events": len(events)}


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input")
    ap.add_argument("--out", default="output")
    a = ap.parse_args(argv)
    try:
        results, events = evaluate(load(a.input))
    except InputError as e:
        print(f"INPUT ERROR: {e}")
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(a.input).stem + "_" + Path(a.input).suffix.lstrip(".")
    write_csv(out / f"{stem}_results.csv", ["row", *FIELDS, "result", "issues"], results)
    write_csv(out / f"{stem}_timeline.csv",
              ["type", "after", "before", "from", "to", "missing_count"], events)
    s = summarise(results, events)
    print(json.dumps(s))
    return 1 if s["rejected"] or events else 0


if __name__ == "__main__":
    sys.exit(main())
