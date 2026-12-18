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
python3 audit.py /path/to/diabetic_data.csv > report.json
```

Exit 0 means the batch passed, 1 means the input could not be processed, and 2 means at least one row failed. Run without redirection to inspect JSON in Terminal.

## Rules

- Reject empty files, malformed row widths and missing or duplicate headers.
- Flag missing encounter or patient keys, repeated encounter keys after the first occurrence, stays outside 1–14 whole days and outcomes outside NO, <30 and >30.
- Count each affected row once even if multiple rules fail. Count blanks and question marks separately by column in the missingness profile. Preserve literal None categories.

## Findings

[The full report](report.json) shows zero blocking failures in 101,766 rows. Weight was missing in 98,569 encounters, so using complete cases for a weight analysis would retain only 3,197 rows. Check how these records differ before drawing conclusions.

The audit streams rows and stores unique encounter IDs in memory. It does not establish clinical accuracy or correct source records. JSON contains aggregate counts only.

## Verification and container

Run `python3 -m unittest` in the project environment. Build the aggregate dashboard with `docker build -t portfolio-demo .` and start it with `docker run --rm -p 127.0.0.1:8080:8080 portfolio-demo`. Open http://localhost:8080. The image serves a browser application and aggregate snapshots. Regenerating analysis files does not automatically refresh the embedded data.

## Batch regression check

Run `python trends.py previous.json current.json` on two audit reports with the same schema. Exit 2 flags a missingness increase of five percentage points or more, or an increase in the number of failed rows. The latter is sensitive to volume. Inspect changes in source coverage before escalating.

### Detect schema changes before comparing batches

Reports now contain sorted column names. A removed optional column must never look like a drop to zero missing values. Regenerate both reports with the current audit tool before running trends.py. Malformed quoting, blank headers and padded headers stop processing. Only use non-sensitive column names.
