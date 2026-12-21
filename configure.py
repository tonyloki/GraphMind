"""Initialize private settings once without replacing existing credentials."""

import os
import secrets
import uuid
from pathlib import Path


def configure(path=Path(".env")):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w", encoding="utf8") as f:
        print("WORKSPACES=" + str(uuid.uuid4()), file=f)
        for key in (
            "POSTGRES_PASSWORD",
            "APP_PASSWORD",
            "JWT_SECRET",
            "NEO4J_PASSWORD",
        ):
            print(key + "=" + secrets.token_hex(32), file=f)
    return True


if __name__ == "__main__":
    print("Created private .env" if configure() else "Reusing existing .env")
