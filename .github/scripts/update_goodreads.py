#!/usr/bin/env python3
"""
Usage:
  update_goodreads.py <user_id> [--shelf currently-reading] [--max 10]
                      [--readme README.md] [--from-file widget.js]
"""
import argparse
import html
import re
import sys
import urllib.request

START = "<!-- GOODREADS-LIST:START -->"
END = "<!-- GOODREADS-LIST:END -->"


def fetch_widget(user_id: str, shelf: str, max_books: int) -> str:
    url = (
        f"https://www.goodreads.com/review/custom_widget/{user_id}"
        f"?shelf={shelf}&num_books={max_books}&sort=date_added&order=d"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (github-profile-readme; +https://github.com/)",
            "Accept": "*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Goodreads answered HTTP {resp.status} for {url}")
        return resp.read().decode("utf-8")


def widget_html(js: str) -> str:
    """The endpoint returns JavaScript: var widget_code = '<escaped html>'."""
    m = re.search(r"var widget_code = '(.*?)'\s*\n\s*var widget_div", js, re.S)
    if not m:
        raise RuntimeError(
            "Response is not a Goodreads widget (format changed or shelf is private). "
            f"First 300 chars: {js[:300]!r}"
        )
    s = m.group(1)
    for esc, ch in (('\\"', '"'), ("\\/", "/"), ("\\n", "\n"), ("\\'", "'"), ("\\\\", "\\")):
        s = s.replace(esc, ch)
    return s


def parse_books(markup: str) -> list[dict]:
    books = []
    for block in markup.split('class="gr_custom_each_container_"')[1:]:
        t = re.search(
            r'class="gr_custom_title_">\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S
        )
        a = re.search(r'class="gr_custom_author_">.*?<a[^>]*>(.*?)</a>', block, re.S)
        if not t:
            continue
        url = html.unescape(t.group(1)).split("?")[0]
        stars = len(re.findall(r"gr_flat_red_star_active", block))
        books.append(
            {
                "title": html.unescape(t.group(2)).strip(),
                "url": url,
                "author": html.unescape(a.group(1)).strip() if a else "",
                "my_rating": stars,
            }
        )
    return books


def render(books: list[dict]) -> str:
    lines = []
    for b in books:
        line = f"- \u200e[{b['title']}]({b['url']})"
        if b["author"]:
            line += f" by {b['author']}"
        lines.append(line)
    return "\n".join(lines) if lines else "_Nothing on the shelf right now._"


def update_readme(path: str, body: str) -> bool:
    with open(path, encoding="utf-8") as f:
        readme = f.read()
    if START not in readme or END not in readme:
        raise RuntimeError(f"{path} is missing {START} / {END}")
    head, rest = readme.split(START, 1)
    _, tail = rest.split(END, 1)
    new = f"{head}{START}\n{body}\n{END}{tail}"
    if new == readme:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    return True


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("user_id")
    p.add_argument("--shelf", default="currently-reading")
    p.add_argument("--max", type=int, default=10)
    p.add_argument("--readme", default="README.md")
    p.add_argument("--from-file", help="read widget JS from a file (for testing)")
    args = p.parse_args()

    if args.from_file:
        with open(args.from_file, encoding="utf-8") as f:
            js = f.read()
    else:
        js = fetch_widget(args.user_id, args.shelf, args.max)

    books = parse_books(widget_html(js))[: args.max]
    print(f"Found {len(books)} book(s) on '{args.shelf}':")
    for b in books:
        print(f"  - {b['title']} by {b['author']}")

    changed = update_readme(args.readme, render(books))
    print("README updated." if changed else "README already up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
