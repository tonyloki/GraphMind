# Advanced upgrade execution log

Branch feature/graphmind-advanced-completion starts at 6412c13, which reorganized the documentation of 3dbf3ae.

## A · Planning and graph traversal

The baseline used fixed supplier and ownership joins. The active workflow now plans from observed predicates and lexical concepts, searches bounded paths, and checks complete predicate coverage before composing a conclusion. The application accepts directed statements and pipe-delimited subject | predicate | object facts. The server obtains predicate names from scoped assertions and supplies values to a fixed, timed Cypher query. Paths include exact source ranges and assertion keys. Four expansions and 120 candidates are hard limits. Years are explicit qualifiers, not inferred date intervals.

The planner tests cover new verb combinations, one through four steps, temporal filtering, conflict, missing evidence and fan-out. An initial regression run failed twice because the traversal mixed node strings with visited path tuples. The fix keeps a uniform visited representation. See the current test report for final counts.

## B · Identity

Mentions are scoped by workspace, revision and raw label. Exact identifiers share a key. Other names remain separate pending an administrator decision. A review queue uses normalized names, aliases, acronym and spelling comparisons, embedding and token similarity, relationship neighborhood and type checks. The score ranks review items and has no calibrated probability interpretation. A RESOLVE model may advise but cannot mutate records.

SQL stores immutable review events. The latest decision determines the identity map used by traversal. Neo4j and Qdrant retain source keys, so rollback changes the read-time mapping without bulk rewrites or destroying support. Removed sources stop participating when the active build changes. Re-index old workspaces for profile v3. The review queue is bounded to 250 candidates before pair analysis and 200 proposed pairs.

## C · Verification

Generation uses temporary numeric source aliases. The verification module independently loads active chunks under workspace scope, checks contiguous canonical spans and digests, and validates path adjacency, direction and fact membership. A generated sentence requires grounded numbers, identifiers, lexical overlap and a separate verification call. The final renderer excludes unsupported text and emits per-claim verdicts.

The generated path relies on the configured judge for semantic entailment after deterministic checks. The judge may share biases with the generator. The closed path checks operate without a judge. Re-index and deletion invalidate stale citations instead of silently redirecting them.

## D · Conversations

The API stores owner-bound threads and ordered turns, including citations, paths, retrieval metadata and structured summaries. A turn checks the live grant, version, source membership and epoch before committing. Replacement, re-indexing and deletion remove messages from any dependent thread. A reset retains the title. The browser supports new threads, history, renaming, removal, reset, citation previews and per-claim status. Responses are buffered to avoid streaming unverified prose.

The conversation regression test exercises a database reconnect, a follow-up, other-user and other-workspace denial, rename, deletion and reset. Reference resolution uses a bounded entity list. It cannot reconstruct every implicit business reference.

## E · Evaluation

The analytical runner imports synthetic facts into an isolated SQL database, embeds the corpus and evaluates five retrieval configurations through the application workflow. The question generator is separate from the application. A second procedure builds a SQL relation table from the rendered sentences and checks label, traversal, reference and supporting IDs. The corpus is synthetic and has no human sign-off. Summary JSON can be imported by administrators and compared in the workspace. Ragas runs independently on saved contexts and answers.

## F - Integration and recovery

The real server test removed one active projection build and checked counts before and after repair. Native lifecycle tests and a two-turn local model run passed. A fresh API process read the four saved messages. Chrome exercised the production build including saved evaluation import and a narrow viewport. The expanded conversation suite also exercises contract years, a list of parents, their acquirers and an ordinal source lookup. The implementation handles explicit identifiers in this example.

## G - Final audit

The final regression run passed all 24 tests. The audit distinguishes the local analytical benchmark, native integration, browser and model checks. See [verification](TEST_AND_VERIFICATION_REPORT.md), [matrix](../../../reports/features.md) and [open gates](../../../reports/release-gates.md). No production certification is implied.
