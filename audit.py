"""Audit encounter CSVs without emitting source rows or identifiers."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

DEFAULT_RULES = Path(__file__).with_name("rules.json")
MAX_CATEGORIES = 50


def load_rules(path=DEFAULT_RULES):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def audit(stream, rules=None):
    """Stream a CSV once. Rules for columns the file lacks are skipped and listed."""
    rules = rules or load_rules()
    reader = csv.DictReader(stream, strict=True)
    fields = reader.fieldnames or []
    if (any(not f.strip() or f != f.strip() for f in fields)
            or not set(rules["required"]).issubset(fields) or len(fields) != len(set(fields))):
        raise ValueError("Missing required or duplicate columns")

    present = set(fields)
    missing_tokens = set(rules["missing_tokens"])
    ranges = {k: v for k, v in rules["integer_ranges"].items() if k in present}
    allowed = {k: set(v) for k, v in rules["allowed_values"].items() if k in present}
    hidden = {k: set(v["codes"]) for k, v in rules["hidden_missing"].items() if k in present}
    cross = [r for r in rules["cross_field"] if set(r["when"]) | set(r["then_not"]) <= present]
    profile = {k: Counter() for k in rules["profile"] if k in present}

    errors, warnings, missing, coded = Counter(), Counter(), Counter(), Counter()
    seen, first_value, varies = set(), {}, set()
    numbers = {k: dict(count=0, total=0, min=None, max=None) for k in ranges}
    total = rejected = 0
    for row in reader:
        total += 1
        if None in row or None in row.values():
            raise ValueError(f"Wrong field count on line {reader.line_num}")
        row = {k: v.strip() for k, v in row.items()}
        absent = {k for k, v in row.items() if v in missing_tokens}
        missing.update(absent)
        coded.update(k for k, codes in hidden.items() if row[k] in codes)
        for k, v in row.items():
            if first_value.setdefault(k, v) != v:
                varies.add(k)

        issues = []
        key = row["encounter_id"]
        if key in missing_tokens:
            issues.append("missing_encounter")
        elif key in seen:
            issues.append("duplicate_encounter")
        else:
            seen.add(key)
        if row["patient_nbr"] in missing_tokens:
            issues.append("missing_patient")

        for k, (low, high) in ranges.items():
            text = row[k]
            value = int(text) if text.isascii() and text.isdigit() else None
            if value is None or not low <= value <= high:
                # The stay rule keeps its original name; a blank optional count is only missing.
                if k == "time_in_hospital":
                    issues.append("invalid_stay")
                elif k not in absent:
                    issues.append(f"invalid_{k}")
                continue
            n = numbers[k]
            n["count"] += 1
            n["total"] += value
            n["min"] = value if n["min"] is None else min(n["min"], value)
            n["max"] = value if n["max"] is None else max(n["max"], value)

        for k, values in allowed.items():
            if row[k] not in values and (k == "readmitted" or k not in absent):
                issues.append("invalid_outcome" if k == "readmitted" else f"invalid_{k}")

        soft = []
        for rule in cross:
            if (all(row[k] in v for k, v in rule["when"].items())
                    and all(row[k] in v for k, v in rule["then_not"].items())):
                (issues if rule["severity"] == "error" else soft).append(rule["name"])

        for k, counts in profile.items():
            value = row[k]
            # Cap distinct values so free text can never flood (or leak into) the report.
            if value not in counts and len(counts) >= MAX_CATEGORIES:
                value = "(other)"
            elif k in allowed and value not in allowed[k]:
                value = "(invalid)"
            counts[value] += 1

        rejected += bool(issues)
        errors.update(issues)
        warnings.update(soft)
    if not total:
        raise ValueError("No encounters")

    per_field = {}
    limit = rules["warn_missing_share"]
    for k in sorted(fields):
        share = (missing[k] + coded[k]) / total
        per_field[k] = dict(completeness=round(1 - share, 4),
                            status="warn" if share >= limit else "pass")
    constant = sorted(k for k in fields if k not in varies) if total > 1 else []
    needs_review = warnings or constant or any(f["status"] == "warn" for f in per_field.values())
    skipped = sorted((set(rules["integer_ranges"]) | set(rules["allowed_values"])
                      | set(rules["hidden_missing"])) - present)
    return dict(
        rules_version=rules["version"], schema=sorted(fields), rows=total,
        failed_rows=rejected, passing_rows=total - rejected,
        status="fail" if rejected else "warn" if needs_review else "pass",
        errors=dict(errors), warnings=dict(warnings),
        missing_counts=dict(missing), hidden_missing_counts=dict(coded),
        fields=per_field, constant_columns=constant, rules_skipped_for_absent_columns=skipped,
        distributions={k: dict(v) for k, v in profile.items()},
        numeric={k: dict(mean=round(v["total"] / v["count"], 4), min=v["min"], max=v["max"])
                 for k, v in numbers.items() if v["count"]})


def main(argv):
    try:
        rules = load_rules(argv[1]) if len(argv) > 1 else load_rules()
        with open(argv[0], encoding="utf-8-sig", newline="") as source:
            report = audit(source, rules)
    except (IndexError, KeyError, ValueError, OSError, csv.Error) as exc:
        sys.exit(f"Supply a valid encounter CSV and rules file: {exc}")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 2 if report["failed_rows"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
