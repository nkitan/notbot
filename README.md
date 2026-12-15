# notbot

A small, polite web-page fetcher for crawling the web *humanely*:
stdlib-only Python, an identifying User-Agent, and a bounded timeout.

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
```

The page body goes to stdout (or the `-o` file); a one-line summary
(`status`, final URL after redirects, byte count, charset) goes to
stderr. Only absolute `http`/`https` URLs are accepted — anything
else is a usage error (exit 2), and network/HTTP failures exit 1
with a short message instead of a traceback.

## Roadmap

- Respect `robots.txt` and add a configurable delay between requests
  before fetching more than one page
- Optional browser (Selenium/WebDriver) backend

## License

MIT — see [LICENSE](LICENSE).
