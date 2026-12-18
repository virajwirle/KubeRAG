# Python parser cheat sheet
**From a file path to usable data · Python 3.10+**

A parser reads a format and exposes its parts. An extractor chooses which parts to keep. For example, a PDF reader gives you pages. Your loop chooses whether to keep page numbers, join the text or extract rows.

## 1. Common functions and methods

| Call | What you get | What to inspect |
|---|---|---|
| `open(path, "r", encoding="utf-8")` | Text file object, named `f` in `with … as f` | `f.name`, `f.encoding` |
| `f.read()` | Remaining content as one string in text mode | `repr(content[:100])` |
| `text.splitlines()` | List of lines without their line endings | Blank lines can produce `""` |
| `line.strip()` | String with whitespace removed at both ends | Interior spaces stay intact |
| `line.split()` | Words separated by runs of whitespace | Tabs and newlines count |
| `line.split("  ")` | Pieces separated by pairs of literal spaces | Four spaces can leave an empty piece |
| `str(el)` | String representation of one object | Compare with `el.text` if available |
| `parts.append(x)` | Adds one item to a list in place | Returns `None`, so avoid `parts = parts.append(x)` |
| `enumerate(items, start=1)` | Number and item for each iteration | Useful for pages and slides |
| `"\n".join(parts)` | One string with a newline between strings | Every item must be a string |
| `type(x)`, `repr(x)` | Object type and printable representation | Reveal hidden whitespace and nested lists |

### First function to practice

```python
def clean_text(text: str) -> str:
    parts = []
    for line in text.splitlines():
        cleaned = line.strip()
        if cleaned:
            parts.append(cleaned)
    return "\n".join(parts)

raw = "  Hello World  \n\n  Python  is fun  \n"
print(repr(clean_text(raw)))  # 'Hello World\nPython  is fun'
```

`def` defines the function. The parameter `text` receives the input. The hint `-> str` describes the expected return type. The call inside `print` runs it.

| Loop pass | line | cleaned | parts after the pass |
|---|---|---|---|
| 1 | `'  Hello World  '` | `'Hello World'` | `['Hello World']` |
| 2 | `''` | `''` | `['Hello World']` |
| 3 | `'  Python  is fun  '` | `'Python  is fun'` | `['Hello World', 'Python  is fun']` |

To see each pass, put `print(repr(line), repr(cleaned), parts)` inside the loop after the if block, aligned with `if`. Keep the original text for code, poetry or tables where indentation matters.

## 2. Choose a parser

| Input or goal | Start with | Output |
|---|---|---|
| Selectable PDF text | pypdf | String |
| PDF tables | pdfplumber | Page numbers and rows |
| PDF layout | PyMuPDF | Text blocks and coordinates |
| Image or scanned PDF | Tesseract OCR | Recognized text |
| HTML | BeautifulSoup | Text or selected tags |
| Mixed document formats | Unstructured | Categorized elements |
| DOCX, PPTX, XLSX | python-docx, python-pptx, openpyxl | Paragraphs, slide text, cells |
| CSV, JSON, JSONL, XML, TXT | Python standard library | Records, objects or text |
| Spreadsheet analysis | pandas | DataFrame |

Copy one block at a time. Replace the example filename with your own path. Run install commands in your terminal. Examples use small local files. Output comments illustrate the sample contents described in each section.

## 3. PDFs and images

### PDF text · pypdf

`PdfReader` opens the document. `reader.pages` gives you the pages. `extract_text()` reads the text layer.

Install with `python -m pip install pypdf`.

```python
from pypdf import PdfReader

def parse_pdf(path: str) -> str:
    pages = []
    with open(path, "rb") as f:
        reader = PdfReader(f)
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            print(number, len(text), repr(text[:40]))
            pages.append(text)
    return "\n".join(pages)

print(parse_pdf("report.pdf"))
```

**Debug**  For a page containing only Total 42, expect `1 8 'Total 42'`. Here `rb` reads bytes. An empty page could be a scan or a blank page. Inspect it before using OCR.

### PDF tables · pdfplumber

`extract_tables()` returns tables → rows → cells. The package name is `pdfplumber`.

Install with `python -m pip install pdfplumber`.

```python
import pdfplumber

def parse_tables(path: str) -> list:
    results = []
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            for table in page.extract_tables():
                results.append({"page": number, "rows": table})
    return results

tables = parse_tables("report.pdf")
print(tables[0]["rows"][:2] if tables else "No tables found")
```

**Debug**  Example rows are `[["Item", "Qty"], ["Pen", "2"]]`. The quantity is a string. A missing cell can be `None`. For borderless tables, try `page.extract_tables({"vertical_strategy": "text", "horizontal_strategy": "text"})` and verify the columns.

### PDF layout · PyMuPDF

`get_text("blocks")` returns rectangles and their contents. Keep coordinates when reading order matters.

Install with `python -m pip install pymupdf`.

```python
import pymupdf

def parse_blocks(path: str) -> list:
    blocks = []
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, 1):
            for block in page.get_text("blocks", sort=True):
                if block[6] == 0:
                    blocks.append((number, block[:4], block[4].strip()))
    return blocks

print(parse_blocks("report.pdf")[:1])
```

**Debug**  The first tuple holds page number, (left, top, right, bottom) and text. Type 0 means text. Compare a two-column page with the original before joining blocks.

### Photo or screenshot · Pillow and Tesseract

`Image.open()` loads the image. `image_to_string()` performs optical character recognition (OCR). Install the [Tesseract engine](https://tesseract-ocr.github.io/tessdoc/Installation.html) and English language data separately.

Install with `python -m pip install pillow pytesseract`.

```python
from PIL import Image, ImageOps
import pytesseract

def parse_image(path: str, lang: str = "eng") -> str:
    with Image.open(path) as image:
        upright = ImageOps.exif_transpose(image)
        gray = upright.convert("L")
        return pytesseract.image_to_string(gray, lang=lang).strip()

print(repr(parse_image("receipt.png")))
```

**Debug**  For a receipt showing Total 42, check whether 42 was read correctly. Run `tesseract --list-langs` in the terminal. Use `lang="eng+hin"` for English and Hindi if both are installed.

### Scanned PDF · page-by-page OCR

`get_pixmap()` renders a page into pixels. This example uses the Tesseract executable directly. Install the engine as above.

Install with `python -m pip install pymupdf`.

```python
import subprocess
import pymupdf

def parse_scan(path: str) -> str:
    pages = []
    with pymupdf.open(path) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=300, alpha=False)
            result = subprocess.run(
                ["tesseract", "stdin", "stdout", "-l", "eng"],
                input=pix.tobytes("png"), capture_output=True, check=True
            )
            pages.append(result.stdout.decode("utf-8").strip())
    return "\n".join(pages)

print(parse_scan("scan.pdf"))
```

**Debug**  Print `pix.width, pix.height` inside the loop to check the rendered size. This runs OCR on every page. For mixed PDFs, check each page’s existing text and use OCR on the pages that need it.

## 4. HTML and mixed documents

### HTML · BeautifulSoup

`find_all()` selects tags, `decompose()` removes them and their contents, and `get_text()` joins the remaining text nodes.

Install with `python -m pip install beautifulsoup4`.

```python
from bs4 import BeautifulSoup

def parse_html(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")
    for tag in soup.find_all(["script", "style", "meta", "noscript"]):
        tag.decompose()
    root = soup.body or soup
    text = root.get_text(separator="\n")
    lines = (line.strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)

print(repr(parse_html("page.html")))
```

**Debug**  Try `<h1> Python </h1><script>hide()</script><p>Hello <b>Sam</b></p>`. Before cleanup, `repr(text)` gives `' Python \nHello \nSam'`. Final output is `'Python\nHello\nSam'`. An inline tag can split a sentence. To preserve this example’s paragraphs, use `"\n".join(tag.get_text(" ", strip=True) for tag in root.select("h1, p"))` instead. Static HTML may lack content added later by JavaScript.

### Mixed files · Unstructured

`partition(filename=...)` selects a parser and returns element objects. Keep the objects if you need categories or metadata.

Install with `python -m pip install "unstructured[all-docs]"`.

```python
from unstructured.partition.auto import partition

def parse_document(path: str) -> str:
    elements = partition(filename=path)
    parts = []
    for index, el in enumerate(elements, 1):
        value = str(el)
        print(index, el.category, repr(value[:50]))
        parts.append(value)
    return "\n".join(parts)

print(parse_document("notes.txt"))
```

**Debug**  If the values are `"Python"` and `"Easy to learn"`, then `parts` is `["Python", "Easy to learn"]` and the result is `"Python\nEasy to learn"`. Categories depend on the parser. Inspect `getattr(el.metadata, "page_number", None)` inside the loop. Some formats require system tools such as Poppler, Tesseract or LibreOffice. See [partitioning](https://docs.unstructured.io/open-source/core-functionality/partitioning).

## 5. Office documents

### Word · python-docx

`Document()` loads a DOCX. Each paragraph has a `.text` attribute.

Install with `python -m pip install python-docx`.

```python
from docx import Document

def parse_docx(path: str) -> str:
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())

print(parse_docx("notes.docx"))
```

**Debug**  For two paragraphs A and B, expect `"A\nB"`. This reads body paragraphs only. Inspect `len(doc.tables)` for tables and loop over `table.rows` and `row.cells` separately.

### PowerPoint · python-pptx

`Presentation()` exposes slides. Each slide contains shapes.

Install with `python -m pip install python-pptx`.

```python
from pptx import Presentation

def parse_slides(path: str) -> list:
    slides = []
    for number, slide in enumerate(Presentation(path).slides, 1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text.strip():
                parts.append(shape.text.strip())
        slides.append((number, "\n".join(parts)))
    return slides

print(parse_slides("deck.pptx"))
```

**Debug**  A title slide may yield `[(1, "Sales")]`. This covers top-level text frames. Tables, grouped shapes, speaker notes and text in pictures require separate handling.

### Excel · openpyxl

`iter_rows(values_only=True)` gives you tuples of cell values from the selected sheet.

Install with `python -m pip install openpyxl`.

```python
from openpyxl import load_workbook

def parse_excel(path: str) -> list:
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return list(book.active.iter_rows(values_only=True))
    finally:
        book.close()

print(parse_excel("sales.xlsx")[:2])
```

**Debug**  Expect `[("Item", "Qty"), ("Pen", 2)]`. Print `book.sheetnames` before returning. With `data_only=True`, formulas use cached values, which can be stale or missing.

### Spreadsheet analysis · pandas

`read_excel()` uses the first row as column names by default.

Install with `python -m pip install pandas openpyxl`.

```python
import pandas as pd

def parse_frame(path: str) -> pd.DataFrame:
    return pd.read_excel(path, sheet_name=0)

frame = parse_frame("sales.xlsx")
print(frame.head(2))
print(frame.dtypes)
```

**Debug**  For one data row and two columns, `frame.shape` is `(1, 2)`. Use `pd.read_csv(path)` for CSV. Specify `dtype={"ID": str}` for IDs stored as text.

## 6. Built-in file parsers

### Plain text and raw Markdown

`read()` consumes the file from its current position.

Included with Python.

```python
def parse_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()

print(repr(parse_text("notes.txt")[:80]))
```

**Debug**  A second read at the end of a file returns `""`. Use `f.seek(0)` before rereading. If decoding fails, check the source encoding. `errors="ignore"` silently drops undecodable bytes.

### CSV and TSV

`DictReader` maps headers to cell values. Quoted commas stay inside the field.

Included with Python.

```python
import csv

def parse_csv(path: str, delimiter: str = ",") -> list:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))

print(parse_csv("sales.csv")[:1])
```

**Debug**  For `Item,Qty` followed by `Pen,2`, expect `[{"Item": "Pen", "Qty": "2"}]`. For TSV use `delimiter="\t"`.

### JSON

`json.load(f)` reads one JSON document. `json.loads(text)` parses a string.

Included with Python.

```python
import json

def parse_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

data = parse_json("data.json")
print(type(data), data)
```

**Debug**  For `{"items":[{"id":7}]}`, use `data["items"][0]["id"]` to get 7. A top-level array becomes a list.

### JSON Lines

Each nonblank line is a separate JSON value.

Included with Python.

```python
import json

def parse_jsonl(path: str) -> list:
    rows = []
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {number}") from exc
    return rows

print(parse_jsonl("events.jsonl")[:2])
```

**Debug**  Two lines containing `{"id":1}` and `{"id":2}` give two dictionaries. For large files, yield one decoded record at a time instead of building a list.

### XML

`getroot()` selects the outer tag. `findall(".//item")` finds descendants named item.

Included with Python.

```python
import xml.etree.ElementTree as ET

def parse_xml(path: str) -> list:
    root = ET.parse(path).getroot()
    return [(node.get("id"), node.findtext("name"))
            for node in root.findall(".//item")]

print(parse_xml("items.xml"))
```

**Debug**  For `<root><item id="7"><name>Pen</name></item></root>`, expect `[("7", "Pen")]`. If empty, inspect `root.tag` for a namespace. Use trusted sample XML for this exercise.

## 7. Loop practice and debugging

### Three ways to write the same extraction

Run this without installing anything. The strings stand in for document elements.

```python
elements = [" Python ", "", "  AI  "]

# A. Expanded loop. Put a breakpoint on the if line.
parts = []
for index, el in enumerate(elements, 1):
    value = str(el).strip()
    if value:
        parts.append(value)
    print(index, repr(value), parts)
a = "\n".join(parts)

# B. List comprehension. Inspect values before joining.
values = [str(el).strip() for el in elements]
b = "\n".join([v for v in values if v])

# C. Generator expression. join consumes the generator.
stream = (str(el).strip() for el in elements)
c = "\n".join(v for v in stream if v)
assert a == b == c == "Python\nAI"
print(list(stream))  # [] because join already consumed it
```

Read `[str(el) for el in elements]` as “take each el from elements, convert it to a string, and collect the results.” The brackets create a list. Removing the brackets inside `join` passes a generator.

### Nested loops from the HTML parser

```python
lines = ["Hello World  Learn Python", "A    B"]
chunks = []
for line in lines:
    for phrase in line.split("  "):
        print(repr(line), "=>", repr(phrase))
        chunks.append(phrase.strip())

short = [p.strip() for line in lines for p in line.split("  ")]
assert chunks == short == ["Hello World", "Learn Python", "A", "", "B"]
print("\n".join(p for p in chunks if p))
```

Four spaces create two delimiters with an empty piece between them. The final filter removes that piece. Replace `split("  ")` with `split()` in both loops and predict which assertion will fail.

### Practice checks

1. Change the first exercise to keep only words longer than two characters. Expect `"Python"`. Hint: use `if len(value) > 2`.
2. Convert the CSV quantity to an integer. Check with `assert int(parse_csv("sales.csv")[0]["Qty"]) == 2`.
3. Keep PDF page numbers next to the text. Replace `pages.append(text)` with `pages.append((number, text))`, return `pages` directly and change the return hint to `list`.
4. Compare `repr("A  B".split())` with `repr("A  B".split("  "))`. They match here. Try `"A B  C"` to see the difference.

**When stuck**, inspect the input path, then one raw object, then the transformed value, then the final output. Use `breakpoint()` inside the loop. At the debugger prompt, try `p repr(value)`, `n` for the next line and `c` to continue.

## Further reading

[Python strings](https://docs.python.org/3/library/stdtypes.html#string-methods) · [pypdf](https://pypdf.readthedocs.io/en/stable/user/extract-text.html) · [pdfplumber](https://github.com/jsvine/pdfplumber) · [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/recipes-text.html) · [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) · [pytesseract](https://github.com/madmaze/pytesseract)


## Verification notes

All 19 Python blocks passed syntax checks. Sixteen ran on small examples. The BeautifulSoup, Unstructured and pytesseract image blocks were syntax-checked only because those packages were unavailable. The scanned PDF block ran with the Tesseract executable. It read “Total 42” but missed the quantity 2 in a table. On the original digital PDF, pdfplumber recovered both rows. Always verify amounts against the source.


import os
import time
import uuid
import json
import logfire

from APP.config import Settings
from APP.services.retrieval.embeddings import embed_texts , get_embedding_dim
from APP.ingestion.loaders.pdf import parse_pdf
from APP.ingestion.loaders.html import parse_html
from APP.ingestion.loaders.office import parse_office
from APP.ingestion.loaders.text import text_parse
from ingestion.chunking.splitter import chunk_text

from pinecone import Pinecone , ServerlessSpec

logfire.configure(service_name="enterprise-Ingestion Service")


PROCESSED_DATA_DIR = "processed_data"


client = Pinecone(
    api_key = Settings.PINECONE_API_KEY
)

def initialize_pinecone():
    """Create the Pinecone index if required and connect to it."""

    index_name = Settings.PINECONE_INDEX_NAME
    dim = get_embedding_dim()

    if not client.indexes.exists(name=index_name):

        client.indexes.create(
            name=index_name,
            dimension=dim,
            metric="cosine",
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1",
            ),
        )

        logfire.info(
            f"Created index '{index_name}' ({dim}-dim, Cosine)."
        )

    # Wait for the index to become ready
    deadline = time.monotonic() + 120

    while True:
        description = client.indexes.describe(name=index_name)

        if description.status.ready:
            break

        if time.monotonic() >= deadline:
            raise TimeoutError("Pinecone index is not ready.")

        time.sleep(2)

    # Validate embedding dimensions
    if description.dimension != dim:
        raise ValueError(
            f"Index dimension is {description.dimension}, "
            f"but embedding dimension is {dim}."
        )

    logfire.info(f"Connected to Pinecone index '{index_name}'.")

    return client.index(host=description.host)


def save_processed_locally(data: dict , source_type : str , filename: str) -> str:
    """Save parse chunks metadata as json in processed_data/<source-type>/."""
    folder = os.path.join(PROCESSED_DATA_DIR, source_type)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, f"{filename}.json")

    with open(dest,"w",encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False,indent=2)
    return dest

def process_file(file_path:str , filename : str , source_type:str):
    """parse -> chunk -> saveLocally -> embed -> save to pincone."""
    with logfire.span("Processing File",file=filename, source = source_type):
        try:
            # Extracting Text Based on File Extension
            ext = filename.lower().rsplit(".",1)[-1]
            if ext == "pdf":
                full_text = parse_pdf(file_path)
            elif ext in ("html","htm"):
                full_text = parse_html(file_path)
            elif ext == "txt":
                full_text = text_parse(file_path)
            elif ext in ("docx","pptx"):
                full_text = parse_office(file_path)
            else:
                logfire.warning(f"Skipping unsupported file type: {filename}")
                return

            if not full_text or not full_text.strip():
                logfire.warning(f"No Text Extracted from {filename} - Skipping.")
                return

            # 2 Chunk the Text
            chunks = chunk_text(full_text)
            if not chunks:
                return

            # saved processed Metadata Locally
            processed_data = {
                "filename": filename,
                "source_type" : source_type,
                "chunks" : chunks,
            }

            local_path = save_processed_locally(processed_data,source_type,filename)
            logfire.info(f"saved processed Data -> locally {local_path}")

            with logfire.span("Vectorizing And Indexing"):
                embeddings = embed_texts(chunks)

                vectors = [
                    {
                        "id":str(uuid.uuid4()),
                        "values":vector,
                        "metadata":{
                            "text":chunk,
                            "source":filename,
                            "source_type":source_type,
                        }
                    }
                    for chunk, vector in zip(chunks, embeddings, strict=True)
                ]

                index.upsert(
                    vectors= vectors,
                    namespace = Settings.PINECONE_NAMESPACE
                )

                logfire.info(f"Indexes {len(vectors)} Upserted  to pincone from {filename}.")
        except Exception as e:
            logfire.error(f"Failed to process {filename} : {e}")

def process_directory(dir_path:str, source_type:str):
    """process Every File Directory"""
    file = [f for f in os.listdir(dir_path) if os.path.isfile(os.path.join(dir_path,f))]
    logfire.info(f"Found {len(file)} file in {dir_path}")
    for filename in file:
        process_file(os.path.join(dir_path,filename),filename,source_type)


def universal_ingestion(base_dir:str, explicit_source_type: str = None, wipe: bool = False):
    """
    Scan base Dir, map sub-folers to source types, and ingest all documents.
    pass --wipe to drop and recreate the pincone collection before ingestion
    """

    if not client.has_index(Settings.PINECONE_INDEX_NAME):
        dim = get_embedding_dim()

        client.create_index(
            name = Settings.PINECONE_INDEX_NAME,
            dimension=dim,
            metric= "cosine",
            spec= ServerlessSpec(
                cloud="aws",
            region="us-east-1"
        )
        )

        logfire.info(
        f"Created index '{Settings.PINECONE_INDEX_NAME}' "
        f"({dim}-dim, Cosine)."
        )

    subdirs = [d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir,d))]

