#!/usr/bin/env python3
"""notbot: a small, polite web-page fetcher.

The repository previously contained no code, only its one-line
description ("a web driver for crawling web pages humanely"). This is
a minimal first implementation using only the Python standard
library: fetch a page politely (identifying User-Agent, bounded
timeout), print it, or save it to a file. There is no browser
automation and no stealth/undetected behaviour.
"""

import argparse
import sys
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "notbot/0.1 (+https://github.com/nkitan/notbot)"


def fetch(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        body = response.read()
        return response.status, response.geturl(), body, charset


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="notbot.py",
        description="Fetch a web page politely and print it (or save it "
        "with -o). Only http/https URLs are accepted.",
    )
    parser.add_argument("url", help="the http(s) URL to fetch")
    parser.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="write the page body to FILE instead of stdout",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        metavar="SECONDS",
        help="network timeout in seconds (default: 15)",
    )
    args = parser.parse_args(argv)

    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    parsed = urllib.parse.urlparse(args.url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        parser.error(f"only absolute http/https URLs are supported: {args.url!r}")

    try:
        status, final_url, body, charset = fetch(args.url, args.timeout)
    except urllib.error.HTTPError as exc:
        print(f"notbot: HTTP {exc.code} {exc.reason} for {args.url}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        print(f"notbot: failed to fetch {args.url}: {reason}", file=sys.stderr)
        return 1

    text = body.decode(charset, errors="replace")
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)
    print(
        f"notbot: {status} {final_url} ({len(body)} bytes, charset={charset})",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
