"""Local administrative command, never expose as an HTTP endpoint."""

import os
import sys
import time

import jwt

from .db import workspaces, grant

if __name__ == "__main__":
    w, actor, role = sys.argv[1:]
    secret = os.environ["JWT_SECRET"]
    if (
        w not in workspaces()
        or role not in ("reader", "editor", "admin", "revoke")
        or len(secret) < 32
    ):
        raise ValueError
    grant_id = grant(w, actor, role)
    if role == "revoke":
        sys.exit(0)
    print(
        jwt.encode(
            dict(
                iss="graphmind",
                aud="graphmind",
                sub=actor,
                iat=int(time.time()),
                exp=int(time.time()) + 3600,
                roles={w: role},
                jti=grant_id,
            ),
            secret,
            algorithm="HS256",
        )
    )
