"""Download real ACN-Data charging sessions when an API token is available.

The official API requires a registered token.  The token is read from the
ACN_DATA_TOKEN environment variable and is never written to the repository.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen


def api_datetime(value: str, *, end_of_day: bool = False) -> str:
    """Convert a CLI ISO date/timestamp to the API's RFC-1123 format."""
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    if end_of_day and len(value) == 10:
        parsed = parsed.replace(hour=23, minute=59, second=59)
    return format_datetime(parsed.astimezone(timezone.utc), usegmt=True)


def fetch(site: str, output: Path, start: str | None, end: str | None) -> None:
    token = os.environ.get("ACN_DATA_TOKEN")
    if not token:
        raise RuntimeError("Set ACN_DATA_TOKEN after registering at https://ev.caltech.edu/dataset.html")
    conditions = []
    if start:
        conditions.append(f'connectionTime>="{api_datetime(start)}"')
    if end:
        conditions.append(f'connectionTime<="{api_datetime(end, end_of_day=True)}"')
    query = {"pretty": "", "sort": "-connectionTime"}
    if conditions:
        query["where"] = " and ".join(conditions)
    url = f"https://ev.caltech.edu/api/v1/sessions/{site}/ts?{urlencode(query)}"
    encoded = base64.b64encode(f"{token}:".encode()).decode()
    headers = {"Authorization": f"Basic {encoded}"}
    sessions = []
    while url:
        request = Request(url, headers=headers)
        with urlopen(request, timeout=60) as response:
            payload = json.load(response)
        page = (
            payload.get("sessions", payload.get("_items", []))
            if isinstance(payload, dict)
            else payload
        )
        sessions.extend(page)
        next_link = payload.get("_links", {}).get("next", {}).get("href") if isinstance(payload, dict) else None
        url = urljoin("https://ev.caltech.edu/api/v1/", next_link) if next_link else None
    payload = {"site": site, "sessions": sessions}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2))
    print(f"Wrote ACN-Data response to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", default="caltech")
    parser.add_argument("--output", type=Path, default=Path("dataset/raw/acn_data/sessions.json"))
    parser.add_argument("--start")
    parser.add_argument("--end")
    args = parser.parse_args()
    fetch(args.site, args.output, args.start, args.end)
