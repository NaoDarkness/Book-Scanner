import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from book_scanner import read_book, split_into_chunks, write_chunks


class BookScannerTests(unittest.TestCase):
    def test_text_book_splits_on_paragraphs_and_word_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.txt"
            path.write_text("One two.\n\nThree four five.\n\nSix.", encoding="utf-8")

            title, paragraphs = read_book(path)
            chunks = split_into_chunks(paragraphs, 3)

        self.assertEqual(title, "sample")
        self.assertEqual(chunks, ["One two.", "Three four five.", "Six."])

    def test_long_paragraph_is_split_and_empty_book_has_no_chunks(self):
        self.assertEqual(split_into_chunks(["one two three four five"], 2), [
            "one two",
            "three four",
            "five",
        ])
        self.assertEqual(split_into_chunks([], 2), [])

    def test_epub_reads_title_and_chapters_in_spine_order(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.epub"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr(
                    "META-INF/container.xml",
                    '<container><rootfiles><rootfile full-path="OPS/book.opf"/></rootfiles></container>',
                )
                archive.writestr(
                    "OPS/book.opf",
                    '<package xmlns="urn:opf"><metadata><title>Test Book</title></metadata>'
                    '<manifest><item id="second" href="second.xhtml"/>'
                    '<item id="first" href="first.xhtml"/></manifest>'
                    '<spine><itemref idref="first"/><itemref idref="second"/></spine></package>',
                )
                archive.writestr(
                    "OPS/first.xhtml",
                    "<html><body><h1>Chapter One</h1><p>Hello <em>reader</em>.</p>"
                    "<script>ignored text</script></body></html>",
                )
                archive.writestr(
                    "OPS/second.xhtml",
                    "<html><body><p>Chapter two.</p></body></html>",
                )

            title, paragraphs = read_book(path)

        self.assertEqual(title, "Test Book")
        self.assertEqual(paragraphs, ["Chapter One", "Hello reader.", "Chapter two."])

    def test_writes_chunks_and_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            output = write_chunks(directory, "A Book", ["one two", "three"], 2)

            self.assertEqual((output / "chunk-001.txt").read_text(encoding="utf-8"), "one two\n")
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["title"], "A Book")
        self.assertEqual(manifest["chunks"][0]["word_count"], 2)


if __name__ == "__main__":
    unittest.main()
