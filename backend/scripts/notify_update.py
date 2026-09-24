#!/usr/bin/env python3
"""Send a Vision.AI update notification to subscribed phones. API must be running."""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request

DEFAULT_API = "http://127.0.0.1:8000/v1/push/broadcast"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ping subscribed devices about an app update.")
    parser.add_argument("--title", default="Vision.AI update")
    parser.add_argument("--body", required=True, help="Short message shown in the notification.")
    parser.add_argument("--url", default="/", help="Path opened when the notification is tapped.")
    parser.add_argument(
        "--api",
        default=os.environ.get("VISION_PUSH_API", DEFAULT_API),
        help="Broadcast endpoint (default 127.0.0.1 or VISION_PUSH_API).",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("MELANATED_PUSH_TOKEN", ""),
        help="MELANATED_PUSH_TOKEN when the API is not on localhost.",
    )
    args = parser.parse_args()
    payload = json.dumps({"title": args.title, "body": args.body, "url": args.url}).encode()
    headers = {"Content-Type": "application/json"}
    if args.token:
        headers["X-Push-Token"] = args.token
    req = urllib.request.Request(args.api, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            print(res.read().decode())
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"{exc.code} {exc.read().decode()}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"API not reachable at {args.api}: {exc}") from exc


if __name__ == "__main__":
    main()
