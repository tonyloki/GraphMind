# Two-minute demonstration

Start the [workspace](setup.md) with default rules, an empty library and an admin token. Warm the models before presenting.

1. Upload [parts](../examples/parts.txt), [ownership](../examples/ownership.txt), [headquarters](../examples/headquarters.txt) and [offices](../examples/offices.txt). Wait for the library to show all four files.
2. Select **adaptive** and ask **Where is the owner of the supplier of PART-7 based?**
3. Read the path from PART-7 through ORG-42 and HOLD-9 to Bengaluru. The arrows show the direction of the underlying claims. Chennai belongs to the supplier.
4. Open **Inspect retrieval**, then open the ownership citation. Highlight the exact sentence tying HOLD-9 to ORG-42.
5. Delete **ownership.txt**, confirm, and wait for the library count to drop to three. Ask the same question again. Show the abstention and explain which bridge is missing.
6. Under **Compare saved benchmarks** import a native [HotpotQA summary](../benchmarks/results/native-hotpot50/summary.json) or [controlled summary](../benchmarks/results/native-controlled/summary.json). Contrast context recall with answer accuracy.

[Workspace](images/workspace.png) · [Citation preview](images/citation.png) · [Retrieval trace](images/retrieval.png) · [Missing evidence](images/abstention.png) · [Dashboard](images/dashboard.png)

To capture these views with real data, build the frontend, export CAPTURE_DEMO=1 and run `python -m tests.browser` with Chrome and a dedicated empty test workspace. The test starts its own worker, API and web server. Never capture a private workspace.
