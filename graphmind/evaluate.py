"""Benchmark caller-supplied, authorized JSONL fixtures against live API responses."""

import asyncio
import hashlib
import json
import os
import sys
import time

import httpx


async def evaluate(path):
    judge = None
    if os.getenv("JUDGE_MODEL"):
        from openai import AsyncOpenAI
        from ragas.llms.base import llm_factory
        from ragas.metrics.collections import Faithfulness

        judge = Faithfulness(
            llm=llm_factory(os.environ["JUDGE_MODEL"], client=AsyncOpenAI())
        )
    base = (
        os.getenv("API_URL", "http://127.0.0.1:8000")
        + "/v1/workspaces/"
        + os.environ["EVAL_WORKSPACE"]
    )
    async with httpx.AsyncClient(
        base_url=base + "/",
        timeout=180,
        headers={"Authorization": "Bearer " + os.environ["EVAL_TOKEN"]},
    ) as client:
        with open(path, encoding="utf8") as f:
            for line in f:
                case = json.loads(line)
                for mode in ("vector", "hybrid", "graph", "adaptive"):
                    report = {"case": case["id"], "mode": mode}
                    start = time.monotonic()
                    try:
                        r = await client.post(
                            "answers", json={"question": case["question"], "mode": mode}
                        )
                        report["seconds"] = time.monotonic() - start
                        result = r.raise_for_status().json()
                        calls = result["model_calls"]
                        report["model_calls"] = len(calls)
                        report["chat_cost_usd"] = (
                            sum(c["cost_usd"] for c in calls)
                            if calls and all(c["cost_usd"] is not None for c in calls)
                            else None
                        )
                        cites = result["citations"]
                        answer = result["answer"] or ""
                        contexts = [c["quote"] for c in cites]
                        report["abstained"] = result["status"] == "abstained"
                        report["contains_reference"] = (
                            case["reference"].casefold() in answer.casefold()
                            if case["reference"]
                            else None
                        )
                        report["complete_support"] = (
                            all(span in contexts for span in case["required_quotes"])
                            if case["required_quotes"]
                            else None
                        )
                        gold = case["required_quotes"]
                        passages = []
                        for hit in result["retrieval"]:
                            url = "documents/{document_id}/revisions/{revision_id}/chunks/{chunk_id}".format(
                                **hit
                            )
                            passages.append(
                                (await client.get(url))
                                .raise_for_status()
                                .json()["quote"]
                            )
                        report["recall"] = (
                            sum(any(span in p for p in passages) for span in gold)
                            / len(gold)
                            if gold
                            else None
                        )
                        report["rr"] = (
                            next(
                                (
                                    1 / i
                                    for i, p in enumerate(passages, 1)
                                    if any(span in p for span in gold)
                                ),
                                0,
                            )
                            if gold
                            else None
                        )
                        report["correct_abstention"] = (
                            report["abstained"] if not case["reference"] else None
                        )
                        report["gold_quote_precision"] = (
                            sum(q in gold for q in contexts) / len(contexts)
                            if contexts and gold
                            else None
                        )
                        report["chain_success"] = (
                            bool(
                                report["contains_reference"]
                                and report["complete_support"]
                                and result["status"] == "answered"
                            )
                            if len(gold) > 1
                            else None
                        )
                        report["valid_spans"] = 0
                        for c in cites:
                            url = "documents/{document_id}/revisions/{revision_id}/chunks/{chunk_id}".format(
                                **c
                            )
                            excerpt = (
                                (
                                    await client.get(
                                        url,
                                        params={
                                            k: c[k] for k in ("start_cp", "end_cp")
                                        },
                                    )
                                )
                                .raise_for_status()
                                .json()
                            )
                            report["valid_spans"] += int(
                                excerpt["quote"] == c["quote"]
                                and hashlib.sha256(c["quote"].encode()).hexdigest()
                                == c["quote_digest"]
                            )
                        report["citations"] = len(cites)
                        if judge and answer:
                            report["faithfulness"] = (
                                await judge.ascore(
                                    user_input=case["question"],
                                    response=answer,
                                    retrieved_contexts=contexts,
                                )
                            ).value
                    except Exception as error:
                        report["error"] = type(error).__name__
                    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    asyncio.run(evaluate(sys.argv[1]))
