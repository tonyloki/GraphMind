"""Run only against an isolated test workspace. Leave unrelated documents alone."""

import os, time, uuid, httpx
from pathlib import Path

w = os.environ["EVAL_WORKSPACE"]
client = httpx.Client(
    base_url=os.getenv("API_URL", "http://localhost:8000")
    + "/v1/workspaces/"
    + w
    + "/",
    headers={"Authorization": "Bearer " + os.environ["EVAL_TOKEN"]},
    timeout=180,
)


def mutation(method, path, **kwargs):
    r = client.request(
        method,
        path,
        headers={"Idempotency-Key": str(uuid.uuid4()), "If-Match": '"1"'},
        **kwargs,
    )
    job = r.raise_for_status().json()
    for _ in range(600):
        result = client.get("jobs/" + job["job_id"]).raise_for_status().json()
        if result["state"] == "succeeded":
            return result["document_id"]
        if result["state"] == "failed":
            raise RuntimeError(result["error_code"])
        time.sleep(2)
    raise TimeoutError


def main():
    paths = []
    try:
        for file in ("parts.txt", "offices.txt"):
            paths.append(
                "documents/"
                + mutation(
                    "POST",
                    "documents",
                    files={"file": (file, Path("examples", file).read_bytes())},
                )
            )
        payload = {
            "mode": "graph",
            "question": "Where is the company that supplies PART-7 based?",
        }
        result = client.post("answers", json=payload).raise_for_status().json()
        assert result["hops"] >= 2 and "Chennai" in result["answer"]
        mutation("DELETE", paths[0])
        paths.pop(0)
        assert (
            client.post("answers", json=payload).raise_for_status().json()["status"]
            == "abstained"
        )
    finally:
        for path in paths:
            mutation("DELETE", path)
    print("Live two-hop and withdrawal checks passed.")


if __name__ == "__main__":
    main()
