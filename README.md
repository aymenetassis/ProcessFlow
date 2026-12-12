# ProcessFlow

**ProcessFlow — Interactive Operating Systems Synchronization Simulator with an Integrated AI Assistant** is a student-developed teaching tool for the bounded-buffer Producer–Consumer problem. FlowMind is its integrated conversational Operating Systems tutor.

## Requirements

- Python 3.11 or newer
- Internet access only for FlowMind
- A private Groq API key for FlowMind; the simulator works without it

## Install and run

From the extracted project directory:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

Set `GROQ_API_KEY` in the local `.env` file to an individually provisioned key. The project includes only an empty value. Do not share that file or commit it. Start the application with `python app.py`, then open http://127.0.0.1:5000. Use `run.sh` on macOS/Linux or `run.bat` on Windows as a convenience.

## What the simulator demonstrates

Multiple producer and consumer threads share a fixed-capacity FIFO buffer. Producers acquire the `empty` counting semaphore and then `mutex`, append an item, release `mutex`, and signal `full`. Consumers acquire `full` and then `mutex`, remove an item, release `mutex`, and signal `empty`. This preserves `produced - consumed = items in buffer` and `empty + full = capacity`.

The dashboard shows process states, buffer slots, counts, and a recent event log from the actual backend state. Start, pause, resume, reset, and configuration changes operate on the Python engine. Step Forward is deterministic: it fills the buffer, drains it, and repeats. Configuration changes safely stop the workers and reset the buffer. Validated bounds are one to eight producers and consumers, capacity two to twelve, and delays from 0.15 to 10 seconds.

## FlowMind

FlowMind calls the official Groq Chat Completions API from the local Flask process, using exactly `openai/gpt-oss-120b`. The backend sends a bounded conversation history and the current simulator snapshot. Model-proposed controls use a narrow function schema. The server independently validates each control, applies it through the engine, and reports success only after the engine confirms it. FlowMind configuration changes are refused while the simulation is running or paused because applying a configuration clears the buffer. The model cannot run arbitrary code.

The language picker supports English, French, Arabic, and Kurdish Sorani. It persists in browser local storage and is sent with every chat request. The backend instructs the model to use the selected language regardless of the message or conversation history. Arabic and Sorani messages use right-to-left direction. Provider errors and action results are localized by the backend.

The selected model's current availability, tool support, and strict JSON-schema support are documented by Groq: [model page](https://console.groq.com/docs/model/openai/gpt-oss-120b), [tool use](https://console.groq.com/docs/tool-use/overview), and [structured outputs](https://console.groq.com/docs/structured-outputs). The implementation uses function/tool calling, not structured response mode, because Groq documents that structured output mode and tool use cannot be combined in one request.

The API credential must be privately supplied by the operator. Anyone with access to a copy of a credential-bearing archive could use the account quota; this project therefore does not ship a live key. The credential included in the build request was not copied because it was exposed in the prompt. If it was active, revoke it and provision a new key privately. If a key is absent, invalid, rate-limited, or the service times out, the application returns a readable error and keeps the simulator operational.

## Project layout

```text
app.py                 Flask application and REST endpoints
simulation/engine.py   Threaded synchronization engine
assistant/flowmind.py  Groq integration and safe action allowlist
templates/             Single-screen dashboard
static/                CSS, JavaScript, original SVG logos
tests/                  Automated simulation, API, and AI tests
docs/                  Architecture, user guide, synchronization notes
report/                 Editable Typst source and generated PDF
```

## API

`GET /api/snapshot` returns the current state. `POST /api/start`, `/pause`, `/resume`, `/reset`, and `/step` operate the simulation. `POST /api/config` validates and applies a full configuration. `POST /api/chat` accepts `{ "message": "...", "history": [], "language": "en" }`; `language` may be `en`, `fr`, `ar`, or `ku` and defaults to English if absent or invalid.

## Tests

Run `pytest -q`. The pre-V2 baseline completed with **19 passed**. The final V2 run completed with **31 passed**. Tests cover deterministic and concurrent engine operations, API and safe-action behavior, explicit prompt-language instructions across consecutive requests, locale forwarding and switching, active-configuration denial, and localized provider errors. `python scripts/browser_qa.py` runs Chromium checks and captures five screenshots. The latest run found no JavaScript errors or 390-pixel horizontal overflow. Live Groq responses are not tested without a privately configured key.

## Credits

Designed and developed by **TASSIS AYMENE & HAISSAM IBRAHIM**. Operating Systems II — University Project. Academic Year 2026–2027. Université Dr Yahia Farès de Médéa.
