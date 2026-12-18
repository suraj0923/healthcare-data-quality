"""Compare aggregate batch reports without reading individual encounters."""
import json
import sys


def compare(old, new, limit=5):
    if old.get("schema") != new.get("schema"):
        raise ValueError("Schema changed. Reconcile columns before comparing rates.")
    if min(old["rows"], new["rows"]) <= 0:
        raise ValueError("Positive denominators required")
    keys = set(old["missing_counts"]) | set(new["missing_counts"])
    def rate(report, key):
        return 100 * report["missing_counts"].get(key, 0) / report["rows"]
    delta = {k: rate(new,k)-rate(old,k) for k in sorted(keys)}
    return {"change_points": delta, "review": [k for k,v in delta.items() if v >= limit - 1e-10],
            "failed_change": new["failed_rows"]-old["failed_rows"]}


if __name__ == "__main__":
    from pathlib import Path
    result = compare(*(json.loads(Path(p).read_text()) for p in sys.argv[1:]))
    print(json.dumps(result, indent=2))
    sys.exit(2 if result["review"] or result["failed_change"] > 0 else 0)
