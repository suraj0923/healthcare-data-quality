"""Audit encounter CSVs without emitting source rows or identifiers."""
import csv
import json
import sys
from collections import Counter

REQUIRED = {"encounter_id", "patient_nbr", "readmitted", "time_in_hospital"}


def audit(stream):
    reader = csv.DictReader(stream, strict=True)
    fields = reader.fieldnames or []
    if any(not f.strip() or f != f.strip() for f in fields) or not REQUIRED.issubset(fields) or len(fields) != len(set(fields)):
        raise ValueError("Missing required or duplicate columns")
    errors, missing = Counter(), Counter()
    seen = set()
    total = rejected = 0
    for row in reader:
        total += 1
        if None in row or None in row.values():
            raise ValueError(f"Wrong field count on line {reader.line_num}")
        row = {k: v.strip() for k, v in row.items()}
        missing.update(k for k, v in row.items() if v in ("", "?"))
        issues = []
        key = row["encounter_id"]
        if key in ("", "?"):
            issues.append("missing_encounter")
        elif key in seen:
            issues.append("duplicate_encounter")
        else:
            seen.add(key)
        if row["patient_nbr"] in ("", "?"):
            issues.append("missing_patient")
        if row["readmitted"] not in ("NO", "<30", ">30"):
            issues.append("invalid_outcome")
        if row["time_in_hospital"] not in VALID_STAYS:
            issues.append("invalid_stay")
        rejected += bool(issues)
        errors.update(issues)
    if not total:
        raise ValueError("No encounters")
    return dict(schema=sorted(fields), rows=total, failed_rows=rejected, passing_rows=total-rejected,
                errors=errors, missing_counts=missing)


VALID_STAYS = {str(i) for i in range(1, 15)}

if __name__ == "__main__":
    try:
        with open(sys.argv[1], encoding="utf-8-sig", newline="") as source:
            report = audit(source)
    except (IndexError, ValueError, OSError, csv.Error) as exc:
        sys.exit(f"Supply a valid encounter CSV: {exc}")
    print(json.dumps(report, indent=2, sort_keys=True))
    sys.exit(2 if report["failed_rows"] else 0)
