"""Tests for gdoc_to_post.  Run from _tools/:  uv run python -m unittest discover -s tests"""
import contextlib
import io
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402

import gdoc_to_post  # noqa: E402

CSS = ('.b{font-weight:700}.i{font-style:italic}.m{font-family:"Courier New"}'
       '.c0{font-size:11pt;font-family:"Calibri";text-align:left}.ctr{text-align:center}.rt{text-align:right}')

WRAP = ('<span style="overflow: hidden; display: inline-block; margin: 0.00px 0.00px; '
        'border: 0.00px solid #000000; width: {ww}px; height: {wh}px;">')
IMG = ('<img alt="{alt}" src="images/{name}" style="width: {w}px; height: {h}px; '
       'margin-left: {ml}px; margin-top: {mt}px; transform: rotate(0.00rad) translateZ(0px);"></span>')


def image_para(name, alt, w, h, ww, wh, ml=0, mt=0, cls="c0"):
    return (f'<p class="{cls}">' + WRAP.format(ww=ww, wh=wh)
            + IMG.format(name=name, alt=alt, w=w, h=h, ml=ml, mt=mt) + "</p>")


BODY = "".join([
    '<p class="c0 title"><span>My Test Post</span></p>',
    '<p class="c0"><span>Intro with </span><span class="b">bold</span><span> and </span>'
    '<span class="i">italic</span><span> and </span><span class="m">code()</span><span> and </span>'
    '<a href="https://www.google.com/url?q=https://example.com/x&amp;sa=D">a link</a><span>.</span></p>',
    '<p class="c0"><span>Second paragraph{{ liquid }} &lt;Enter&gt; see https://example.org/a_b.</span></p>',
    '<h1 class="c0"><span>Top Heading</span></h1>',
    '<h2 class="c0"><span>A Heading</span></h2>',
    '<p class="c0 subtitle"><span>A subtitle</span></p>',
    # Google puts list text straight inside <li>, and encodes the level in a class name.
    '<ul class="lst-kix_aaa-0 start"><li class="li-bullet-0"><span>Bullet one</span></li></ul>',
    '<ul class="lst-kix_aaa-1 start"><li class="li-bullet-1"><span>Nested bullet</span></li></ul>',
    '<ul class="lst-kix_aaa-0"><li class="li-bullet-0"><span>Bullet two</span></li></ul>',
    '<ol class="lst-kix_bbb-0 start" start="1"><li><span>First</span></li><li><span>Second</span></li></ol>',
    '<p class="c0"><span class="m">line1</span></p><p class="c0"><span class="m"></span></p>'
    '<p class="c0"><span class="m">&nbsp; &nbsp; line2</span></p>',
    '<p class="c0"><span>Between code</span></p>',
    '<p class="c0"><span class="m">solo</span></p><p class="c0"><span class="m"></span></p>',
    '<p class="c0"><span>After trailing blank</span></p>',
    '<table><tr><td><p><span class="b">H1</span></p></td><td><p><span class="b">H2</span></p></td></tr>'
    '<tr><td><p><span>a</span></p></td><td><p><span>b</span></p></td></tr></table>',
    '<p class="c0"><span>Footnoted</span><sup><a href="#ftnt1" id="ftnt_ref1">[1]</a></sup><span> text</span></p>',
    image_para("image1.png", "A cropped chart", 500, 200, 250, 100, ml=-100, mt=-50),
    image_para("image1.png", "", 500, 200, 500, 200),
    image_para("image2.png", "", 2000, 500, 2000, 500),
    '<p class="c0 ctr"><span>Centered text</span></p>',
    '<h2 class="c0 ctr"><span>Centered heading</span></h2>',
    image_para("image1.png", "", 500, 200, 500, 200, cls="c0 ctr"),
    '<p class="c0 rt"><span>Right text</span></p>',
    '<hr style="page-break-before:always;display:none;">',
    '<div><p class="c0"><a href="#ftnt_ref1" id="ftnt1">[1]</a><span>&nbsp;The &quot;note&quot; &amp; &lt;tags&gt; with </span><span class="b">bold</span></p></div>',
])
DOC = f"<html><head><style>{CSS}</style></head><body>{BODY}</body></html>"


def pattern(kind, w, h):
    """A recognisable picture (so image matching can tell A, B and C apart), at any size."""
    im = Image.new("RGB", (w, h), (255, 255, 255))
    px = im.load()
    for y in range(h):
        for x in range(w):
            u, v = x / w, y / h
            if kind == "A":
                px[x, y] = (220, 30, 30) if u < 0.5 else ((30, 30, 220) if abs(u - 0.75) > 0.1 else (30, 200, 30))
            elif kind == "B":
                px[x, y] = (240, 220, 40) if v < 0.5 else (10, 10, 10)
            else:
                px[x, y] = (30, 200, 200) if (u + v) < 1 else (200, 30, 200)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def png(w, h):
    """The HTML export's images: image1 is picture A (4:2.5 shape), image2 is picture B."""
    return pattern("A", w, h) if (w, h) == (1000, 400) else pattern("B", w, h)


def make_zip(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Doc/Doc.html", DOC)
        z.writestr("Doc/images/image1.png", png(1000, 400))
        z.writestr("Doc/images/image2.png", png(2000, 500))


class ConvertTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.zip = self.tmp / "export.zip"
        make_zip(self.zip)
        self.repo = self.tmp / "site"
        self.repo.mkdir()
        self.addCleanup(self._tmp.cleanup)

    def run_main(self, *extra, expect_exit=False):
        argv = ["--zip", str(self.zip), "--repo", str(self.repo), "--date", "2026-01-02", *extra]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            if expect_exit:
                with self.assertRaises(SystemExit) as cm:
                    gdoc_to_post.main(argv)
                return str(cm.exception)
            gdoc_to_post.main(argv)
        return out.getvalue()

    def post(self, folder="_posts"):
        return (self.repo / folder / "2026-01-02-my-test-post.md").read_text()

    # -- alignment ----------------------------------------------------------- #
    def test_alignment(self):
        self.run_main()
        md = self.post()
        ial = '{: style="text-align: center"}'
        self.assertIn(f"\nCentered text\n{ial}\n", md)
        self.assertIn(f"\n### Centered heading\n{ial}\n", md)
        self.assertRegex(md, r'relative_url \}\}\)\n' + re.escape(ial))      # centered image
        self.assertIn('\nRight text\n{: style="text-align: right"}\n', md)
        self.assertEqual(md.count("{:"), 4)               # nothing else gets an alignment

    # -- draft flag ---------------------------------------------------------- #
    def test_draft_is_default_and_publish_omits_flags(self):
        self.run_main()
        md = self.post()
        self.assertIn("draft: true\nsitemap: false\n---\n", md)
        self.assertFalse((self.repo / "_drafts").exists())

        self.repo = self.tmp / "site2"
        self.repo.mkdir()
        self.run_main("--publish")
        md = self.post()
        self.assertNotIn("draft", md.split("---")[1])
        self.assertNotIn("sitemap", md.split("---")[1])

    # -- markdown conversion ------------------------------------------------ #
    def test_markdown(self):
        self.run_main()
        md = self.post()
        self.assertIn('title: "My Test Post"', md)
        self.assertIn('slug: "my-test-post"', md)
        self.assertNotIn("# My Test Post", md)            # title is front matter only
        self.assertIn("Intro with **bold** and *italic* and `code()` and [a link](https://example.com/x).", md)
        self.assertIn("&#123;{ liquid }}", md)            # Liquid neutralised
        self.assertIn("&lt;Enter>", md)
        self.assertIn("<https://example.org/a_b>", md)    # bare URL autolinked, not escaped
        self.assertIn("\n## Top Heading\n", md)         # offset 1: H1 -> ##
        self.assertIn("\n### A Heading\n", md)
        self.assertIn("\n*A subtitle*\n", md)
        self.assertIn("- Bullet one\n    - Nested bullet\n- Bullet two\n\n1. First\n2. Second", md)
        self.assertIn("```\nline1\n\n    line2\n```", md)
        self.assertIn("```\nsolo\n```\n\nAfter trailing blank", md)   # trailing blank line not kept
        self.assertIn("| H1 | H2 |\n|---|---|\n| a | b |", md)
        # footnote reference: kramdown-style markup plus a tooltip with the note's text
        self.assertIn('Footnoted<sup id="fnref:1"><a href="#fn:1" class="footnote" rel="footnote" '
                      'role="doc-noteref" title="The &quot;note&quot; &amp; &lt;tags&gt; with bold">1</a></sup> text', md)
        # <hr> then the footnotes list, with markdown still rendered inside
        self.assertIn('\n---\n\n<div class="footnotes" role="doc-endnotes" markdown="1">\n<ol markdown="1">\n'
                      '<li id="fn:1" markdown="1">\nThe "note" & &lt;tags> with **bold** '
                      '<a href="#fnref:1" class="reversefootnote" role="doc-backlink">&#8617;</a>\n</li>', md)
        self.assertEqual(md.split("\n---\n", 1)[1].count("\n---\n"), 1)  # only ours; Google's <hr> dropped
        self.assertNotIn("[^1]", md)
        self.assertEqual(md.count("<!--more-->"), 1)
        self.assertLess(md.index("<!--more-->"), md.index("Second paragraph"))

    def test_heading_offset_zero(self):
        self.run_main("--heading-offset", "0")
        md = self.post()
        self.assertIn("\n# Top Heading\n", md)
        self.assertIn("\n## A Heading\n", md)

    # -- #5 alt text and image files ---------------------------------------- #
    def test_images_alt_and_crop(self):
        self.run_main()
        md = self.post()
        img = self.repo / "assets" / "img" / "posts"
        self.assertIn('![A cropped chart]({{ "/assets/img/posts/2026-01-02-image1.png" | relative_url }})', md)
        self.assertIn('![image]({{ "/assets/img/posts/2026-01-02-image3.png" | relative_url }})', md)
        # image1 appears cropped (-> image1) and uncropped (-> a new number)
        with Image.open(img / "2026-01-02-image1.png") as im:
            self.assertEqual(im.size, (500, 200))          # 250x100 display px at 2x scale
        with Image.open(img / "2026-01-02-image3.png") as im:
            self.assertEqual(im.size, (1000, 400))
        # image2 is the third file, numbered 2
        self.assertTrue((img / "2026-01-02-image2.png").exists())

    # -- full quality by default; resizing is opt-in ------------------------ #
    def test_full_resolution_and_untouched_bytes_by_default(self):
        self.run_main()
        img = self.repo / "assets/img/posts"
        with Image.open(img / "2026-01-02-image2.png") as im:
            self.assertEqual(im.size, (2000, 500))          # not downsized
        self.assertEqual((img / "2026-01-02-image2.png").read_bytes(), png(2000, 500))  # not re-encoded

    def test_max_width_is_opt_in(self):
        self.run_main("--max-width", "1600")
        with Image.open(self.repo / "assets/img/posts/2026-01-02-image2.png") as im:
            self.assertEqual(im.size, (1600, 400))

    # -- originals from the DOCX export ------------------------------------- #
    def make_docx(self):
        """A docx whose media are higher-resolution versions of the HTML export's images,
        stored under different names and in a different order, plus a same-shape decoy."""
        path = self.tmp / "export.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/media/image1.png", pattern("B", 4000, 1000))   # = html image2 (hi-res)
            z.writestr("word/media/image2.png", pattern("A", 2000, 800))    # = html image1 (hi-res)
            z.writestr("word/media/image3.png", pattern("C", 2000, 800))    # decoy: same shape as A
        return path

    def test_originals_from_docx(self):
        docx = self.make_docx()
        self.run_main("--docx", str(docx))
        img = self.repo / "assets/img/posts"
        # html image2 (B, 2000x500) -> the 4000x1000 original, byte-for-byte
        self.assertEqual((img / "2026-01-02-image2.png").read_bytes(), pattern("B", 4000, 1000))
        # uncropped html image1 (A) -> the 2000x800 original, byte-for-byte (not the decoy)
        self.assertEqual((img / "2026-01-02-image3.png").read_bytes(), pattern("A", 2000, 800))
        # cropped variant is cut from the original: 250x100 display px of a 500x200 display
        # -> scale 4 -> 1000x400
        with Image.open(img / "2026-01-02-image1.png") as im:
            self.assertEqual(im.size, (1000, 400))

    def test_no_crop(self):
        self.run_main("--no-crop")
        img = self.repo / "assets/img/posts"
        self.assertEqual((img / "2026-01-02-image1.png").read_bytes(), png(1000, 400))
        self.assertFalse((img / "2026-01-02-image3.png").exists())   # no second variant

    # -- #3 no partial writes ----------------------------------------------- #
    def test_conflict_writes_nothing(self):
        self.run_main()
        draft = self.repo / "_posts" / "2026-01-02-my-test-post.md"
        draft.write_text("EDITED")
        # Remove one image so a re-run would have something new to write if it wasn't atomic.
        (self.repo / "assets/img/posts/2026-01-02-image3.png").unlink()

        msg = self.run_main(expect_exit=True)
        self.assertIn("Refusing to overwrite", msg)
        self.assertEqual(draft.read_text(), "EDITED")
        self.assertFalse((self.repo / "assets/img/posts/2026-01-02-image3.png").exists())

        self.run_main("--force")
        self.assertNotEqual(draft.read_text(), "EDITED")
        self.assertTrue((self.repo / "assets/img/posts/2026-01-02-image3.png").exists())

    def test_dry_run_writes_nothing(self):
        out = self.run_main("--dry-run")
        self.assertIn('title: "My Test Post"', out)
        self.assertEqual(list(self.repo.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
