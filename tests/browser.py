"""Run after web build. Requires an isolated, empty test workspace and Chrome."""

import os, time, subprocess, sys, threading, json, httpx, uvicorn
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from graphmind.db import init, engine, workspaces
from graphmind.worker import run
from graphmind.api import app


def smoke():
    init()
    w = workspaces()[0]
    token = subprocess.check_output(
        [sys.executable, "-m", "graphmind.token", w, "browser", "admin"], text=True
    ).strip()
    os.environ.update(
        EVAL_WORKSPACE=w, EVAL_TOKEN=token, API_URL="http://127.0.0.1:8000"
    )
    server = uvicorn.Server(uvicorn.Config(app, port=8000, log_level="warning"))
    done = threading.Event()

    def worker():
        while not done.wait(0.3):
            run(w)

    threads = [threading.Thread(target=worker), threading.Thread(target=server.run)]
    web = subprocess.Popen(
        [
            "node",
            "node_modules/next/dist/bin/next",
            "start",
            "-H",
            "127.0.0.1",
            "-p",
            "13792",
        ],
        cwd="web",
    )
    for thread in threads:
        thread.start()
    try:
        for _ in range(60):
            if server.started:
                break
            time.sleep(0.5)
        assert server.started
        root = os.environ["API_URL"] + "/v1/workspaces/" + w
        headers = {"Authorization": "Bearer " + token}
        assert (
            httpx.get(root + "/documents", headers=headers)
            .raise_for_status()
            .json()["items"]
            == []
        )
        subprocess.run([sys.executable, "tests/live.py"], check=True, timeout=300)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page()
            page.set_default_timeout(90000)
            page.goto("http://127.0.0.1:13792")
            page.get_by_label("Workspace ID").fill(w)
            page.get_by_label("Access token").fill(token)
            page.get_by_text("Connect →", exact=True).click()
            page.locator(".upload input").set_input_files(
                [str(p) for p in Path("examples").glob("*.txt")]
            )
            expect(page.locator("aside article")).to_have_count(4, timeout=120000)
            page.get_by_label("Question").fill(
                "Where is the owner of the supplier of PART-7 based?"
            )
            page.get_by_label("Retrieval mode").select_option("adaptive")
            page.locator("section form button").click()
            expect(page.locator(".answer>p")).to_contain_text(
                "Bengaluru", timeout=90000
            )
            page.get_by_text("Inspect retrieval").click()
            assert page.locator(".edges button").count() >= 3
            page.locator(".answer article button").first.click()
            expect(page.locator(".answer article blockquote").first).to_be_visible()
            print(
                "Browser upload, adaptive answer, relationships and source opened",
                flush=True,
            )
            output = Path(".cache/results.jsonl")
            output.parent.mkdir(exist_ok=True)
            with output.open("w") as f:
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "graphmind.evaluate",
                        "examples/benchmark.jsonl",
                    ],
                    stdout=f,
                    check=True,
                )
            results = [json.loads(line) for line in output.read_text().splitlines()]
            assert len(results) == 20 and not any("error" in r for r in results)
            page.get_by_text("Evaluation results", exact=True).click()
            page.locator("section input[accept='.jsonl']").set_input_files(str(output))
            expect(
                page.locator("section details").first.locator("article")
            ).to_have_count(4)
            page.get_by_text("Compare saved benchmarks (0)").click()
            page.locator("input[accept='.json']").set_input_files(
                "benchmarks/results/test/summary.json"
            )
            page.get_by_text("150 questions", exact=False).first.click(timeout=15000)
            expect(page.locator("table").last).to_contain_text("graph_raw")
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            page.on("dialog", lambda d: d.accept())
            for n in reversed(range(4)):
                page.locator("aside").get_by_role(
                    "button", name="Delete", exact=True
                ).first.click()
                expect(page.locator("aside article")).to_have_count(n, timeout=30000)
            expect(page.locator('[role="status"]')).to_have_text("", timeout=30000)
            browser.close()
            print("Evaluator, dashboard and deletion verified", flush=True)
    finally:
        done.set()
        server.should_exit = True
        web.terminate()
        web.wait()
        for thread in threads:
            thread.join()
        engine.dispose()


if __name__ == "__main__":
    smoke()
