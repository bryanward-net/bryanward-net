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
| `--max-width PX` | `1600` | Downsize wider images. `0` disables resizing |
| `--dry-run` | off | Print the post and the files it would write; write nothing |
| `--force` | off | Overwrite existing files |
| `--zip FILE` | | Use a local "Web Page (.html, zipped)" export instead of a URL |
| `--repo DIR` | parent of `_tools/` | Site root |

If any target file already exists, nothing is written (unless `--force`).

## What gets converted

Headings, bold, italic, strikethrough, links, monospace text (inline code, or a fenced code block
when a whole paragraph is monospace), bulleted and numbered lists (including nested), tables,
footnotes (`[^n]`), images (with crops applied and alt text kept), and Google's Subtitle style
(rendered as an italic line). `<!--more-->` is inserted after the first paragraph, which is the
excerpt separator in `_config.yml`.

Not detected: image captions, centered or aligned text, text colors, and font sizes.
Those come out as plain paragraphs, so edit the Markdown by hand if you need them.

## Tests

```
cd _tools
uv run python -m unittest discover -s tests
```

The tests build a small fake Google export in memory, so they need no network access.
