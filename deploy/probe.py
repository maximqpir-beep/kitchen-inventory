"""Независимая HTTP-проба для cron/мониторинга; код выхода 0 или 1."""

import argparse
import json
import ssl
import sys
import time
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument(
        "--ca-file", help="Доверенный CA, для локального TLS-теста"
    )
    args = parser.parse_args()
    started = time.monotonic()
    context = ssl.create_default_context(cafile=args.ca_file)
    try:
        with urlopen(args.url, timeout=5, context=context) as response:
            success = (
                response.status == 200
                and json.load(response).get("status") == "ok"
            )
    except Exception:
        success = False
    print(
        json.dumps(
            {
                "status": "ok" if success else "unavailable",
                "elapsed_ms": round((time.monotonic() - started) * 1000),
            },
            ensure_ascii=False,
        )
    )
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
