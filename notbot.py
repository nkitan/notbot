#!/usr/bin/env python3
"""notbot: a small, polite web-page fetcher.

Fetch one page at a time using only the Python standard library:
identify ourselves with a descriptive User-Agent, bound the request
timeout and response size, and refuse redirects to non-HTTP schemes.
There is no browser automation and no stealth/undetected behaviour.
"""

from __future__ import annotations

import argparse
import codecs
import http.client
import math
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

USER_AGENT = "notbot/0.1 (+https://github.com/nkitan/notbot)"
DEFAULT_TIMEOUT = 15.0
DEFAULT_MAX_BYTES = 10 * 1024 * 1024


class FetchError(Exception):
    """Raised when a response cannot be fetched or is not acceptable."""


class FetchResult(NamedTuple):
    status: int
    final_url: str
    body: bytes
    charset: str | None
    declared_charset: str | None


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Only follow redirects that stay on http/https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme not in ("http", "https"):
            fp.close()
            raise urllib.error.HTTPError(
                newurl,
                code,
                f"refusing redirect to unsupported scheme: {parsed.scheme or '(none)'}",
                headers,
                None,
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate_url(url: str) -> urllib.parse.ParseResult:
    """Validate an absolute http(s) URL and return its parsed form."""
    if not url or any(ch.isspace() or ord(ch) < 0x20 for ch in url):
        raise ValueError(f"invalid URL (contains whitespace or control characters): {url!r}")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"only absolute http/https URLs are supported: {url!r}")
    try:
        hostname = parsed.hostname
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"invalid URL {url!r}: {exc}") from exc
    if not hostname:
        raise ValueError(f"invalid URL (missing hostname): {url!r}")
    return parsed


def fetch(
    url: str,
    timeout: float,
    max_bytes: int = DEFAULT_MAX_BYTES,
    user_agent: str = USER_AGENT,
) -> FetchResult:
    """Fetch a URL, returning status, final URL, bounded body and charset."""
    validate_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    try:
        with opener.open(request, timeout=timeout) as response:
            status = response.status
            final_url = response.geturl()
            declared = response.headers.get_content_charset()
            body = response.read(max_bytes + 1)
            if len(body) > max_bytes:
                raise FetchError(
                    f"response from {final_url} exceeds --max-bytes ({max_bytes})"
                )
    except urllib.error.HTTPError:
        raise
    except FetchError:
        raise
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as exc:
        reason = getattr(exc, "reason", exc)
        raise FetchError(str(reason)) from exc

    charset = usable_charset(declared)
    return FetchResult(status, final_url, body, charset, declared)


def usable_charset(declared: str | None) -> str:
    """Return a decodable charset, falling back to utf-8."""
    if declared:
        try:
            codecs.lookup(declared)
            return declared
        except LookupError:
            pass
    return "utf-8"


def decode_body(body: bytes, charset: str) -> str:
    """Decode bytes using charset, replacing undecodable sequences."""
    return body.decode(charset, errors="replace")


def write_stdout(text: str) -> None:
    """Write UTF-8 text to stdout regardless of locale encoding."""
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))
        buffer.flush()
    else:
        sys.stdout.write(text)


def build_parser() -> argparse.ArgumentParser:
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
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help=f"network timeout in seconds (default: {DEFAULT_TIMEOUT:g})",
    )
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=DEFAULT_MAX_BYTES,
        metavar="BYTES",
        help=f"maximum response body size to accept (default: {DEFAULT_MAX_BYTES})",
    )
    parser.add_argument(
        "--user-agent",
        default=USER_AGENT,
        metavar="STRING",
        help="User-Agent header to send (default: %(default)s)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be a positive finite number")
    if args.max_bytes <= 0:
        parser.error("--max-bytes must be positive")
    if not args.user_agent.strip() or any(
        ch in args.user_agent for ch in ("\r", "\n")
    ):
        parser.error("--user-agent must be a non-empty single line")

    try:
        validate_url(args.url)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        result = fetch(
            args.url,
            args.timeout,
            max_bytes=args.max_bytes,
            user_agent=args.user_agent,
        )
    except urllib.error.HTTPError as exc:
        reason = exc.reason
        exc.close()
        print(f"notbot: HTTP {exc.code} {reason} for {args.url}", file=sys.stderr)
        return 1
    except FetchError as exc:
        print(f"notbot: failed to fetch {args.url}: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("notbot: interrupted", file=sys.stderr)
        return 130

    assert result.charset is not None
    text = decode_body(result.body, result.charset)
    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
        except OSError as exc:
            print(f"notbot: cannot write {args.output}: {exc}", file=sys.stderr)
            return 1
    else:
        try:
            write_stdout(text)
        except OSError as exc:
            print(f"notbot: failed to write to stdout: {exc}", file=sys.stderr)
            return 1

    charset_note = result.charset
    if result.declared_charset and result.declared_charset != result.charset:
        charset_note = f"{result.charset} (ignored unknown declared charset {result.declared_charset!r})"
    print(
        f"notbot: {result.status} {result.final_url} "
        f"({len(result.body)} bytes, charset={charset_note})",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
