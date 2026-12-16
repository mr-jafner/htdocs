#!/usr/bin/env python3
"""Build jafner.com into _site/.

Sources:
  pages/*.html        hand-made pages, copied with <!--NAV--> and <!--FOOTER--> filled in
  content/*.md        Markdown pages rendered with templates/base.html
  content/recipes/    one Markdown file per recipe -> /recipes_folder/<name>
  content/*.yml       list pages (shareables, gifts)
  partials/           nav.html and footer.html
  static/             copied as-is to the site root (style.css, images, fonts)
  site.yml            aliases, link-check exceptions, affiliate id

Usage:  python build.py            build into _site/
        python build.py --strict   also fail on broken internal links (CI uses this)
"""
import html
import os
import re
import shutil
import sys
from pathlib import Path

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
SITE = yaml.safe_load((ROOT / "site.yml").read_text(encoding="utf-8")) or {}
NAV = (ROOT / "partials/nav.html").read_text(encoding="utf-8").strip()
FOOTER = (ROOT / "partials/footer.html").read_text(encoding="utf-8").strip()
BASE = (ROOT / "templates/base.html").read_text(encoding="utf-8")
HOME_HEADING = '<a href="/">jafner.com</a>'

md = MarkdownIt("commonmark", {"html": True}).enable("table")
written = []  # every file we produce, relative to OUT


# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(str(s or ""), quote=True)


def inline_md(s):
    """Markdown for a single line of text (links, bold, italics)."""
    return postprocess(md.renderInline(str(s or "")))


def postprocess(h):
    # "## Heading {#some-id}" -> <h2 id="some-id">Heading</h2>
    h = re.sub(r'<(h[1-6])>(.*?)\s*\{#([\w-]+)\}</\1>', r'<\1 id="\3">\2</\1>', h)
    # external links open in a new tab, like the old hand-written pages
    h = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', h)
    return h


def front_matter(text):
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        return yaml.safe_load(fm) or {}, body
    return {}, text


def fill(page):
    return page.replace("<!--NAV-->", NAV).replace("<!--FOOTER-->", FOOTER)


def layout(title, content, heading=None):
    return fill(BASE.replace("{{title}}", esc(title))
                    .replace("{{heading}}", heading or HOME_HEADING)
                    .replace("{{content}}", content))


def write(rel, text):
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    written.append(rel)
    for alias in SITE.get("aliases", {}).get(rel, []):
        write(alias, text)


# ---------------------------------------------------------------- page types
def build_pages():
    for p in sorted((ROOT / "pages").glob("*.html")):
        write(p.name, fill(p.read_text(encoding="utf-8")))


def build_markdown_pages():
    outputs = {"food.md": "recipes.html"}
    for p in sorted((ROOT / "content").glob("*.md")):
        meta, body = front_matter(p.read_text(encoding="utf-8"))
        rel = meta.get("output") or outputs.get(p.name) or p.stem + ".html"
        heading = esc(meta["heading"]) if meta.get("heading") else None
        write(rel, layout(meta.get("title", p.stem), postprocess(md.render(body)), heading))


def build_recipes():
    for p in sorted((ROOT / "content/recipes").glob("*.md")):
        meta, body = front_matter(p.read_text(encoding="utf-8"))
        title = meta.get("title", p.stem)
        parts = []
        about = ([f'<li><b>Source:</b> {inline_md(meta["source"])}</li>'] if meta.get("source") else [])
        about += [f"<li>{inline_md(x)}</li>" for x in meta.get("about") or []]
        if about:
            parts.append('<div id="about">\n<h2>About this recipe</h2>\n<ul>' + "".join(about) + "</ul>\n</div>")
        plan = [(k, meta.get(f)) for k, f in
                (("Prep Time", "prep"), ("Cook Time", "cook"), ("Servings", "servings"))]
        if any(v for _, v in plan):
            parts.append('<div id="planning">\n<h2>Planning</h2>\n' + "\n".join(
                f"<p><b>{k}:</b> {esc(v)}</p>" for k, v in plan if v) + "\n</div>")
        parts.append(postprocess(md.render(body)))
        if meta.get("nutrition"):
            parts.append('<div id="nutrition">\n<h2>Nutrition per serving</h2>\n<ul>' + "".join(
                f"<li><b>{esc(k.title())}:</b> {esc(v)}</li>" for k, v in meta["nutrition"].items())
                + "</ul>\n</div>")
        write(f"recipes_folder/{p.stem}", layout(title, "\n".join(parts), esc(title)))


def link_html(item, cls, aff):
    if item.get("isbn"):
        href, text = f"https://bookshop.org/a/{aff}/{item['isbn']}", "Bookshop.org"
    elif item.get("link"):
        href, text = item["link"], item.get("link_text", "Link")
    else:
        return ""
    return f'<a href="{esc(href)}" class="{cls}" target="_blank" rel="noopener">{esc(text)}</a>'


def build_shareables():
    data = yaml.safe_load((ROOT / "content/shareables.yml").read_text(encoding="utf-8"))
    aff = SITE.get("bookshop_affiliate_id", "")
    out = ['<section id="products" class="content-section">\n<h2>Products</h2>\n<div class="items-container">']
    for it in data.get("products", []):
        out.append(f'<article class="product-item">\n<h3 class="product-title">{esc(it["title"])}</h3>\n'
                   f'<p class="product-description">{inline_md(it.get("why"))}</p>\n'
                   f'{link_html(it, "product-link", aff)}\n</article>')
    out.append('</div>\n</section>\n<section id="books" class="content-section">\n<h2>Books</h2>')
    for cat in data.get("books", []):
        out.append(f'<section class="category-group">\n<h3>{esc(cat["category"])}:</h3>\n<div class="items-container">')
        for b in cat.get("books", []):
            bid = f' id="{esc(b["id"])}"' if b.get("id") else ""
            bonus = (f'\n<p class="book-bonus"><strong>Bonus:</strong> {inline_md(b["bonus"])}</p>'
                     if b.get("bonus") else "")
            out.append(f'<article{bid} class="book-item">\n<h4 class="book-title">{esc(b["title"])}</h4>\n'
                       f'<p class="book-author">by {esc(b.get("author"))}</p>\n'
                       f'<p class="book-description"><strong>Why to read this:</strong> {inline_md(b.get("why"))}</p>'
                       f'{bonus}\n{link_html(b, "book-link", aff)}\n</article>')
        out.append("</div>\n</section>")
    out.append('<hr>\n</section>\n<section id="podcasts" class="content-section">\n<h2>Podcasts</h2>\n<div class="items-container">')
    for it in data.get("podcasts", []):
        out.append(f'<article class="podcast-item">\n<h3 class="podcast-title">{esc(it["title"])}</h3>\n'
                   f'<p class="podcast-description"><strong>Why to listen:</strong> {inline_md(it.get("why"))}</p>\n'
                   f'{link_html(it, "podcast-link", aff)}\n</article>')
    out.append("</div>\n<hr>\n</section>")
    write("shareables.html", layout("Shareables", "\n".join(out)))


def build_gifts():
    data = yaml.safe_load((ROOT / "content/gifts.yml").read_text(encoding="utf-8"))
    out = [f'<section id="gifts" class="content-section">\n<h2>{esc(data.get("heading"))}</h2>\n'
           f'<p>{inline_md(data.get("intro"))}</p>']
    for g in data.get("gifts", []):
        out.append(f'<article class="gift-item">\n<h3 class="gift-title">{esc(g["title"])}</h3>\n'
                   f'<p class="gift-description">{inline_md(g.get("why"))}</p>\n'
                   f'<p>{link_html(g, "gift-link", "")}</p>\n</article>')
    out.append("</section>")
    write("gifts.html", layout("Gifts", "\n".join(out)))


def copy_static():
    for src in sorted((ROOT / "static").rglob("*")):
        if src.is_file():
            rel = src.relative_to(ROOT / "static").as_posix()
            (OUT / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, OUT / rel)
            written.append(rel)


# ---------------------------------------------------------------- checks
def check_links():
    """Return internal links that point at nothing we build."""
    external = tuple(p.strip("/") for p in SITE.get("external_paths", []))
    built = set(written)
    broken = []
    for rel in written:
        if rel.endswith(".css") or "." in rel.rsplit("/", 1)[-1] and not rel.endswith(".html"):
            continue
        text = (OUT / rel).read_text(encoding="utf-8", errors="ignore")
        for url in re.findall(r'(?:href|src)="([^"]+)"', text):
            if re.match(r"^(https?:|mailto:|tel:|#|data:|javascript:)", url):
                continue
            target = url.split("#")[0].split("?")[0]
            if not target:
                continue
            path = (target.lstrip("/") if target.startswith("/")
                    else os.path.normpath(os.path.join(os.path.dirname(rel), target)).replace("\\", "/"))
            if path in ("", "."):
                path = "index.html"
            if path.endswith("/"):
                path += "index.html"
            if path.startswith(external) or path in built or f"{path}/index.html" in built:
                continue
            broken.append(f"{rel}: {url}")
    return broken


def main():
    strict = "--strict" in sys.argv
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    build_pages()
    build_markdown_pages()
    build_recipes()
    build_shareables()
    build_gifts()
    copy_static()
    # The server pull script uses this list to know which files it owns.
    (OUT / ".site-manifest").write_text("\n".join(sorted(set(written))) + "\n", encoding="utf-8")
    broken = check_links()
    for b in broken:
        print("broken link:", b)
    print(f"built {len(set(written))} files into {OUT.name}/")
    if broken and strict:
        sys.exit(1)


if __name__ == "__main__":
    main()
