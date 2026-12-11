from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
import wave
from zipfile import ZipFile

from librelisten.documents import Chapter, chapter_from_html, find_passages, plain_book, read_book
from librelisten.library import Library, SCHEMA
from librelisten.speech import AudioCache, Segment


class DocumentTests(unittest.TestCase):
    def test_find_matches_across_chapters_and_sentence_boundaries(self):
        chapters = [Chapter("Intro", "", ["Die Straße ist leer.", "Am Morgen kommt Regen."]),
                    Chapter("Elsewhere", "", ["STRASSE is a spelling of Straße."])]
        result = find_passages(chapters, "strASSE")
        self.assertEqual([(hit["chapter"], hit["sentence"]) for hit in result["matches"]], [(0, 0), (1, 0)])
        self.assertFalse(result["truncated"])
        self.assertTrue(find_passages(chapters, "straße", limit=1)["truncated"])
        self.assertEqual(find_passages(chapters, "leer.\tAm")['matches'][0]['excerpt'],
                         "Die Straße ist leer. Am Morgen kommt Regen.")
        self.assertEqual(find_passages(chapters, "   ")['matches'], [])

    def test_imports_bom_marked_utf16_text(self):
        with TemporaryDirectory() as directory:
            file = Path(directory) / "letters.txt"
            file.write_bytes("A letter to Mañana. 🌿".encode("utf-16"))
            self.assertEqual(read_book(file).chapters[0].sentences, ["A letter to Mañana.", "🌿"])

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

    def test_delete_clears_book_records_and_only_its_pinned_audio(self):
        class CpuFixture:
            identity = "fixture"

            def render(self, text, voice, target):
                with wave.open(str(target), "wb") as output:
                    output.setparams((1, 2, 24_000, 0, "NONE", "not compressed"))
                    output.writeframes(b"\0\0" * 24)

        with TemporaryDirectory() as directory:
            root = Path(directory)
            old_database = sqlite3.connect(root / "library.db")
            old_database.executescript(SCHEMA)
            old_database.close()
            library = Library(root / "library.db")
            self.assertEqual(library.connection.execute("PRAGMA user_version").fetchone()[0], 2)
            first = plain_book("The same text.", title="First", source_format="Pasted text")
            second = plain_book("The same text.", title="Second", source_format="Pasted text")
            first.assets["illustration"] = ("image/png", b"asset")
            book_id = library.add(first)
            other_id = library.add(second)
            library.create_collection("Keep me")
            library.edit(book_id, first.title, "", ["Keep me"])
            library.toggle_bookmark(book_id, 0, 0)

            cache = AudioCache(root / "audio")
            provider = CpuFixture()
            removed_segment = Segment(first.revision, 0, 0, "The same text.")
            kept_segment = Segment(second.revision, 0, 0, "The same text.")
            for segment, voice in [(removed_segment, "af_heart"), (removed_segment, "af_bella"),
                                   (kept_segment, "af_heart")]:
                cache.render(provider, segment, voice)
                cache.pin(segment.key(provider.identity, voice))

            library.delete(book_id)
            library.connection.close()
            library = Library(root / "library.db")
            pending = library.pending_audio_deletions()
            self.assertEqual(len(pending), 1)
            removed = pending[0]
            cache.remove_book(removed["revision"], removed["chapters"], provider.identity)
            library.finish_audio_deletion(removed["revision"])
            self.assertEqual(library.pending_audio_deletions(), [])
            self.assertIsNone(library.delete(book_id))
            self.assertEqual([row["id"] for row in library.entries()], [other_id])
            self.assertIsNone(library.asset(book_id, "illustration"))
            self.assertEqual(library.bookmarks(book_id), [])
            self.assertEqual(library.collections(), ["Keep me"])
            self.assertIsNone(cache.read(removed_segment.key(provider.identity, "af_heart")))
            self.assertIsNone(cache.read(removed_segment.key(provider.identity, "af_bella")))
            self.assertIsNotNone(cache.read(kept_segment.key(provider.identity, "af_heart")))
            library.connection.close()


if __name__ == "__main__":
    unittest.main()
