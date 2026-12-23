# notbot

A small, polite web-page fetcher for crawling the web *humanely*:
stdlib-only Python, an identifying User-Agent, a bounded timeout, a
response-size cap, and redirects restricted to `http`/`https`.

> Status: the repository originally contained no code at all — only
> this README, a LICENSE and a generic Java `.gitignore` from the
> initial commit. `notbot.py` is a minimal first implementation of
> the one-line description ("a web driver for crawling web pages
> humanely"). It is **not** a browser driver and has no
> stealth/"undetected" behaviour; it fetches one page per invocation.

## Usage

Requires Python 3.8+; no third-party dependencies.

```bash
python3 notbot.py --help
python3 notbot.py https://example.com/
python3 notbot.py -o page.html https://example.com/
python3 notbot.py --timeout 5 https://example.com/
python3 notbot.py --max-bytes 2000000 https://example.com/
```

Options:

- `-o`, `--output FILE` — write the decoded page body to `FILE` instead of stdout.
- `--timeout SECONDS` — positive, finite network timeout (default: 15).
- `--max-bytes BYTES` — reject responses larger than this many bytes
  (default: 10 MiB).
- `--user-agent STRING` — override the identifying User-Agent header.

The page body goes to stdout (or the `-o` file); a one-line summary
(`status`, final URL after redirects, byte count, charset) goes to
stderr. Only absolute `http`/`https` URLs are accepted — anything
else is a usage error (exit 2), and network/HTTP failures exit 1
with a short message instead of a traceback. Unknown declared charsets
fall back to UTF-8 with a note in the summary.

## Development

```bash
python3 -m unittest discover -s tests -v
```

## Roadmap

- Respect `robots.txt` and add a configurable delay between requests
  before fetching more than one page
- Optional browser (Selenium/WebDriver) backend

## License

MIT — see [LICENSE](LICENSE).
