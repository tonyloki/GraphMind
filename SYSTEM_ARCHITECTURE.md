# GraphMind | Architecture for review

**Task 0 · Proposed · No implementation or measurements**

Start with an evidence service that works with vector retrieval alone. Add lexical and graph retrieval as independently measurable ways to find the same source spans. A graph path suggests what to read. Only checked source passages can support an answer.

## Boundaries and ownership

```mermaid
flowchart LR
  UI[Next.js / TypeScript] --> API[FastAPI / policy enforcement]
  API --> PG[(PostgreSQL / authority)]
  API --> B[(Private object storage)]
  subgraph Offline construction
    W[Leased Python workers] --> P[Isolated parser]
    P --> C[Chunk and map offsets]
    C --> E[Extract and resolve]
    C --> I[Embed and tokenize]
  end
  PG -->|jobs| W
  B -->|immutable bytes| W
  E --> PG
  I --> PG
  PG -->|outbox| X[Projectors]
  X --> N[(Neo4j)]
  X --> Q[(Qdrant)]
  API --> R
  subgraph Online read path
    R[LangGraph router] --> H[Scoped retrieval]
    H --> K[Rerank and assemble]
    K --> G[Generate claims]
    G --> V[Verify and render]
  end
  H --> N
  H --> Q
  H --> PG
  V --> PG
  V --> API
```

The diagram shows logical components. Deploy one Python 3.12 API with a read-only retrieval module, separate worker processes for ingestion and projections, and a web client. The API's mutation handlers have narrow command privileges. The answer workflow has no graph writes, shell, arbitrary HTTP or model-generated database queries. Workers never serve answers. Use separate provider policies for extraction, embedding, reranking, generation, verification and offline evaluation.

| Component | Responsibility and trust boundary |
|---|---|
| Web and API | Authenticate via configured identity service, authorize workspace membership per request, validate commands, display escaped text and fetch citations through the API. No direct store access from browsers. |
| Object storage | Keep originals and extraction artifacts private under workspace and revision keys. Issue scoped access to workers. Use a private volume adapter locally. |
| PostgreSQL | Own membership, visibility, canonical text, evidence, BM25 statistics, jobs and publication. Rebuild both projections from this data. |
| Neo4j and Qdrant | Supply candidate paths and point IDs. Never grant visibility. Only internal clients can connect. |
| Workers | Stream bounded batches, isolate parsing, validate provider outputs, persist checkpoints and reconcile external writes. |
| Answer service | Enforce request budgets, check all inputs against active records, verify support and abstain when necessary. |
| Offline evaluator | Read approved frozen fixtures with its own credentials. Never send production traces to judges by default. |

## Publication and reads

```mermaid
sequenceDiagram
  participant A as API
  participant S as PostgreSQL
  participant W as Workers
  participant D as Derived indexes
  A->>S: Register stored revision and leased job
  W->>S: Stage build, evidence, postings and outbox
  W->>D: Upsert build-specific IDs
  W->>S: Record verified manifests
  S->>S: Compare desired build and publish atomically
  A->>S: Authorize and capture visibility epoch
  A->>D: Retrieve scoped candidates
  A->>S: Check active builds and hydrate spans
  A->>A: Compose and verify claims
  A->>S: Recheck membership and epoch before release
```

A document has one visible build at a time. Keep its predecessor readable during replacement. Deletion instead withdraws visibility in the command transaction and initiates cleanup. Fence late workers. A changed epoch invalidates the entire in-flight evidence set, including planner inputs. Retry once within deadline or return a retryable error. The final authorization check is the read's consistency point. Previously delivered results cannot be recalled.

## Isolation and operational envelope

Assume all readers in one workspace may see every active document there. **Do not onboard mixed document permissions** until every retrieval step, entity link, aggregate, citation and cache supports the finer policy. Separate workspaces are the initial boundary. No shared answer cache or persistent chat memory. Use transaction-local scope and mandatory row policies, workspace-constrained graph patterns and vector filters, then revalidate in SQL before text reaches any model. Deny absent scope. Physically isolate stores for tenants requiring protection from shared-resource side channels.

Treat uploads, queries, extracted fields and model outputs as untrusted. Sandbox parsing with no network, file-type and expansion limits, timeouts and CPU/memory quotas. Reject active content and unsupported formats. Disable automatic link fetching. Only send necessary spans to approved endpoints under workspace residency and retention rules. Require TLS, encrypted storage and backups, least privilege, managed secrets and audited rotation. Exclude raw content, prompts, tokens and embeddings from telemetry. Follow [OWASP guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) and [PostgreSQL policy semantics](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

Use Compose for reproducible development and single-host integration with persistent volumes, private networks, readiness checks and a one-shot migration step. Production needs capacity-tested replicas, fault-domain separation, backups and restore drills. Scale API by concurrency and workers by queue age, enforce workspace quotas and fair scheduling, and separate GPU batch queues from interactive requests. Gate readiness on authority and required mode dependencies. Monitor projection lag, oldest job, failed purges, provider errors, latency and abstentions. See [Compose guidance](https://docs.docker.com/compose/how-tos/production/).

## Review map

- [Research and decisions](TECHNOLOGY_DECISIONS.md) explains why to test graph expansion.
- [Algorithms and recovery](TECHNICAL_SPECIFICATION.md) defines pipeline behavior.
- [Data contracts](DATABASE_SCHEMA.md) and [HTTP contracts](API_SPECIFICATION.md) define boundaries.
- [Evaluation](EVALUATION_STRATEGY.md) defines how to decide whether extra complexity helps.
- [Delivery gates](IMPLEMENTATION_ROADMAP.md) lists outstanding decisions and the proposed sequence.
