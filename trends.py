"""Compare aggregate batch reports without reading individual encounters."""
import json
import sys
from math import log

PSI_LIMIT = 0.2  # common rule of thumb, not a validated threshold
VOLUME_LIMIT = 50  # percent


def psi(old, new):
    """Population stability index between two category count tables."""
    keys = set(old) | set(new)
    a_total, b_total = sum(old.values()), sum(new.values())
    score = 0.0
    for k in keys:
        a = max(old.get(k, 0) / a_total, 1e-4)
        b = max(new.get(k, 0) / b_total, 1e-4)
        score += (b - a) * log(b / a)
    return score


def compare(old, new, limit=5):
    if old.get("schema") != new.get("schema"):
        raise ValueError("Schema changed. Reconcile columns before comparing rates.")
    if old.get("rules_version") != new.get("rules_version"):
        raise ValueError("Rules changed. Regenerate both reports with the same rules.")
    if min(old["rows"], new["rows"]) <= 0:
        raise ValueError("Positive denominators required")

    def rate(report, key):
        count = (report["missing_counts"].get(key, 0)
                 + report.get("hidden_missing_counts", {}).get(key, 0))
        return 100 * count / report["rows"]

    keys = set()
    for report in (old, new):
        keys |= set(report["missing_counts"]) | set(report.get("hidden_missing_counts", {}))
    delta = {k: rate(new, k) - rate(old, k) for k in sorted(keys)}

    shifted, unseen = {}, {}
    before, after = old.get("distributions", {}), new.get("distributions", {})
    for k in sorted(set(before) & set(after)):
        score = psi(before[k], after[k])
        if score >= PSI_LIMIT:
            shifted[k] = round(score, 4)
        added = sorted(set(after[k]) - set(before[k]))
        if added:
            unseen[k] = added
    volume = 100 * (new["rows"] - old["rows"]) / old["rows"]
    return {"change_points": delta,
            "review": [k for k, v in delta.items() if v >= limit - 1e-10],
            "failed_change": new["failed_rows"] - old["failed_rows"],
            "shifted": shifted, "new_categories": unseen,
            "volume_change_pct": round(volume, 2),
            "volume_review": abs(volume) >= VOLUME_LIMIT}


def needs_review(result):
    return bool(result["review"] or result["failed_change"] > 0 or result["shifted"]
                or result["new_categories"] or result["volume_review"])


if __name__ == "__main__":
    from pathlib import Path
    result = compare(*(json.loads(Path(p).read_text()) for p in sys.argv[1:]))
    print(json.dumps(result, indent=2))
    sys.exit(2 if needs_review(result) else 0)
