"""Real chat-generation smoke test. Use only the synthetic fixture below."""

import os, uuid, tempfile
from pathlib import Path


def main():
    assert all(
        os.environ.get(k) for k in ("CHAT_URL", "GENERATE_MODEL", "VERIFY_MODEL")
    )
    with tempfile.TemporaryDirectory() as folder:
        w = str(uuid.uuid4())
        os.environ.update(
            WORKSPACES=w, DATABASE_URL="sqlite:///" + Path(folder).as_posix() + "/db"
        )
        for name in ["NEO4J_URI", "QDRANT_URL", "EXTRACT_MODEL", "PLAN_MODEL"]:
            os.environ.pop(name, None)
        from graphmind.db import init, engine, Job, Document, db, uid
        from graphmind.worker import run
        from graphmind.reason import answer

        init()
        try:
            with db(w) as s:
                d = Document(id=uid(), w=w)
                s.add(d)
                s.flush()
                s.add(
                    Job(
                        w=w,
                        doc=d.id,
                        kind="ingest",
                        generation=1,
                        name="test.txt",
                        source=b"The project launch color is blue.",
                    )
                )
            assert run(w)
            result = answer(w, "What color is the project launch?", "vector")
            print(result["status"], [c["role"] for c in result["model_calls"]])
            assert result["status"] == "answered" and "blue" in result["answer"].lower()
            assert {c["role"] for c in result["model_calls"]} == {"GENERATE", "VERIFY"}
            assert (
                result["citations"][0]["quote"] == "The project launch color is blue."
            )
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
