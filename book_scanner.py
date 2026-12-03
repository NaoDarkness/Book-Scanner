import argparse
import html.parser
import json
import posixpath
import re
import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote
import xml.etree.ElementTree as ET


class _TextExtractor(html.parser.HTMLParser):
    _BLOCK_TAGS = {
        "address",
        "article",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "li",
        "p",
        "pre",
        "section",
        "tr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs = []
        self._parts = []
        self._ignored_tags = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self._ignored_tags.append(tag)
        elif tag in self._BLOCK_TAGS:
            self._finish_paragraph()

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            if self._ignored_tags and self._ignored_tags[-1] == tag:
                self._ignored_tags.pop()
        elif tag in self._BLOCK_TAGS:
            self._finish_paragraph()

    def handle_data(self, data):
        if not self._ignored_tags:
            self._parts.append(data)

    def _finish_paragraph(self):
        text = re.sub(r"\s+", " ", "".join(self._parts)).strip()
        if text:
            self.paragraphs.append(text)
        self._parts = []

    def result(self):
        self._finish_paragraph()
        return self.paragraphs


def _read_epub(path):
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as error:
        raise ValueError(f"Could not open EPUB: {error}") from error

    with archive:
        try:
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            rootfile = container.find(".//{*}rootfile")
            if rootfile is None or not rootfile.get("full-path"):
                raise ValueError("EPUB is missing its package document path")
            package_path = _archive_path(rootfile.get("full-path"))
            package = ET.fromstring(archive.read(package_path))
        except (KeyError, ET.ParseError) as error:
            raise ValueError(f"Invalid EPUB package: {error}") from error

        title_element = package.find(".//{*}metadata/{*}title")
        title = title_element.text.strip() if title_element is not None and title_element.text else path.stem
        manifest = {
            item.get("id"): item.get("href")
            for item in package.findall(".//{*}manifest/{*}item")
            if item.get("id") and item.get("href")
        }
        spine = package.findall(".//{*}spine/{*}itemref")
        if not spine:
            raise ValueError("EPUB has no readable chapters")

        paragraphs = []
        package_directory = posixpath.dirname(package_path)
        for itemref in spine:
            href = manifest.get(itemref.get("idref"))
            if not href:
                continue
            href = unquote(href.split("#", 1)[0].split("?", 1)[0])
            content_path = _archive_path(posixpath.join(package_directory, href))
            try:
                content = archive.read(content_path).decode("utf-8-sig")
            except (KeyError, UnicodeDecodeError) as error:
                raise ValueError(f"Could not read EPUB chapter {href}: {error}") from error
            extractor = _TextExtractor()
            extractor.feed(content)
            paragraphs.extend(extractor.result())

    return title, paragraphs


def _archive_path(path):
    normalized = posixpath.normpath(path)
    if normalized.startswith("../") or normalized in {".", ".."} or normalized.startswith("/"):
        raise ValueError("EPUB contains an invalid package path")
    return normalized


def read_book(path):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".txt":
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"Text file must use UTF-8 encoding: {error}") from error
        paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
        return path.stem, paragraphs
    if suffix == ".epub":
        return _read_epub(path)
    raise ValueError("Supported input formats are .txt and .epub")


def split_into_chunks(paragraphs, words_per_chunk):
    if words_per_chunk < 1:
        raise ValueError("words_per_chunk must be at least 1")

    chunks = []
    current = []
    current_word_count = 0

    for paragraph in paragraphs:
        words = paragraph.split()
        if not words:
            continue
        if len(words) > words_per_chunk:
            if current:
                chunks.append("\n\n".join(current))
                current = []
                current_word_count = 0
            for start in range(0, len(words), words_per_chunk):
                chunks.append(" ".join(words[start : start + words_per_chunk]))
            continue
        if current and current_word_count + len(words) > words_per_chunk:
            chunks.append("\n\n".join(current))
            current = []
            current_word_count = 0
        current.append(paragraph)
        current_word_count += len(words)

    if current:
        chunks.append("\n\n".join(current))
    return chunks


def write_chunks(output_directory, title, chunks, words_per_chunk):
    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)
    entries = []
    for number, text in enumerate(chunks, start=1):
        filename = f"chunk-{number:03}.txt"
        (output_directory / filename).write_text(text + "\n", encoding="utf-8")
        entries.append(
            {
                "number": number,
                "file": filename,
                "word_count": len(text.split()),
            }
        )
    manifest = {
        "title": title,
        "target_words_per_chunk": words_per_chunk,
        "chunks": entries,
    }
    (output_directory / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output_directory


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Split a plain-text or EPUB book into reader-sized text files."
    )
    parser.add_argument("book", type=Path, help="path to a .txt or .epub book")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="directory for generated chunks (default: <book>_chunks)",
    )
    parser.add_argument(
        "-w",
        "--words-per-chunk",
        type=int,
        default=500,
        help="target maximum words per chunk (default: 500)",
    )
    args = parser.parse_args(argv)

    if args.words_per_chunk < 1:
        parser.error("--words-per-chunk must be at least 1")
    try:
        title, paragraphs = read_book(args.book)
        chunks = split_into_chunks(paragraphs, args.words_per_chunk)
        output = write_chunks(
            args.output or args.book.with_name(f"{args.book.stem}_chunks"),
            title,
            chunks,
            args.words_per_chunk,
        )
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"book-scanner: {error}", file=sys.stderr)
        return 1

    print(f"Created {len(chunks)} chunks in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
