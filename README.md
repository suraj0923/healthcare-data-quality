# Healthcare CSV quality gate

[Interactive results](https://suraj0923.github.io/healthcare-data-quality/) · [Dashboard source](docs/index.html)

```mermaid
flowchart TD
    CSV --> Schema --> Rules --> Counts --> JSON
```

Should an incoming batch of hospital encounters proceed to analysis? This Python CLI separates blocking row errors from optional fields that warrant review.

## Run

Use Python 3.10+ and extract diabetic_data.csv from [UCI Diabetes 130-US Hospitals](https://doi.org/10.24432/C5230J). No packages required.

```sh
python3 -m unittest
python3 audit.py /path/to/diabetic_data.csv > report.json   # optional second argument: rules file
python3 report.py                                           # rebuilds docs/index.html
```

Each report has a status: **pass**, **warn** (nothing blocks, but review is needed) or **fail** (at least one row broke a blocking rule). Exit 0 means pass or warn, 1 means the input could not be processed, 2 means fail.

## Rules

Checks live in [rules.json](rules.json), so they can change without editing code.

- Reject empty files, malformed row widths and missing or duplicate headers.
- Block rows with missing or repeated keys, out-of-range whole numbers, categories outside the allowed list, or a readmission recorded after death.
- Warn when insulin fields disagree with the medication-change or diabetes-medication flags.
- Count coded unknowns (such as admission type 5, 6 or 8) and unrecorded lab tests separately from blanks and `?`. The source values are not altered.
- Flag fields unavailable in 20% or more of rows, and columns that never change.
- Count each failed row once even if several rules fail. Columns absent from a file are listed as skipped.

## Findings

On 101,766 rows, [the full report](report.json) shows **zero blocking failures but an overall warn**:

| Field | Unavailable | How it is recorded |
|---|---:|---|
| weight | 96.9% | `?` |
| max_glu_serum | 94.7% | `None` (test not recorded) |
| A1Cresult | 83.3% | `None` (test not recorded) |
| medical_specialty | 49.1% | `?` |
| payer_code | 39.6% | `?` |

The first version of this audit did not count the two lab fields as unavailable. `examide` and `citoglipton` hold a single value throughout. An unrecorded test is not necessarily an error: it may not have been ordered.

The audit streams rows and stores unique encounter IDs in memory. It does not establish clinical accuracy or correct source records. JSON contains aggregate counts and category names only.

## Batch regression check

Run `python3 trends.py previous.json current.json` on two reports from the same rules and columns. Exit 2 flags any of:

- unavailability up five percentage points or more
- more failed rows (sensitive to volume)
- a category distribution shift (PSI of 0.2 or more, a rule of thumb)
- a category not seen in the previous batch
- a row count change of 50% or more

Changed columns or rules stop the comparison, because a removed column must never look like an improvement.

## Verification and container

Run `python3 -m unittest` in the project environment. Build the aggregate dashboard with `docker build -t portfolio-demo .` and start it with `docker run --rm -p 127.0.0.1:8080:8080 portfolio-demo`. Open http://localhost:8080. The image serves a browser application and aggregate snapshots. Run `report.py` to refresh the data embedded in the main dashboard.

