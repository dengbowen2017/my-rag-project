# Project Development Guide

## Project Goal

Build a Production Agentic RAG system from scratch. The primary goals are to learn system design, evolutionary architecture, and engineering practice. Follow the [project roadmap](doc/roadmap.md) from V0, a single LLM API call, through V11, a research assistant with an automated paper collection and agentic question answering.

Write all repository documentation in English, including roadmap updates, stage plans, and architecture decision records (ADRs).

## Development Principles

- Implement one roadmap stage at a time. Keep changes within the active stage and introduce middleware only when its stage requires it.
- Apply KISS, YAGNI, and SOLID in proportion to the current problem. Prefer straightforward, maintainable code. Introduce an abstraction when the current implementation needs it to isolate an external dependency, remove meaningful duplication, or support multiple implementations.
- Preserve existing user-facing behavior unless the approved stage calls for a change. Reuse working entry points and business logic as new interfaces are added.

## Stage Instructions

V1 is the active stage on `stage-v01`. Follow the [V1 implementation plan](doc/plans/v1/plan.md). Use the five local PDFs in `data/papers/`, extract text with pypdf, and rank passages in memory by keyword overlap. Preserve the filename and one-based PDF page number for every passage. Keep search independently usable without credentials or network access. Reuse the [native Gemini integration](doc/adr/0002-v0-native-gemini-api.md) for evidence-based answers and keep `.env` local.

Follow the [approved CLI design](doc/adr/0003-v1-local-pdf-retrieval.md). Keep the fixed questions and expected sources reproducible. Shared CI runs the retrieval tests. Confirm that the five-paper evaluation ran before recording V1 acceptance. Record live Gemini acceptance separately. Leave embeddings, automated downloads, Docling, and persistent indexes to their roadmap stages.

## Stage Branches and Milestones

- Start each stage from up-to-date `main` on a dedicated branch named `stage-vNN`. Use two digits, so V0 uses `stage-v00`, V1 uses `stage-v01`, and V11 uses `stage-v11`.
- Update this root `AGENTS.md` on the stage branch. Keep the project-wide rules and add or replace a `Stage Instructions` section with the stage identifier, scope, constraints, and a link to the stage plan. Use the branch name to identify the stage in progress. On `main`, the section describes the most recently merged stage. Milestone tags preserve earlier versions of the file.
- Open a pull request into `main`. Merge once all applicable CI checks pass, any required manual checks are recorded in the plan, and the stage meets its acceptance criteria. Wait for shared CI on the resulting `main` commit before tagging it.
- Create an annotated `vNN` tag on the exact commit that landed the stage in `main` and push that tag to GitHub. For example, completing `stage-v01` produces `v01`. The milestone workflow verifies that the tagged commit is in `main` and creates the corresponding GitHub Release.

### CI Responsibilities

- The [shared CI workflow](.github/workflows/ci.yml) runs on pushes to `main` and `stage-vNN` branches and on pull requests targeting `main`. It compiles tracked Python files, installs locked dependencies, checks the installed CLI, and runs the full credential-free test suite through unittest discovery.
- Reuse shared CI across stages. Add a separate workflow only when a concrete verification need, such as a different trigger or runner, warrants one. Name it for its responsibility and explain the need in the stage plan.
- Put lasting regression tests in the shared suite so they continue to run after the stage merges. Record live or credential-dependent checks in the stage plan.

The [milestone release workflow](.github/workflows/milestone-release.yml) delivers tagged snapshots through GitHub Releases. Add application deployment when a stage has an approved deployment target.

## Stage Plans

When implementation of a stage is requested, create its plan before changing application code. Store it directly in `doc/plans/<version>/plan.md`, using the lowercase version identifier. For example, the V0 plan belongs at `doc/plans/v0/plan.md`. Create plans as their stages begin and keep each completed plan at the same path as the historical record.

Each plan should cover the following items at a level of detail appropriate to the stage.

- **Goal and scope** — Link to the corresponding roadmap section. Describe what the user will be able to do, what is in scope, and what remains for later stages.
- **Starting point and approach** — Describe the existing behavior, the proposed changes, and how data will flow through the affected modules. List implementation steps in dependency order and identify assumptions and risks.
- **Decisions and approval** — Identify decisions that need approval and link to relevant ADRs. Capture any decisions already confirmed by the user.
- **Acceptance and verification** — Translate the roadmap criteria into concrete checks with inputs or fixtures, commands or steps, and expected results. Link the applicable CI workflows and identify checks that require credentials, external services, or a live model.
- **Completion record** — Record relevant changes from the original plan, actual results and observations, and any checks still pending. Mark the plan complete once its acceptance criteria are met.

## Architecture Decisions and Approval

Before introducing or replacing a service, middleware component, or major dependency, or changing a core module boundary, data flow, persistence strategy, or public interface, explain the following in the stage plan or a draft ADR.

1. What limitation exists in the current system?
2. Why does the current stage need this change?
3. What alternatives are viable, including keeping the current design?
4. What complexity, operating cost, or failure modes does the proposed change add?
5. What check will show whether the change delivers the intended value?

Obtain user confirmation before implementing an architectural decision. A confirmed stage proposal covers the decisions it explicitly includes. Proceed with implementation details, local fixes, tests, and documentation inside that approved scope. If implementation reveals a material architectural change, update the plan, explain the impact, and seek confirmation before making that change.

Record significant decisions in `doc/adr/`. Include the context, alternatives, decision, consequences, status, and how the decision will be evaluated. Link the ADR from the stage plan once it exists.

## Implementation and Verification

1. Read the active roadmap section and inspect the relevant code and existing plans or ADRs.
2. Create the stage branch, update its `AGENTS.md` instructions, and write the stage plan. Present the proposed approach and resolve any required architectural approvals.
3. Implement the smallest complete change for the stage. Write or update tests for the new behavior and relevant failure cases. Reuse shared CI for automated checks.
4. Run the relevant tests and acceptance checks through the stage's normal entry points. From V1 onward, maintain a fixed set of questions and expected sources so retrieval and answer quality can be compared across versions.
5. Update the stage plan with the results and update usage documentation when setup or behavior changes. Keep the final plan in its original archive path. Merge through a pull request and tag the milestone as described above before moving to the next stage.

## Testing Principles

- Protect observable behavior and explicit requirements. Avoid matching entire SDK objects, incidental output formatting, or exact wording unless the contract requires it.
- Use small, deterministic fixtures to test core logic independently of file formats, networks, and external services.
- Keep focused integration tests for important workflows and module boundaries. Mock external calls in offline tests and verify live behavior separately.
- Choose cases that catch distinct regressions. Keep test setup proportional to the behavior under test and avoid duplicating third-party library tests.
- Favor maintainable checks over test counts or coverage targets. Keep questions used to tune retrieval separate from independent quality evaluation.

## Learning and Reporting

At the end of a stage, explain the key module responsibilities, how data moves through the system, why the design was chosen, and which trade-offs or risks matter at this stage. Distinguish verified behavior from assumptions. Report the checks actually run, their outcomes, and anything still unverified. Identify mocked checks separately from live integration tests, and use measured data for any performance claims.
