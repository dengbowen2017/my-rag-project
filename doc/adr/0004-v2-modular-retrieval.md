# ADR 0004 · Modular retrieval on local papers

**Status** — Accepted on December 23, 2026. English only.

## Context

[V1](0003-v1-local-pdf-retrieval.md) combines PDF parsing, splitting, ranking and citation handling in one file. Its overlap score depends on shared words. The fixed questions helped tune that score, so they cannot establish how it handles unseen paraphrases.

## Decision

Use page-local chunks shared by two independent rankers. Preserve keyword search by default. Select vector ranking explicitly with `--retriever vector` on search or RAG. Both paths feed the same citation and generation logic. See the [plan](../plans/v2/plan.md) for boundaries and experiments.

Run [FastEmbed](https://qdrant.github.io/fastembed/examples/Supported_Models/) on CPU with [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5). The English corpus and evaluation questions fit its intended language. Use NumPy for exhaustive cosine ranking over 384-dimensional vectors. Keep model loading lazy and document the initial download. Cache model files only.

## Alternatives

- Keyword search alone preserves simplicity but cannot test semantic retrieval.
- Hosted embeddings reuse a provider but add credentials, external transfer of paper text and repeated requests on CLI startup.
- Sentence Transformers offers more model experimentation but adds a larger training-capable runtime for this inference task.
- A vector index could reduce search work at scale. Exhaustive scoring is easier to inspect for five papers and avoids index maintenance.

## Consequences and evaluation

Each vector invocation pays for document encoding. The model has a 512-token input limit. Character counts cannot guarantee compliance. Check actual token lengths before encoding and report overflow. English retrieval does not establish Chinese query quality. Similarity also ranks unrelated passages. Evaluate evidence and abstention separately from ranking.

Use the [controlled comparison](../plans/v2/plan.md#evaluation) to measure source coverage, inspect page evidence and record runtime costs. Keep the keyword default even if the vector method wins on this small sample.
