# ADR 0005 · Synchronous local web service

**Status** — Accepted for [V3](../plans/v3/plan.md). The asynchronous alternative is deferred.

## Context

The CLI owns retrieval, model calls and printing. Browser clients need structured results and consistent failure handling. V2 measured roughly 13 seconds for a full document embedding pass. The current reader, CPU encoder and Gemini client all block. One local user needs a completed response with validated references. We have no measured concurrent throughput requirement.

## Decision

Use one Uvicorn worker with ordinary FastAPI def handlers and Pydantic at the HTTP boundary. Gradio calls POST /ask synchronously over loopback. The CLI and API share Python orchestration and citation validation. Direct CLI calls remain independent of the server. Keep one corpus snapshot per server process and cache the encoder after initialization and document vectors after successful ranking. A failed query can reuse the initialized encoder on retry. Serialize encoder access, release the lock before generation and keep request data local.

Each caller waits for one result. FastAPI can dispatch blocking handlers to worker threads, so one process can still receive overlapping requests. A lifecycle hook prepares the corpus before accepting traffic. Only the server reads Gemini settings for browser queries.

## Alternatives and consequences

Calling the CLI as a subprocess would duplicate initialization and require parsing terminal output. Calling retrieval directly from Gradio would bypass the public contract. Rebuilding embeddings on each request avoids cache coordination but repeats expensive work. The chosen design uses memory per worker, requires restart for PDF changes and makes the first vector request slower. Slow provider calls occupy threads until completion or timeout. A disconnected browser does not guarantee cancellation of inference.

## Deferred asynchronous architecture

If concurrent users spend significant time waiting for network I/O, measure queue time, p95 latency, throughput, memory and provider limits first. Compare identical warm workloads with a delayed fake provider and a real CPU encoder. Separate time waiting for the encoder lock from provider latency.

A future path would use an async Gradio callback and a reusable async HTTP client, an async FastAPI endpoint and an awaitable Gemini client managed by application lifespan. Await network I/O end to end. Keep blocking PDF parsing and CPU inference off the event loop using a bounded worker pool. Maintain a single owner for encoder initialization and access. Avoid holding a thread lock across an await. Apply bounded concurrency, deadlines and cancellation at each boundary, close clients on shutdown and test disconnects, overload and recovery. Cancelling an await may leave already running thread work in flight.

Changing a handler to async def while directly invoking the synchronous SDK would block the event loop. Async I/O alone cannot accelerate CPU encoding. Preserve the completed JSON response and citation validation. Streaming and durable background jobs would require separate contracts and decisions.

## Evaluation

Verify CLI parity, one corpus load, one successful encoding under concurrent first use, isolation of results, failure recovery and browser feedback. Reconsider asynchronous I/O only if measurements show contention from blocking network calls and a prototype improves concurrent latency without breaking those checks.
