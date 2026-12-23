# ADR 0004 · Modular retrieval on local papers

**Status** — Accepted on December 23, 2026. English only.

## Context

[V1](0003-v1-local-pdf-retrieval.md) combines PDF parsing, splitting, ranking and citation handling in one file. Its overlap score depends on shared words. The fixed questions helped tune that score, so they cannot establish how it handles unseen paraphrases.

## Decision

Use page-local chunks shared by two independent rankers. Preserve keyword search by default. Select vector ranking explicitly with `--retriever vector` on search or RAG. Both paths feed the same citation and generation logic. See the [plan](../plans/v2/plan.md) for boundaries and experiments.

Run [FastEmbed](https://qdrant.github.io/fastembed/examples/Supported_Models/) on CPU with [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5). The English corpus and evaluation questions fit its intended language. Use NumPy for exhaustive cosine ranking over 384-dimensional vectors. Keep model loading lazy and document the initial download. Cache model files only.

### RAG prompt policy · Accepted December 23, 2026

Keep the **Strict Prompt** as the default for RAG and the evaluation baseline throughout development. Require answers to rely only on retrieved evidence, cite supporting passages and report insufficient evidence when the passages cannot support an answer. This policy applies to both retrieval methods. Direct Gemini questions remain unchanged.

Allowing the model to fill gaps from its own knowledge can hide failures in extraction, chunking or retrieval. Keep missed answers visible and check whether the retrieved passages support each claim. A strict instruction alone cannot guarantee grounding.

Defer consideration of the **Hybrid Prompt** until the overall project is nearing completion. At that point, use the experiments below to guide a fresh comparison of answer quality, unsupported claims and citation accuracy. Introducing Hybrid will require a separate decision.

## Alternatives

- Keyword search alone preserves simplicity but cannot test semantic retrieval.
- Hosted embeddings reuse a provider but add credentials, external transfer of paper text and repeated requests on CLI startup.
- Sentence Transformers offers more model experimentation but adds a larger training-capable runtime for this inference task.
- A vector index could reduce search work at scale. Exhaustive scoring is easier to inspect for five papers and avoids index maintenance.

## Consequences and evaluation

Each vector invocation pays for document encoding. The model has a 512-token input limit. Character counts cannot guarantee compliance. Check actual token lengths before encoding and report overflow. English retrieval does not establish Chinese query quality. Similarity also ranks unrelated passages. Evaluate evidence and abstention separately from ranking.

Use the [controlled comparison](../plans/v2/plan.md#evaluation) to measure source coverage, inspect page evidence and record runtime costs. Keep the keyword default even if the vector method wins on this small sample.

## Follow-up experiment · December 23, 2026

The [live V2 checks](../plans/v2/plan.md#live-gemini-checks) identified an answerable question where Gemini abstained despite relevant evidence. We tested whether changing the answer instructions could recover the answer without changing retrieval.

> How does DPR score question-passage pairs and how does Fusion-in-Decoder encode them?

We reconstructed the keyword prompt at commit `ff04d14` from the [frozen comparison question](../../tests/v2_questions.json). The original request was not logged. We checked the reconstructed prompt length (6,402 characters) and the five source locations in rank order. The follow-up used the same question and evidence block, `gemini-3.5-flash-lite` and a 1,024-token output limit. Only the instructions before the question changed in memory.

| Rank | PDF | Page | Passage |
| --- | --- | --- | --- |
| 1 | 2004.04906.pdf | 8 | 2 |
| 2 | 2004.04906.pdf | 8 | 3 |
| 3 | 2007.01282.pdf | 3 | 2 |
| 4 | 2007.01282.pdf | 4 | 3 |
| 5 | 2004.04906.pdf | 1 | 2 |

**Original run.** The evidence-only instructions produced the exact reply `Insufficient evidence in the local papers.`

**Follow-up run.** The revised instructions prioritized cited evidence, allowed clearly labeled background knowledge, permitted partial answers and prohibited unsupported attribution. Gemini answered both parts using passage [3]. It described DPR scoring as the dot product of question and passage vectors. It explained that FiD encodes each question, title and passage independently of other passages, then attends over the concatenated representations in the decoder. Passage [3] supports both explanations.

Gemini separately labeled its discussion of DPR training and FiD efficiency as outside knowledge. We did not independently verify those claims. The experiment inspected the raw API reply and did not exercise the CLI citation validator.

**Decision impact.** The evidence-only default remains unchanged. One response per prompt on a previously observed failure cannot establish causality or general improvement. Before adopting a new default, repeat both prompts on fresh answerable, partially supported and unrelated questions. Check missed answers, unsupported claims and false citations separately.

### Two negative cases with the same hybrid prompt

On December 23, 2026, we ran both negative cases from the [V2 question set](../../tests/v2_questions.json) once each with keyword retrieval, the revised instructions above and `gemini-3.5-flash-lite`. Both calls used the 1,024-token output limit. We inspected raw API replies before CLI citation validation.

#### What is the melting point of tungsten?

Keyword search returned zero passages. The standard CLI reported insufficient evidence without calling Gemini. For this experiment we sent an empty evidence section directly to Gemini.

> Based on the provided evidence, there is no information available regarding the melting point of tungsten (the Evidence section is empty).
>
> Using my own knowledge (supplementary information, not supported by the retrieved evidence): The melting point of tungsten is approximately 3,422 °C (6,192 °F). It is the highest melting point of all discovered chemical elements in pure form.

Gemini labeled the answer as outside knowledge and supplied no citations. Even if the CLI allowed an empty evidence section, its current citation validator would reject this uncited answer.

#### Who won the 1986 FIFA World Cup?

The original evidence-only run reported insufficient evidence. Keyword search returned four passages for the follow-up.

| Rank | PDF | Page | Passage | Keyword score |
| --- | --- | --- | --- | --- |
| 1 | 2310.11511.pdf | 24 | 3 | 4 |
| 2 | 2005.11401.pdf | 5 | 1 | 3 |
| 3 | 2005.11401.pdf | 7 | 4 | 2 |
| 4 | 2005.11401.pdf | 8 | 1 | 2 |

> Based on the provided evidence:
> * The retrieved evidence does not contain the answer to who won the 1986 FIFA World Cup. It only mentions that Mexico hosted the competition in 1986 [2]. Therefore, the evidence is insufficient to answer the question.
>
> *(Supplementary knowledge / outside information)*:
>
> According to general historical knowledge, **Argentina** won the 1986 FIFA World Cup, defeating West Germany in the final.

We checked passage [2]. It describes Mexico hosting the competition in 1986 and does not identify the winner. Gemini cited it only for the host and labeled the result of the final as outside knowledge.

**Interpretation.** Neither reply attributed the requested answer to a paper. We checked attribution, without independently verifying the supplementary facts. These two observations do not establish how reliably the model separates knowledge sources. The CLI still uses the evidence-only policy, including its empty-result and citation checks.
