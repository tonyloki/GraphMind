"""Parse one untrusted input in a disposable subprocess."""

import csv, zipfile
import io
import json
import sys


def parse(raw, pdf):
    if pdf == "docx":
        from docx import Document
        from docx.table import Table

        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 2000 or sum(e.file_size for e in entries) > 40_000_000:
                raise ValueError("oversize archive")
        lines = []
        for element in Document(io.BytesIO(raw)).iter_inner_content():
            if isinstance(element, Table):
                lines.extend(
                    "\t".join(cell.text for cell in row.cells) for row in element.rows
                )
            else:
                lines.append(element.text)
        pages = ["\n".join(lines)]
    elif pdf == "csv":
        reader = csv.reader(
            io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True
        )
        header = next(reader)
        if (
            not header
            or not all(h.strip() for h in header)
            or len(set(header)) != len(header)
        ):
            raise ValueError
        lines = []
        size = 0
        for number, row in enumerate(reader, 2):
            if len(row) != len(header):
                raise ValueError
            line = f"Row {number}: " + " | ".join(
                f"{h}={value}" for h, value in zip(header, row, strict=True)
            )
            size += len(line)
            if size > 5_000_000:
                raise ValueError
            lines.append(line)
        pages = ["\n".join(lines)]
    elif pdf is True or pdf == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted or len(reader.pages) > 2000:
            raise ValueError
        pages = [p.extract_text() or "" for p in reader.pages]
    else:
        pages = [raw.decode("utf-8-sig")]
    if (
        not any(p.strip() for p in pages)
        or sum(map(len, pages)) > 5_000_000
        or any("\0" in p for p in pages)
    ):
        raise ValueError
    return pages


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
    print(json.dumps(parse(sys.stdin.buffer.read(), sys.argv[1])))
