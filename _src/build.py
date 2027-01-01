#!/usr/bin/env python3
"""Build the localized site from _src/ into the repository root.

    python3 _src/build.py

English is written at the site root (/, /about/, ...) and every other
language under its own folder (/ja/, /ja/about/, ...). Each page gets its
<html lang>, hreflang links to every translation, and a language switcher
in the footer. Also writes sitemap.xml (every page) and robots.txt, and puts
the site's name on the English home page as structured data for Google.

Sources, one folder per language:
  _src/layout.html          the skeleton shared by every page
  _src/<lang>/strings.json  language name and the nav/footer labels
  _src/<lang>/<page>.html   a "title:" line and a "description:" line, a
                            "---" line, then the contents of <main>,
                            unindented. All values are written as HTML.

GitHub Pages runs Jekyll, which skips folders starting with "_", so _src/
is never published. Uses only the standard library.
"""

import hashlib
import json
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
SITE = "https://closedform.app"

# (BCP 47 code, output folder), in switcher order. English lives at the root
# and is the fallback (x-default) for search engines.
LANGUAGES = [
    ("en", ""),
    ("de", "de"),
    ("es", "es"),
    ("fr", "fr"),
    ("ja", "ja"),
    ("ko", "ko"),
    ("zh-Hans", "zh-hans"),
    ("zh-Hant", "zh-hant"),
]

PAGES = ["home", "about", "support", "privacy", "figure-snac", "nomogram"]
NAV = ["about", "support", "privacy"]
FOOTER = ["about", "privacy", "support"]

# Tells Google what to call the site in results. Only the root home page counts.
SITE_NAME = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    "name": "Closed Form",
    "alternateName": ["Closed Form LLC", "closedform.app"],
    "url": f"{SITE}/",
}


def url(folder, page):
    """Site-relative URL of a page, e.g. url("ja", "about") -> "/ja/about/"."""
    parts = [p for p in (folder, "" if page == "home" else page) if p]
    return "/" + "".join(p + "/" for p in parts)


def read_page(file):
    """Return (comment before <html>, {title, description}, indented <main> body)."""
    text = file.read_text(encoding="utf-8")
    comment = ""
    if text.startswith("<!--"):
        end = text.index("-->\n") + len("-->\n")
        comment, text = text[:end], text[end:]
    head, sep, body = text.partition("\n---\n")
    if not sep:
        raise SystemExit(f"{file}: missing the '---' line after title and description")
    meta = dict(line.split(": ", 1) for line in head.splitlines())
    main = "\n".join("      " + line if line else "" for line in body.rstrip("\n").split("\n"))
    return comment, meta, main


def build():
    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    strings = {code: json.loads((SRC / code / "strings.json").read_text(encoding="utf-8"))
               for code, _ in LANGUAGES}
    default_folder = LANGUAGES[0][1]
    # Changes with the stylesheet, so browsers never pair a new page with an old one.
    css = hashlib.sha256((ROOT / "style.css").read_bytes()).hexdigest()[:8]
    written = 0

    for code, folder in LANGUAGES:
        s = strings[code]
        for page in PAGES:
            comment, meta, main = read_page(SRC / code / f"{page}.html")

            nav = "\n".join(
                f'        <a href="{url(folder, p)}"'
                + (' aria-current="page"' if p == page else "")
                + f'>{s["nav"][p]}</a>'
                for p in NAV)
            footer = "© Closed Form LLC · " + " · ".join(
                f'<a href="{url(folder, p)}">{s["nav"][p]}</a>' for p in FOOTER)

            alternates = languages = ""
            if len(LANGUAGES) > 1:
                alternates = "".join(
                    f'  <link rel="alternate" hreflang="{c}" href="{SITE}{url(f, page)}">\n'
                    for c, f in LANGUAGES)
                alternates += (f'  <link rel="alternate" hreflang="x-default" '
                               f'href="{SITE}{url(default_folder, page)}">\n')
                links = "".join(
                    f'        <a href="{url(f, page)}" lang="{c}" hreflang="{c}"'
                    + (' aria-current="page"' if c == code else "")
                    + f'>{strings[c]["name"]}</a>\n'
                    for c, f in LANGUAGES)
                languages = (f'      <nav class="languages" aria-label="{s["language"]}">\n'
                             f'{links}      </nav>\n')

            structured = ""
            if page == "home" and folder == default_folder:
                structured = (f'  <script type="application/ld+json">\n'
                              f'{json.dumps(SITE_NAME, indent=2)}\n  </script>\n')

            values = {
                "comment": comment, "lang": code, "css": css,
                "title": meta["title"], "description": meta["description"],
                "alternates": alternates, "structured": structured, "home": url(folder, "home"), "nav": nav,
                "main": main, "footer": footer, "languages": languages,
            }
            html = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], layout)

            out = ROOT / url(folder, page).lstrip("/") / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(html.encode("utf-8"))
            written += 1

    locations = "".join(f"  <url><loc>{SITE}{url(folder, page)}</loc></url>\n"
                        for _, folder in LANGUAGES for page in PAGES)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{locations}</urlset>\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")

    print(f"Wrote {written} pages in {len(LANGUAGES)} languages.")


if __name__ == "__main__":
    build()
