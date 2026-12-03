# Book-Scanner

Book-Scanner reads plain-text (`.txt`) and EPUB (`.epub`) books and turns them
into smaller, reader-sized text files. It uses only the Python standard
library.

## Usage

```sh
python book_scanner.py path/to/book.epub
python book_scanner.py path/to/book.txt --words-per-chunk 300 --output reading
```

By default, chunks are written to a sibling directory named after the input
book (for example, `book_chunks`). Each chunk is a UTF-8 `.txt` file, and
`manifest.json` records the book title, target chunk size, filenames, and word
counts. Paragraphs stay together when possible; paragraphs longer than the
target size are split at word boundaries. EPUB content follows its reading
order.

## Tests

```sh
python -m unittest discover -s tests
```
