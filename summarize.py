import json
import sys


STATUSES = ("queued", "submitting", "running", "succeeded", "failed", "needs_review")
BODY_LIMIT = 2_000_000


def summarize(page):
    if not isinstance(page, dict) or not isinstance(page.get("data"), list) or "next_cursor" not in page:
        raise ValueError("Expected one Giky task-list page with data and next_cursor.")
    cursor = page["next_cursor"]
    if cursor is not None and (not isinstance(cursor, str) or not cursor.strip()):
        raise ValueError("The page cursor has an unexpected type.")
    counts = dict.fromkeys(STATUSES, 0)
    for row in page["data"]:
        status = row.get("status") if isinstance(row, dict) else None
        if not isinstance(status, str) or status not in counts:
            raise ValueError("The page contains an unknown task status.")
        counts[status] += 1
    return {**counts, "more_pages": cursor is not None}


if __name__ == "__main__":
    try:
        raw = sys.stdin.buffer.read(BODY_LIMIT + 1)
        if len(raw) > BODY_LIMIT:
            raise ValueError("The saved task-list page exceeds 2 MB.")
        print(json.dumps(summarize(json.loads(raw)), separators=(",", ":")))
    except (TypeError, ValueError) as exc:
        print(f"Could not read saved task data: {exc}", file=sys.stderr)
        sys.exit(1)
