"""Parse one untrusted input in a disposable subprocess."""

import io
import json
import sys


def parse(raw, pdf):
    if pdf:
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
    print(json.dumps(parse(sys.stdin.buffer.read(), sys.argv[1] == "pdf")))
