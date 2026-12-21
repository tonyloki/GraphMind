# Native retrieval comparison

![Answer accuracy and context recall](comparison.svg)

[Method, selection rules and limitations](../docs/evaluation.md). Rates range from zero to one. Latencies are seconds. N/A denotes unavailable or inapplicable values.

## HotpotQA bridge subset

[Raw records](../benchmarks/results/native-hotpot50/raw.jsonl) / [Configuration](../benchmarks/results/native-hotpot50/config.json) / [Dashboard import](../benchmarks/results/native-hotpot50/summary.json)

| Metric | Dense | Hybrid | GraphMind |
|---|---:|---:|---:|
| accuracy | 0.0 | 0.0 | 0.0 |
| multi accuracy | 0.0 | 0.0 | 0.0 |
| citation precision | 0.5 | 0.6024 | 0.6024 |
| citation recall | 0.56 | 0.66 | 0.66 |
| context precision | 0.174 | 0.19 | 0.19 |
| context recall | 0.87 | 0.95 | 0.95 |
| faithfulness | 1.0 | 1.0 | 1.0 |
| correct abstention | N/A | N/A | N/A |
| p50 | 0.1398 | 3.0665 | 3.2878 |
| p95 | 0.3998 | 6.9837 | 6.4181 |
| tokens | 0 | 0 | 0 |
| cost | N/A | N/A | N/A |
| errors | 0 | 0 | 0 |
| graph queries with hits | 0 | 0 | 0 |
| partial | 49 | 49 | 49 |
| 95% Wilson, accuracy | 0.0 to 0.0714 | 0.0 to 0.0714 | 0.0 to 0.0714 |

## Controlled relationships

[Raw records](../benchmarks/results/native-controlled/raw.jsonl) / [Configuration](../benchmarks/results/native-controlled/config.json) / [Dashboard import](../benchmarks/results/native-controlled/summary.json)

| Metric | Dense | Hybrid | GraphMind |
|---|---:|---:|---:|
| accuracy | 0.175 | 0.1667 | 1.0 |
| multi accuracy | 0.01 | 0.0 | 1.0 |
| citation precision | 1.0 | N/A | 1.0 |
| citation recall | 0.01 | 0.0 | 1.0 |
| context precision | 0.1055 | 0.11 | 0.2364 |
| context recall | 0.4667 | 0.4879 | 1.0 |
| faithfulness | 1.0 | N/A | 1.0 |
| correct abstention | 1.0 | 1.0 | 1.0 |
| p50 | 0.153 | 0.6287 | 0.8939 |
| p95 | 0.4608 | 1.9389 | 2.4565 |
| tokens | 0 | 0 | 0 |
| cost | N/A | N/A | N/A |
| errors | 0 | 0 | 0 |
| graph queries with hits | 0 | 0 | 120 |
| partial | 0 | 0 | 0 |
| 95% Wilson, accuracy | 0.1174 to 0.2528 | 0.1106 to 0.2435 | 0.969 to 1.0 |
