#!/usr/bin/env python3
"""Convert a Google Doc into a Jekyll blog post (Markdown) for this site.

Usage:
    uv run --project _tools _tools/gdoc_to_post.py "<google doc url>" [--publish] [--date YYYY-MM-DD]

What it does:
  * Downloads the doc via Google's "HTML (zipped)" export. The doc must be
    shared as "Anyone with the link can view".  (Or pass --zip with an export
    you downloaded yourself via File > Download > Web Page (.html, zipped).)
  * Converts it to Markdown: headings, bold/italic/strike, monospace (inline
    code and code blocks), links, nested lists, tables, footnotes, images.
  * Saves images to assets/img/posts/<date>-image<N>.<ext> and references them
    as  ![image]({{ "/assets/img/posts/<date>-image<N>.png" | relative_url }})
  * Writes _posts/<date>-<slug>.md with front matter, and inserts <!--more-->
    after the first paragraph (the site's excerpt separator).
    By default the post is an unlisted draft: front matter has `draft: true`
    (hidden from the home page, all-posts page and feeds) and `sitemap: false`,
    and the page gets a noindex meta tag.  It is reachable by direct URL only.
    Pass --publish to leave those flags out.  To publish a draft later, delete
    the `draft: true` and `sitemap: false` lines from its front matter.
  * Keeps images at full original quality: the originals are taken from the
    DOCX export (Google's HTML export downscales big images) and are copied
    byte-for-byte, unless the doc crops them (or you pass --max-width).
    Uses image alt text from the doc when there is any.
  * Writes nothing if any target file already exists (unless --force).

The first non-empty paragraph of the doc is used as the post title (and removed
from the body) unless you pass --title.

Needs Pillow (declared in pyproject.toml) for cropping/resizing images; without
it, images are copied as-is.  Tests:  cd _tools && uv run python -m unittest discover -s tests
"""

import argparse
import datetime as dt
import html
import io
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

try:
    from PIL import Image  # optional
except ImportError:  # pragma: no cover
    Image = None

IMG_URL_PATH = "/assets/img/posts"
MONO_RE = re.compile(r"courier|consolas|mono|menlo|monaco|source code", re.I)


# --------------------------------------------------------------------------- #
# Download
# --------------------------------------------------------------------------- #
def doc_id_from_url(url):
    m = re.search(r"/d/([A-Za-z0-9_-]+)", url) or re.search(r"[?&]id=([A-Za-z0-9_-]+)", url)
    if not m:
        sys.exit("Could not find a document ID in that URL.")
    return m.group(1)


def fetch_export(doc_id, fmt):
    req = urllib.request.Request(f"https://docs.google.com/document/d/{doc_id}/export?format={fmt}",
                                 headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=60).read()


def download_zip(url):
    try:
        data = fetch_export(doc_id_from_url(url), "zip")
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Download failed: {e}\nIs the doc shared as 'Anyone with the link'?")
    if not zipfile.is_zipfile(io.BytesIO(data)):
        sys.exit("Google did not return a zip file. Is the doc shared as "
                 "'Anyone with the link can view'?  (Or use --zip with a manual export.)")
    return data


def download_docx(url):
    """The DOCX export holds the original, full-resolution images (the HTML export
    rescales large ones).  Returns None, with a warning, if it can't be fetched."""
    try:
        data = fetch_export(doc_id_from_url(url), "docx")
        if zipfile.is_zipfile(io.BytesIO(data)):
            return data
    except Exception:  # noqa: BLE001
        pass
    print("warning: could not download the DOCX export; using the HTML export's images, "
          "which Google may have downscaled.", file=sys.stderr)
    return None


MEDIA_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff"}


def read_docx_media(docx_bytes):
    """{name: bytes} for the raster images stored in a .docx."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as z:
        for n in z.namelist():
            if n.startswith("word/media/") and PurePosixPath(n).suffix.lower() in MEDIA_EXT:
                out[n] = z.read(n)
    return out


# --------------------------------------------------------------------------- #
# CSS class -> inline formatting
# --------------------------------------------------------------------------- #
def parse_css(doc):
    fmt = {}
    for style in re.findall(r"<style.*?</style>", doc, flags=re.S):
        style = re.sub(r"@import[^;]*;", "", style)
        for names, body in re.findall(r"((?:\.[\w-]+)+)\s*\{([^}]*)\}", style):
            props = dict(
                (k.strip().lower(), v.strip())
                for k, _, v in (p.partition(":") for p in body.split(";")) if k.strip()
            )
            f = set()
            if re.fullmatch(r"700|800|900|bold", props.get("font-weight", "")):
                f.add("bold")
            if props.get("font-style") == "italic":
                f.add("italic")
            if "line-through" in props.get("text-decoration", ""):
                f.add("strike")
            if MONO_RE.search(props.get("font-family", "")):
                f.add("code")
            for cls in re.findall(r"\.([\w-]+)", names):
                fmt.setdefault(cls, set()).update(f)
    return fmt


def parse_align(doc):
    """{css class: 'center' | 'right'} for paragraph styles with that text-align."""
    out = {}
    for style in re.findall(r"<style.*?</style>", doc, flags=re.S):
        style = re.sub(r"@import[^;]*;", "", style)
        for names, body in re.findall(r"((?:\.[\w-]+)+)\s*\{([^}]*)\}", style):
            m = re.search(r"(?<![\w-])text-align:\s*(center|right)", body)
            if m:
                for cls in re.findall(r"\.([\w-]+)", names):
                    out[cls] = m.group(1)
    return out


def px(style, prop):
    m = re.search(rf"(?<![\w-]){prop}:\s*(-?[\d.]+)px", style or "")
    return float(m.group(1)) if m else None


# --------------------------------------------------------------------------- #
# HTML -> blocks
# --------------------------------------------------------------------------- #
class Run:
    __slots__ = ("kind", "text", "fmt", "href", "extra")

    def __init__(self, kind, text="", fmt=(), href=None, extra=None):
        self.kind, self.text, self.fmt, self.href, self.extra = kind, text, frozenset(fmt), href, extra


class Block:
    def __init__(self, kind, list_ctx=None):
        self.kind = kind          # p, h1..h6, hr, table
        self.runs = []
        self.list_ctx = list_ctx  # (depth, marker, continuation)
        self.footnote = None      # footnote number if this is a footnote definition
        self.mono_hint = False    # contains a monospace span (even an empty one: a blank code line)
        self.align = None         # "center" / "right" when the paragraph is aligned
        self.from_li = False      # block opened by an <li> (Google puts text directly in <li>)
        self.rows = []            # tables


class Converter(HTMLParser):
    def __init__(self, css, align=None):
        super().__init__(convert_charrefs=True)
        self.css = css
        self.align = align or {}
        self.blocks = []
        self.footnotes = {}
        self.cur = None
        self.span_stack = []      # list of (tag, fmt set)
        self.href = None
        self.skip_anchor = None   # swallow text of footnote anchors
        self.lists = []           # [ordered, counter]
        self.li = None            # (depth, marker, [first_para_done])
        self.table = None         # rows list while in a table
        self.cell = None
        self.wrap = None          # (w, h) of the crop wrapper around an image
        self.in_body = False
        self.in_style = False

    # -- helpers ---------------------------------------------------------- #
    def fmt_now(self):
        f = set()
        for _, s in self.span_stack:
            f |= s
        return f

    def add_run(self, run):
        if self.cell is not None:
            self.cell.append(run)
        elif self.cur is not None:
            self.cur.runs.append(run)

    def open_block(self, kind, from_li=False):
        b = Block(kind)
        b.from_li = from_li
        if self.li and self.cell is None:
            depth, marker, state = self.li
            if not state["used"]:
                b.list_ctx = (depth, marker, False)
                state["used"] = True
            else:
                b.list_ctx = (depth, marker, True)
        self.cur = b

    def close_block(self):
        b, self.cur = self.cur, None
        if b is None:
            return
        if self.cell is not None:
            return
        if b.footnote is not None:
            self.footnotes[b.footnote] = b
        else:
            self.blocks.append(b)

    # -- parser callbacks ------------------------------------------------- #
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "style":
            self.in_style = True
        if tag == "body":
            self.in_body = True
        if not self.in_body:
            return
        cls = a.get("class", "")
        classes = cls.split()

        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6"):
            if self.cell is not None:
                return
            if self.cur is not None and self.cur.from_li:   # <li><p>..</p></li>
                if tag != "p":
                    self.cur.kind = tag
                return
            self.open_block(tag)
            self.cur.align = next((self.align[c] for c in reversed(classes) if c in self.align), None)
            if "title" in classes:
                self.cur.kind = "title"
            elif "subtitle" in classes:
                self.cur.kind = "subtitle"
        elif tag in ("ul", "ol"):
            # Google encodes the nesting level in a class like "lst-kix_abc123-1" and
            # emits each level as a sibling list; "start" carries numbering across splits.
            m = re.search(r"lst-kix_[\w]+-(\d+)", cls)
            start = a.get("start", "")
            self.lists.append([tag == "ol",
                               int(start) - 1 if start.isdigit() else 0,
                               int(m.group(1)) + 1 if m else None])
        elif tag == "li":
            if self.cur is not None and self.cur.from_li:   # DOM-nested list inside an item
                self.close_block()
            if self.lists:
                self.lists[-1][1] += 1
                ordered, n, level = self.lists[-1]
            else:
                ordered, n, level = False, 1, None
            self.li = (level or len(self.lists) or 1, f"{n}." if ordered else "-", {"used": False})
            if self.cell is None:
                self.open_block("p", from_li=True)
        elif tag == "hr":
            self.blocks.append(Block("hr"))
        elif tag == "br":
            self.add_run(Run("text", "\n", self.fmt_now()))
        elif tag in ("span", "sup", "sub"):
            f = set()
            for c in classes:
                f |= self.css.get(c, set())
            if tag == "sup":
                f.add("sup")
            elif tag == "sub":
                f.add("sub")
            self.span_stack.append((tag, f))
            if "code" in f and self.cur is not None:
                self.cur.mono_hint = True
            st = a.get("style", "")
            if "overflow: hidden" in st and px(st, "width") and px(st, "height"):
                self.wrap = (px(st, "width"), px(st, "height"))
        elif tag == "a":
            href = a.get("href", "")
            if re.fullmatch(r"#ftnt_ref\d+", href):          # footnote definition marker
                if self.cur is not None:
                    self.cur.footnote = int(href[len("#ftnt_ref"):])
                self.skip_anchor = True
            elif re.fullmatch(r"#ftnt\d+", href):            # footnote reference
                self.add_run(Run("fnref", extra=int(href[len("#ftnt"):])))
                self.skip_anchor = True
            else:
                self.href = unwrap_google_url(href) if href else None
        elif tag == "img":
            src = a.get("src", "")
            st = a.get("style", "")
            self.add_run(Run("img", extra={
                "src": src, "wrap": self.wrap,
                "w": px(st, "width"), "h": px(st, "height"),
                "ml": px(st, "margin-left") or 0.0, "mt": px(st, "margin-top") or 0.0,
                "alt": a.get("alt", ""),
            }))
            self.wrap = None
        elif tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.table.append([])
        elif tag in ("td", "th") and self.table is not None:
            self.cell = []

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if not self.in_body:
            return
        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6"):
            if self.cell is not None:
                self.cell.append(Run("text", " "))
            elif self.cur is not None and self.cur.from_li:
                pass  # closed by </li>
            else:
                self.close_block()
        elif tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            if self.cur is not None and self.cur.from_li:
                self.close_block()
            self.li = None
        elif tag == "li":
            if self.cur is not None and self.cur.from_li:
                self.close_block()
            self.li = None
        elif tag in ("span", "sup", "sub"):
            if self.span_stack:
                self.span_stack.pop()
        elif tag == "a":
            self.href = None
            self.skip_anchor = None
        elif tag in ("td", "th") and self.cell is not None:
            self.table[-1].append(self.cell)
            self.cell = None
        elif tag == "table" and self.table is not None:
            b = Block("table")
            b.rows = self.table
            self.table = None
            self.blocks.append(b)

    def handle_data(self, data):
        if not self.in_body or self.in_style or self.skip_anchor:
            return
        if self.cur is None and self.cell is None:
            return
        data = data.replace("\xa0", " ").replace("\u200b", "")
        if data:
            self.add_run(Run("text", data, self.fmt_now(), self.href))
            self.wrap = None if data.strip() else self.wrap


def unwrap_google_url(href):
    p = urllib.parse.urlparse(href)
    if p.netloc.endswith("google.com") and p.path == "/url":
        q = urllib.parse.parse_qs(p.query).get("q")
        if q:
            return q[0]
    return href


# --------------------------------------------------------------------------- #
# Rendering runs -> Markdown
# --------------------------------------------------------------------------- #
def escape_md(s):
    s = s.replace("\\", "\\\\")
    s = re.sub(r"([*_`])", r"\\\1", s)
    s = s.replace("<", "&lt;")
    s = re.sub(r"\{(?=[{%])", "&#123;", s)  # keep Liquid out of the text
    return s


URL_RE = re.compile(r"https?://[^\s<>]*[^\s<>.,;:!?)\]'\"]")


def escape_with_autolinks(s):
    """Escape text, turning bare URLs into <autolinks> (kramdown doesn't linkify)."""
    out, pos = [], 0
    for m in URL_RE.finditer(s):
        out.append(escape_md(s[pos:m.start()]))
        out.append(f"<{m.group(0)}>")
        pos = m.end()
    out.append(escape_md(s[pos:]))
    return "".join(out)


def plain_text(runs):
    """Runs -> one line of plain text (for tooltips)."""
    return re.sub(r"\s+", " ", "".join(r.text for r in runs if r.kind == "text")).strip()


def attr_escape(s):
    s = html.escape(s, quote=True)
    return re.sub(r"\{(?=[{%])", "&#123;", s)  # keep Liquid out of attributes too


def footnote_ref_html(extra):
    """Same markup kramdown generates for [^n], plus a title= so hovering shows the note.
    (Markdown footnotes can't carry attributes, so we write the HTML ourselves.)"""
    n, title = extra
    t = f' title="{attr_escape(title)}"' if title else ""
    return (f'<sup id="fnref:{n}"><a href="#fn:{n}" class="footnote" rel="footnote" '
            f'role="doc-noteref"{t}>{n}</a></sup>')


def annotate_footnote_refs(blocks, footnotes):
    """Attach (number, tooltip text) to every footnote reference run."""
    titles = {n: plain_text(b.runs) for n, b in footnotes.items()}

    def walk(runs):
        for r in runs:
            if r.kind == "fnref":
                r.extra = (r.extra, titles.get(r.extra, ""))

    for b in list(blocks) + list(footnotes.values()):
        walk(b.runs)
        for row in b.rows:
            for cell in row:
                walk(cell)


def merge_runs(runs):
    out = []
    for r in runs:
        if (out and r.kind == "text" and out[-1].kind == "text"
                and out[-1].fmt == r.fmt and out[-1].href == r.href):
            out[-1] = Run("text", out[-1].text + r.text, r.fmt, r.href)
        else:
            out.append(r)
    return out


def render_text_run(r):
    text = r.text
    if "\n" in text and not text.strip():
        return "  \n"
    m = re.fullmatch(r"(\s*)(.*?)(\s*)", text, flags=re.S)
    lead, core, trail = m.groups()
    if not core:
        return " " if text else ""
    if "code" in r.fmt:
        fence = "``" if "`" in core else "`"
        core = f"{fence}{core}{fence}"
    else:
        if r.href and core == r.href:
            return f"{' ' if lead else ''}<{core}>{' ' if trail else ''}"
        core = escape_with_autolinks(core) if not r.href else escape_md(core)
        if "sup" in r.fmt:
            core = f"<sup>{core}</sup>"
        if "sub" in r.fmt:
            core = f"<sub>{core}</sub>"
        if "strike" in r.fmt:
            core = f"~~{core}~~"
        if "italic" in r.fmt:
            core = f"*{core}*"
        if "bold" in r.fmt:
            core = f"**{core}**"
    if r.href:
        core = f"[{core}]({r.href})"
    return f"{' ' if lead else ''}{core}{' ' if trail else ''}"


def render_runs(runs, images, strip_bold=False):
    parts = []
    for r in merge_runs(runs):
        if r.kind == "text":
            if strip_bold:
                r = Run("text", r.text, r.fmt - {"bold"}, r.href)
            parts.append(render_text_run(r))
        elif r.kind == "fnref":
            parts.append(footnote_ref_html(r.extra))
        elif r.kind == "img":
            parts.append("\n\n" + images.reference(r.extra) + "\n\n")
    s = re.sub(r"\n{3,}", "\n\n", "".join(parts))
    s = re.sub(r"(?<=\S) {2,}(?=\S)", " ", s)  # google docs "&nbsp; " double spaces
    return s.strip()


def escape_block_start(s):
    return re.sub(r"^(#{1,6}\s|[-+>]\s|\d+[.)]\s)", lambda m: "\\" + m.group(1), s)


# --------------------------------------------------------------------------- #
# Images
# --------------------------------------------------------------------------- #
class Images:
    """Maps (source image, crop) -> output file.  Files are staged in `pending`
    and only written by the caller once every target has been checked.

    Quality: images are never re-encoded, resized or optimized unless a crop (from the
    doc) or --max-width requires it.  When the DOCX export is available, its original
    full-resolution image replaces the HTML export's (possibly downscaled) copy."""

    def __init__(self, zf, root, date, out_dir, max_width=0, originals=None, crop=True):
        self.zf, self.root, self.date = zf, root, date
        self.out_dir, self.max_width, self.crop = out_dir, max_width, crop
        self.originals = originals or {}
        self.variants = {}   # (src, crop box) -> filename
        # Numbers of every image in the export are reserved, so an extra crop
        # variant never takes the number of an image that appears later.
        self.reserved = {int(m.group(1)) for n in zf.namelist()
                         if (m := re.search(r"image(\d+)\.", n))}
        self.used_numbers = set()
        self.pending = []    # (dest Path, bytes)
        self.crop_skipped = False
        self._source = {}    # src -> bytes actually used
        self._sigs = None

    # -- finding the original ---------------------------------------------- #
    @staticmethod
    def signature(im):
        """Tiny RGB thumbnail (alpha flattened onto white), for matching."""
        rgba = im.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        small = Image.alpha_composite(bg, rgba).convert("RGB").resize((32, 32), Image.Resampling.BILINEAR)
        return list(small.tobytes()), im.width / im.height

    def best_source(self, src, data):
        """The full-resolution original of an HTML-export image, if the DOCX has one."""
        if src in self._source:
            return self._source[src]
        best = data
        if Image is not None and self.originals:
            if self._sigs is None:
                self._sigs = []
                for name, raw in self.originals.items():
                    try:
                        with Image.open(io.BytesIO(raw)) as im:
                            self._sigs.append((name, raw, im.size, *self.signature(im)))
                    except Exception:  # noqa: BLE001
                        pass
            with Image.open(io.BytesIO(data)) as im:
                size = im.size
                sig, ratio = self.signature(im)
            scored = []
            for name, raw, osize, osig, oratio in self._sigs:
                if abs(oratio - ratio) / ratio > 0.02:
                    continue
                diff = sum(abs(x - y) for x, y in zip(sig, osig)) / len(sig)
                scored.append((diff, name, raw, osize))
            if scored:
                diff, name, raw, osize = min(scored, key=lambda t: t[0])
                if diff < 8 and osize[0] * osize[1] >= size[0] * size[1]:
                    best = raw
                elif diff >= 8:
                    print(f"warning: no confident match in the DOCX for {src}; "
                          "using the HTML export's copy.", file=sys.stderr)
        self._source[src] = best
        return best

    # -- cropping ---------------------------------------------------------- #
    def crop_box(self, info, natural):
        wrap, W, H = info["wrap"], info["w"], info["h"]
        if not self.crop or not (wrap and W and H):
            return None
        left, top = -info["ml"], -info["mt"]
        if abs(left) < 1 and abs(top) < 1 and abs(wrap[0] - W) < 1.5 and abs(wrap[1] - H) < 1.5:
            return None
        sx, sy = natural[0] / W, natural[1] / H
        box = (round(left * sx), round(top * sy),
               round(min(left + wrap[0], W) * sx), round(min(top + wrap[1], H) * sy))
        return box if box != (0, 0, natural[0], natural[1]) else None

    def process(self, data, box):
        """Returns `data` untouched unless it must be cropped or downsized."""
        if Image is None or (not box and not self.max_width):
            return data
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format or "PNG"
            out = im.crop(box) if box else im
            if self.max_width and out.width > self.max_width:
                height = max(1, round(out.height * self.max_width / out.width))
                out = out.resize((self.max_width, height), Image.Resampling.LANCZOS)
            elif not box:
                return data
            kwargs = {"icc_profile": im.info.get("icc_profile")}
            if fmt == "JPEG":
                kwargs.update(quality=95, subsampling=0)
            buf = io.BytesIO()
            out.save(buf, format=fmt, **kwargs)
        return buf.getvalue()

    def reference(self, info):
        src = info["src"]
        name = str(PurePosixPath(self.root, src))
        try:
            data = self.zf.read(name)
        except KeyError:
            print(f"warning: image {src} not found in export", file=sys.stderr)
            return ""
        ext = PurePosixPath(src).suffix.lower() or ".png"
        num = int(re.search(r"(\d+)", PurePosixPath(src).stem).group(1))

        data = self.best_source(src, data)
        box = None
        if Image is not None:
            with Image.open(io.BytesIO(data)) as im:
                box = self.crop_box(info, im.size)
        elif info["wrap"] and (info["ml"] or info["mt"]):
            self.crop_skipped = True

        key = (src, box)
        if key not in self.variants:
            if any(k[0] == src for k in self.variants):   # a different crop of the same image
                num = max(self.used_numbers | self.reserved) + 1
            self.used_numbers.add(num)
            fname = f"{self.date}-image{num}{ext}"
            self.variants[key] = fname
            self.pending.append((self.out_dir / fname, self.process(data, box)))
        url = f"{IMG_URL_PATH}/{self.variants[key]}"
        alt = re.sub(r"\s+", " ", info.get("alt") or "").strip() or "image"
        alt = re.sub(r"([\\\[\]])", r"\\\1", alt).replace("{", "&#123;")
        return f'![{alt}]({{{{ "{url}" | relative_url }}}})'


# --------------------------------------------------------------------------- #
# Blocks -> Markdown document
# --------------------------------------------------------------------------- #
def is_code_block(b):
    runs = [r for r in b.runs if not (r.kind == "text" and not r.text.strip())]
    return bool(runs) and all(r.kind == "text" and "code" in r.fmt and not r.href for r in runs)


def with_align(text, align):
    """Centre / right-align via a kramdown block IAL after each paragraph of `text`
    (a single block can hold several, e.g. an image followed by text)."""
    if not align:
        return text
    ial = f'{{: style="text-align: {align}"}}'
    return "\n\n".join(chunk + "\n" + ial for chunk in text.split("\n\n"))


def blocks_to_markdown(blocks, footnotes, images, heading_offset=0):
    """Returns (list of (kind, text)) where kind is p/list/code/h/etc."""
    out = []
    while blocks and blocks[-1].kind == "hr":   # Google's page-break rule before footnotes
        blocks = blocks[:-1]
    for b in blocks:
        if b.kind == "hr":
            out.append(("hr", "---"))
        elif b.kind == "table":
            rows = [[render_runs(c, images, strip_bold=(i == 0)).replace("|", "\\|") for c in row]
                    for i, row in enumerate(b.rows)]
            rows = [r for r in rows if any(r)]
            if not rows:
                continue
            width = max(len(r) for r in rows)
            rows = [r + [""] * (width - len(r)) for r in rows]
            lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
            lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
            out.append(("table", "\n".join(lines)))
        elif not b.runs or all(r.kind == "text" and not r.text.strip() for r in b.runs):
            if b.mono_hint and out and out[-1][0] == "code":   # blank line inside a code block
                out[-1] = ("code", out[-1][1] + "\n")
            else:
                out.append(("empty", ""))
        elif b.list_ctx is None and is_code_block(b):
            code = "".join(r.text for r in b.runs).rstrip()
            if out and out[-1][0] == "code":
                out[-1] = ("code", out[-1][1] + "\n" + code)
            else:
                out.append(("code", code))
        elif b.kind == "subtitle":
            text = render_runs([Run(r.kind, r.text, r.fmt | {"italic"}, r.href, r.extra) if r.kind == "text" else r
                                for r in b.runs], images, strip_bold=True)
            out.append(("p", with_align(escape_block_start(text), b.align)))
        elif b.kind.startswith("h") or b.kind == "title":
            level = int(b.kind[1]) if b.kind[0] == "h" and b.kind[1:].isdigit() else 1
            level = min(level + heading_offset, 6)
            out.append(("h", with_align("#" * level + " " + render_runs(b.runs, images, strip_bold=True), b.align)))
        else:
            text = render_runs(b.runs, images)
            if b.list_ctx:
                depth, marker, cont = b.list_ctx
                indent = "    " * (depth - 1)
                if cont:
                    text = indent + "    " + text
                    out.append(("list-cont", text))
                else:
                    out.append(("list", f"{indent}{marker} {text}"))
            else:
                out.append(("p", with_align(escape_block_start(text), b.align)))
    # Footnotes: written as HTML (not [^n]: ...) so the references can carry tooltips.
    # markdown="1" makes kramdown still render the markdown inside.  Same structure
    # kramdown itself generates, so the theme's footnote styling applies.
    fn = []
    if footnotes:
        fn.append('<div class="footnotes" role="doc-endnotes" markdown="1">')
        fn.append('<ol markdown="1">')
        for n in sorted(footnotes):
            fn.append(f'<li id="fn:{n}" markdown="1">')
            fn.append(render_runs(footnotes[n].runs, images)
                      + f' <a href="#fnref:{n}" class="reversefootnote" role="doc-backlink">&#8617;</a>')
            fn.append("</li>")
        fn.append("</ol>")
        fn.append("</div>")
    return out, fn


def list_type_changed(prev_item, text):
    """True when a top-level bullet list is followed by a numbered one (or vice versa)."""
    if prev_item is None or prev_item[:1] == " " or text[:1] == " ":
        return False
    return prev_item.startswith("- ") != text.startswith("- ")


def assemble(items, footnote_lines, more_after_first_p=True):
    pieces = []  # (kind, text)
    first_p_done = False
    prev = None
    for kind, text in items:
        if kind == "empty":
            continue
        if kind == "code":
            text = "```\n" + text.rstrip() + "\n```"
        pieces.append((kind, text))
        if kind == "p" and not first_p_done and more_after_first_p:
            first_p_done = True
            pieces.append(("more", "<!--more-->"))
    body, last_list = "", None
    for kind, text in pieces:
        if not body:
            body = text
        elif kind == "list" and prev in ("list", "list-cont") and not list_type_changed(last_list, text):
            body += "\n" + text
        elif kind == "list-cont":
            body += "\n\n" + text if prev not in ("list", "list-cont") else "\n\n" + text
        else:
            body += "\n\n" + text
        prev = kind
        if kind == "list":
            last_list = text
    if footnote_lines:
        body += "\n\n---\n\n" + "\n".join(footnote_lines)   # <hr> before the footnotes
    # "<!--more-->" at the very end of a one-paragraph post is pointless
    body = re.sub(r"\n\n<!--more-->$", "", body)
    return body + "\n"


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def slugify(title):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s or "post"


def yaml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?", help="Google Doc URL")
    ap.add_argument("--zip", help="use a locally downloaded HTML (zipped) export instead of a URL")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="post date YYYY-MM-DD (default: today)")
    ap.add_argument("--title", help="post title (default: first paragraph of the doc)")
    ap.add_argument("--slug", help="URL slug (default: derived from title)")
    ap.add_argument("--categories", default="Uncategorized", help="comma-separated (default: Uncategorized)")
    ap.add_argument("--tags", default="", help="comma-separated")
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent), help="site root")
    ap.add_argument("--publish", action="store_true",
                    help="publish: omit `draft: true` (default is an unlisted draft)")
    ap.add_argument("--max-width", type=int, default=0,
                    help="downsize images wider than this many pixels (default 0 = keep full resolution)")
    ap.add_argument("--no-crop", action="store_true",
                    help="ignore crops made in the doc and use each whole image")
    ap.add_argument("--docx", help="use a local .docx export for original-resolution images "
                                   "(by default it is downloaded along with the doc)")
    ap.add_argument("--heading-offset", type=int, default=1,
                    help="added to heading levels (default 1: the layout already renders the "
                         "post title as <h1>, so Heading 1 becomes ##); 0 keeps them as-is")
    ap.add_argument("--dry-run", action="store_true", help="print the post, write nothing")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args(argv)

    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        sys.exit("--date must look like YYYY-MM-DD")
    if not args.url and not args.zip:
        ap.error("give a Google Doc URL or --zip")

    data = Path(args.zip).read_bytes() if args.zip else download_zip(args.url)
    zf = zipfile.ZipFile(io.BytesIO(data))
    docx = Path(args.docx).read_bytes() if args.docx else (None if args.zip else download_docx(args.url))
    originals = read_docx_media(docx) if docx else {}
    html_name = next((n for n in zf.namelist() if n.lower().endswith(".html")), None)
    if not html_name:
        sys.exit("No .html file found in the export.")
    root = str(PurePosixPath(html_name).parent)
    doc = zf.read(html_name).decode("utf-8")

    conv = Converter(parse_css(doc), parse_align(doc))
    conv.feed(doc)
    conv.close()
    blocks = conv.blocks

    # Title
    title = args.title
    if not title:
        first = next((b for b in blocks if b.kind != "hr" and b.runs
                      and any(r.kind != "text" or r.text.strip() for r in b.runs)), None)
        if first is None or any(r.kind == "img" for r in first.runs):
            sys.exit("Could not determine a title; pass --title.")
        title = "".join(r.text for r in first.runs if r.kind == "text").strip()
        if len(title) > 150:
            sys.exit("The first paragraph is too long to be a title; pass --title.")
        blocks.remove(first)

    repo = Path(args.repo)
    img_dir = repo / "assets" / "img" / "posts"
    images = Images(zf, root, args.date, img_dir, args.max_width, originals, crop=not args.no_crop)

    annotate_footnote_refs(blocks, conv.footnotes)
    items, footnote_lines = blocks_to_markdown(blocks, conv.footnotes, images, args.heading_offset)
    body = assemble(items, footnote_lines)

    slug = args.slug or slugify(title)
    now = dt.datetime.now().strftime("%H:%M:%S")
    cats = ", ".join(yaml_str(c.strip()) for c in args.categories.split(",") if c.strip())
    tags = ", ".join(yaml_str(t.strip()) for t in args.tags.split(",") if t.strip())
    draft_flags = "" if args.publish else "draft: true\nsitemap: false\n"
    front = (f"---\ntitle: {yaml_str(title)}\nslug: {yaml_str(slug)}\n"
             f'date: "{args.date}T{now}"\ncategories: [{cats}]\ntags: [{tags}]\n{draft_flags}---\n')
    post = front + body

    post_path = repo / "_posts" / f"{args.date}-{slug}.md"
    targets = [post_path] + [d for d, _ in images.pending]

    if args.dry_run:
        print(post)
        for t in targets:
            print(f"--- would write {t}", file=sys.stderr)
        return

    # Check everything before writing anything, so a conflict leaves no partial output.
    existing = [t for t in targets if t.exists()]
    if existing and not args.force:
        sys.exit("Refusing to overwrite (use --force, or pick another --date/--slug):\n  "
                 + "\n  ".join(str(t) for t in existing))

    post_path.parent.mkdir(parents=True, exist_ok=True)
    post_path.write_text(post, encoding="utf-8")
    print(f"Wrote {post_path.relative_to(repo)}")
    for dest, data in images.pending:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        print(f"Wrote {dest.relative_to(repo)}")
    if images.crop_skipped:
        print("note: some images were cropped in the doc; install Pillow to have the crop applied.",
              file=sys.stderr)
    if not args.publish:
        print("Saved as an unlisted draft (draft: true): not on the home/all-posts pages or in "
              "feeds, reachable by direct URL only.  To publish, delete the `draft: true` and "
              "`sitemap: false` front matter lines.", file=sys.stderr)


if __name__ == "__main__":
    main()
