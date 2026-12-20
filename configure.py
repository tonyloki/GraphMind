"""Create local settings once. Never overwrite credentials."""

import secrets, uuid
from pathlib import Path

with Path(".env").open("x", encoding="utf8") as f:
    print("WORKSPACES=" + str(uuid.uuid4()), file=f)
    for key in ("POSTGRES_PASSWORD", "APP_PASSWORD", "JWT_SECRET", "NEO4J_PASSWORD"):
        print(key + "=" + secrets.token_hex(32), file=f)
print("Created .env. Keep it private.")
