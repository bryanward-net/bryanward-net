# gdoc_to_post

Converts a Google Doc into a Jekyll blog post (Markdown plus images) for this site.

The doc must be shared as **"Anyone with the link can view"**. The script downloads
a fresh copy from Google every time it runs.

## Setup

Requires [uv](https://docs.astral.sh/uv/). It installs the one dependency
(Pillow, used to crop, resize and optimize images) automatically on first run.

## Usage

Run from the repo root:

```
uv run --project _tools _tools/gdoc_to_post.py "<google doc url>"
```

By default the post is saved as an **unlisted draft**:

- `_posts/<date>-<slug>.md` is written with `draft: true` and `sitemap: false` in its front matter.
- It is hidden from the home page, the all-posts page and the feeds, and has a `noindex` meta tag.
- It is reachable by direct URL only (for example `/2026/12/23/my-post.html`). Note that the
  repo is public, so the post is visible there too.

To publish a draft, delete the `draft: true` and `sitemap: false` lines from its front matter.
Or convert with `--publish` to omit them from the start.

Images go to `assets/img/posts/<date>-image<N>.<ext>` and are referenced as
`![alt]({{ "/assets/img/posts/<date>-image<N>.png" | relative_url }})`.

Images keep their **full original quality**. Google's HTML export rescales large images, so the
script also downloads the DOCX export (which holds the originals), matches each image to its
original, and copies it byte-for-byte. The one exception is an image the doc crops: it is cut
from the original at full resolution. Your CSS (`section img`) shrinks images to fit the page,
and clicking one shows it at full size. A crop can't have more pixels than the part of the
source image it keeps.

### Options

| Option | Default | Meaning |
|---|---|---|
| `--publish` | off | Publish: leave out `draft: true` / `sitemap: false` |
| `--date YYYY-MM-DD` | today | Post date, used in the filename, front matter and image names |
| `--title "..."` | first paragraph of the doc | Post title. Without it, the first paragraph is used and removed from the body |
| `--slug` | derived from title | URL slug |
| `--categories a,b` | `Uncategorized` | Front matter categories |
| `--tags a,b` | none | Front matter tags |
| `--heading-offset N` | `1` | Added to heading levels. The layout renders the post title as `<h1>`, so Heading 1 becomes `##` |
| `--max-width PX` | `0` (off) | Downsize images wider than this. By default images keep full resolution |
| `--no-crop` | off | Ignore crops made in the doc; use each whole image |
| `--docx FILE` | downloaded | Local `.docx` export to take original-resolution images from |
| `--dry-run` | off | Print the post and the files it would write; write nothing |
| `--force` | off | Overwrite existing files |
| `--zip FILE` | | Use a local "Web Page (.html, zipped)" export instead of a URL (images then come from that export unless you also pass `--docx`) |
| `--repo DIR` | parent of `_tools/` | Site root |

If any target file already exists, nothing is written (unless `--force`).

## What gets converted

Headings, bold, italic, strikethrough, links, monospace text (inline code, or a fenced code block
when a whole paragraph is monospace), bulleted and numbered lists (including nested), tables,
footnotes (as HTML with hover tooltips), images (with crops applied and alt text kept), centered and
right-aligned paragraphs, headings and images (a kramdown `{: style="text-align: center"}` line after the
block), and Google's Subtitle style (rendered as an italic line). `<!--more-->` is inserted after the first paragraph, which is the
excerpt separator in `_config.yml`.

Not detected: image captions as such (a caption is just a paragraph, centered if the doc centers it),
justified text, indentation, text colors, and font sizes. Those come out as plain paragraphs, so edit
the Markdown by hand if you need them.

## Tests

```
cd _tools
uv run python -m unittest discover -s tests
```

The tests build a small fake Google export in memory, so they need no network access.
