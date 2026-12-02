"""Verify the file changes in a weekly target data update pull request."""

import json
import os
import re
import subprocess
from datetime import date
from pathlib import Path


REQUIRED_FILES = (
    "auxiliary-data/daily-confirmed-case.csv",
    "auxiliary-data/daily-missing-symptom-by-report-date.csv",
    "auxiliary-data/weekly-reporting-delays-by-province.csv",
    "target-data/time-series.csv",
)
ARCHIVE_PATTERN = re.compile(
    r"auxiliary-data/archived-delay-data/weekly-reporting-delays-by-province-([^/]*)\.csv"
)
TITLE_PREFIX = "[weekly data update]"


def is_archive_date(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def changed_files(base_sha, head_sha):
    diff = subprocess.check_output([
        "git", "diff", "--name-status", "-z", "--find-renames",
        "--diff-filter=AM", f"{base_sha}...{head_sha}", "--",
    ])
    fields = os.fsdecode(diff).split("\0")[:-1]
    return dict(zip(fields[1::2], fields[::2], strict=True))


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    pull_request = event["pull_request"]
    changes = changed_files(pull_request["base"]["sha"], pull_request["head"]["sha"])
    archive_candidates = [
        match.group(1)
        for path, status in changes.items()
        if status == "A" and (match := ARCHIVE_PATTERN.fullmatch(path))
    ]
    if not (pull_request["title"].casefold().startswith(TITLE_PREFIX) or archive_candidates):
        print("Weekly data update validation does not apply to this pull request.")
        return 0

    missing = [path for path in REQUIRED_FILES if changes.get(path) != "M"]
    has_valid_archive = any(is_archive_date(value) for value in archive_candidates)
    for path in missing:
        print(f"::error::Missing modification to {path}")
    if not has_valid_archive:
        print(
            "::error::Expected at least one new "
            "auxiliary-data/archived-delay-data/weekly-reporting-delays-by-province-YYYY-MM-DD.csv "
            "with a valid calendar date."
        )
    if missing or not has_valid_archive:
        return 1

    print("All four required CSVs were modified and at least one dated archive was added.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
