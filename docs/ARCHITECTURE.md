# Architecture

## Components

`app.py` creates the Flask application, loads root `.env`, and exposes REST routes. It owns one `ProcessFlowEngine` and one `FlowMind` service in Flask extensions. `simulation/engine.py` is independent of Flask. It owns producer and consumer worker threads, buffer state, semaphores, a mutual-exclusion lock, process states, and a bounded event history. `assistant/flowmind.py` connects to Groq and validates model-proposed simulator actions. `templates/index.html` and `static/` implement the one-screen browser client.

```text
Browser (HTML/CSS/JS)
       | REST / JSON
       v
Flask routes (app.py) ---------> FlowMind client --------> Groq Chat Completions
       |                              |                       selected model
       v                              | bounded history + live snapshot
ProcessFlowEngine <------------------+ allowlisted engine operation
  producers / consumers
  empty, full, mutex
  FIFO buffer and event log
```

## State and synchronization

The engine uses `threading.BoundedSemaphore(capacity)` for `empty`, a zero-initialized counting semaphore for `full`, and a `threading.Lock` for the critical section. Worker threads acquire the appropriate count semaphore before entering the critical section. Producers append and signal `full`; consumers remove and signal `empty`. Semaphore waits use short timeouts so pause and shutdown remain responsive. Worker counts are bounded by configuration validation.

A condition variable protects lifecycle state, snapshots, event updates, and worker state transitions. The engine snapshot reports `empty` and `full` from the same buffer snapshot, so displayed values preserve the capacity invariant. Reset first signals worker shutdown and joins each worker with a bounded wait, then recreates the configured state.

## HTTP contract

The dashboard polls `GET /api/snapshot`. Control routes return a snapshot after applying the operation. Configuration accepts all supported fields and validates them before stopping and resetting the old engine state. Invalid settings return HTTP 400. A step while workers are active returns HTTP 409.

FlowMind receives only recent user/assistant turns and a fresh snapshot. A tool call can name only the `simulation_action` function. The server accepts only start, pause, resume, reset, step, and a bounded set of configuration fields. It does not execute model-generated code. The UI displays engine-confirmed outcomes separately from the model's explanatory text.

## Failure handling

The simulator has no dependency on Groq. Missing credentials, connection errors, provider timeouts, rate limits, and authentication failures become explicit API errors. Request timeouts are bounded. The client always clears its typing indicator in a `finally` block and offers retry after a failure.
