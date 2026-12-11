from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from librelisten.documents import chapter_from_html, plain_book, read_book
from librelisten.library import Library


class DocumentTests(unittest.TestCase):
    def test_paste_is_literal_and_keeps_sentence_anchors(self):
        book = plain_book("Dr. Chen read 1.25 pages.\n\nThen typed <script> & 🌿.", source_format="Pasted text")
        self.assertEqual(book.chapters[0].sentences, ["Dr. Chen read 1.25 pages.", "Then typed <script> & 🌿."])
        self.assertNotIn("<script>", book.chapters[0].html)
        self.assertIn("&lt;script&gt;", book.chapters[0].html)
        with self.assertRaises(ValueError):
            plain_book("   \n", source_format="Pasted text")

    def test_anchors_cross_inline_emphasis(self):
        chapter, _ = chapter_from_html("Chapter", "<p>A <em>quiet</em> night. <strong>Then rain.</strong></p>")
        self.assertEqual(chapter.sentences, ["A quiet night.", "Then rain."])
        self.assertIn('<em><span data-b="0" data-s="0">quiet</span></em>', chapter.html)
        self.assertIn("<strong>", chapter.html)

    def test_epub_follows_spine_and_rewrites_only_owned_assets(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.epub"
            with ZipFile(path, "w") as contents:
                contents.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="EPUB/book.opf"/></rootfiles></container>')
                contents.writestr("EPUB/book.opf", """
                <package xmlns:dc="http://purl.org/dc/elements/1.1/">
                  <metadata><dc:title>Two chapters</dc:title><dc:creator>Author</dc:creator></metadata>
                  <manifest>
                    <item id="first" href="start.xhtml" media-type="application/xhtml+xml"/>
                    <item id="last" href="end.xhtml" media-type="application/xhtml+xml"/>
                    <item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>
                    <item id="cover" href="cover.png" properties="cover-image" media-type="image/png"/>
                  </manifest><spine><itemref idref="last"/><itemref idref="first"/></spine>
                </package>""")
                contents.writestr("EPUB/nav.xhtml", '<nav epub:type="toc"><a href="end.xhtml">First in the spine</a></nav>')
                contents.writestr("EPUB/start.xhtml", "<html><body><h1>Afterward</h1><p>Last bit.</p></body></html>")
                contents.writestr("EPUB/end.xhtml", """
                <html><body><p>First bit.</p><img alt="Cover" src="cover.png"/>
                <img src="https://example.invalid/pixel" alt="Missing"/> <script>alert(1)</script></body></html>""")
                contents.writestr("EPUB/cover.png", b"example-asset")
            book = read_book(path)
        self.assertEqual((book.title, book.author), ("Two chapters", "Author"))
        self.assertEqual([chapter.title for chapter in book.chapters], ["First in the spine", "Afterward"])
        first = book.chapters[0]
        self.assertIn('src="/asset/', first.html)
        self.assertNotIn("example.invalid", first.html)
        self.assertNotIn("<script", first.html)
        self.assertEqual(book.assets[book.cover], ("image/png", b"example-asset"))

    def test_markdown_and_library_survive_reopen(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            markdown = path / "notes.md"
            markdown.write_text("# Coast\n\nThe **sea** was calm.\n\n## Hills\n\nThe rain fell.\n", encoding="utf-8")
            book = read_book(markdown)
            self.assertEqual([chapter.title for chapter in book.chapters], ["Coast", "Hills"])
            self.assertIn("<strong>", book.chapters[0].html)
            library = Library(path / "library.db")
            book_id = library.add(book)
            self.assertEqual(library.add(book), book_id)
            library.edit(book_id, "Coast and Hills", "Author", ["Places"])
            library.progress(book_id, 1, 1, 400)
            library.toggle_bookmark(book_id, 1, 1)
            library.set_setting("paper", "sepia")
            library.connection.close()

            reopened = Library(path / "library.db")
            details, chapters = reopened.open(book_id)
            self.assertEqual((details["title"], details["chapter"], details["audio_ms"]), ("Coast and Hills", 1, 400))
            self.assertEqual(chapters[1].title, "Hills")
            self.assertEqual(reopened.get_settings()["paper"], "sepia")
            self.assertEqual(reopened.bookmarks(book_id), [{"chapter": 1, "sentence": 1}])
            self.assertEqual(reopened.entries()[0]["collections"], ["Places"])
            reopened.delete(book_id)
            self.assertTrue(markdown.exists())
            self.assertEqual(reopened.entries(), [])
            reopened.connection.close()


if __name__ == "__main__":
    unittest.main()
