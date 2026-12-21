"""Independent Ragas scoring of saved synthetic runs. No changes to retrieval."""

import asyncio, os, sys, json, math, inspect
from pathlib import Path
import httpx
from ragas.metrics.collections import (
    ContextPrecision,
    ContextRecall,
    Faithfulness,
    AnswerRelevancy,
    AnswerCorrectness,
)
from ragas.llms.base import InstructorBaseRagasLLM
from ragas.embeddings.base import BaseRagasEmbedding
from .fixtures import DIR


class Judge(InstructorBaseRagasLLM):
    def generate(self, prompt, response_model):
        return asyncio.run(self.agenerate(prompt, response_model))

    async def agenerate(self, prompt, response_model):
        key = os.getenv("JUDGE_KEY")
        headers = {"Authorization": "Bearer " + key} if key else {}
        schema = {
            "type": "json_schema",
            "json_schema": {
                "name": response_model.__name__,
                "schema": response_model.model_json_schema(),
            },
        }
        if response_model.__name__ == "ContextRecallOutput":
            spec = schema["json_schema"]["schema"]
            spec["properties"]["classifications"].update(minItems=1, maxItems=4)
            spec["$defs"]["ContextRecallClassification"]["properties"]["attributed"][
                "enum"
            ] = [0, 1]
        async with httpx.AsyncClient(timeout=90) as client:
            r = await client.post(
                os.environ["JUDGE_URL"],
                headers=headers,
                json={
                    "model": os.environ["JUDGE_MODEL"],
                    "temperature": 0,
                    "max_tokens": 1024,
                    "response_format": schema,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            content = r.raise_for_status().json()["choices"][0]["message"]["content"]
            return response_model.model_validate_json(content)


class Encoder(BaseRagasEmbedding):
    def __init__(self):
        super().__init__()
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(
            os.environ["JUDGE_EMBED_MODEL"], trust_remote_code=False
        )

    def embed_text(self, text, **kwargs):
        return self.model.encode(text, normalize_embeddings=True).tolist()

    async def aembed_text(self, text, **kwargs):
        return await asyncio.to_thread(self.embed_text, text)


async def main(folder, limit):
    run = json.loads((folder / "summary.json").read_text())
    cases = {
        c["id"]: c
        for c in map(
            json.loads,
            (DIR / (run["dataset"] + "-questions.jsonl")).read_text().splitlines(),
        )
    }
    llm = Judge()
    enc = Encoder()
    metrics = [
        ContextPrecision(llm=llm),
        ContextRecall(llm=llm),
        Faithfulness(llm=llm),
        AnswerRelevancy(llm=llm, embeddings=enc),
        AnswerCorrectness(llm=llm, embeddings=enc),
    ]
    rows = list(map(json.loads, (folder / "raw.jsonl").read_text().splitlines()))
    selected = sys.argv[3:]
    if set(selected) - {m.name for m in metrics}:
        raise ValueError("Unknown metric")
    with (folder / ("-".join(["ragas", *selected]) + ".jsonl")).open("x") as out:
        for r in rows[: limit or None]:
            case = cases[r["case"]]
            scores = dict(
                case=r["case"],
                mode=r["mode"],
                judge=os.environ["JUDGE_MODEL"],
                embedding=os.environ["JUDGE_EMBED_MODEL"],
                errors={},
            )
            args = dict(
                user_input=case["question"],
                response=r.get("response"),
                reference=case["reference"],
                retrieved_contexts=r.get("contexts", []),
            )
            for metric in metrics:
                name = metric.name
                if selected and name not in selected:
                    continue
                kwargs = {
                    k: v
                    for k, v in args.items()
                    if k in inspect.signature(metric.ascore).parameters
                }
                try:
                    if not all(kwargs.values()):
                        scores["errors"][name] = "inapplicable"
                    else:
                        value = float(
                            (await asyncio.wait_for(metric.ascore(**kwargs), 180)).value
                        )
                        if not math.isfinite(value):
                            raise ValueError
                        scores[name] = value
                except Exception as exc:
                    scores["errors"][name] = type(exc).__name__
                print(name, scores.get(name, scores["errors"].get(name)), flush=True)
            print(json.dumps(scores), file=out, flush=True)


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0))
