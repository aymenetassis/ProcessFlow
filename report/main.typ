// ProcessFlow university report; editable Typst source.
#import "report-theme.typ": report-accent, report-theme
#import "@preview/glossarium:0.5.10": make-glossary, register-glossary, print-glossary, gls

#show: report-theme.with(
  title: "ProcessFlow — Interactive Operating Systems Synchronization Simulator",
  author: "TASSIS AYMENE and HAISSAM IBRAHIM",
  rhythm: "report",
  running-header: true,
)
#set text(lang: "en", region: "us")

#page(margin: (top: 22%, x: 2.2cm), numbering: none, header: none)[
  #align(center)[
    #image("report-logo.svg", width: 22mm)
    #v(1.2em)
    #text(size: 27pt, weight: "bold", fill: report-accent)[ProcessFlow]
    #v(0.4em)
    #text(size: 15pt, weight: "medium")[Interactive Operating Systems Synchronization Simulator with an Integrated AI Assistant]
    #v(0.5em)
    #text(size: 11pt, fill: report-accent)[Understand. Synchronize. Control.]
    #v(1em)
    #text(size: 13pt, fill: luma(90))[Operating Systems II — University Project]
    #v(2em)
    #line(length: 42%, stroke: 0.8pt + report-accent)
    #v(2em)
    #text(size: 13pt, weight: "bold")[TASSIS AYMENE]
    #v(0.4em)
    #text(size: 13pt, weight: "bold")[HAISSAM IBRAHIM]
    #v(1.5em)
    #text(size: 11pt)[Université Dr Yahia Farès de Médéa]
    #v(0.3em)
    #text(size: 11pt)[Academic Year 2026–2027]
    #v(2.5em)
    #text(size: 10pt, fill: luma(100))[Designed and developed by TASSIS AYMENE & HAISSAM IBRAHIM]
    #v(0.4em)
    #text(size: 9pt, fill: luma(110))[FlowMind is the integrated AI assistant]
  ]
]

#page(numbering: none, header: none)[#outline(title: [Contents], indent: 1.5em)]
#counter(page).update(1)

#show: make-glossary
#let terms = (
  (key: "bounded", short: "bounded buffer", long: "bounded buffer", description: "A shared queue with a fixed maximum capacity."),
  (key: "semaphore", short: "semaphore", long: "semaphore", description: "A synchronization primitive that controls access through permits."),
  (key: "mutex", short: "mutex", long: "mutual-exclusion lock", description: "A lock that admits one thread into a protected region at a time."),
  (key: "critical", short: "critical section", long: "critical section", description: "Code that reads or modifies shared state and requires protection."),
  (key: "race", short: "race condition", long: "race condition", description: "A correctness failure caused by uncontrolled timing of concurrent operations."),
  (key: "underflow", short: "underflow", long: "buffer underflow", description: "An invalid removal attempt when a buffer contains no items."),
  (key: "overflow", short: "overflow", long: "buffer overflow", description: "An invalid insertion attempt when a bounded buffer has no free slot."),
  (key: "fifo", short: "FIFO", long: "first-in, first-out", description: "Queue order in which the earliest inserted item is removed first."),
)
#register-glossary(terms)

= Introduction

ProcessFlow is an educational application for the classical producer–consumer synchronization problem. It combines a Python threaded simulation, a live browser dashboard, and FlowMind, an integrated conversational assistant. The interface displays the actual backend buffer, worker states, semaphore counts, totals, and event history.

This report describes the implementation created for Operating Systems II. It focuses on the synchronization algorithm, safe lifecycle operations, the Flask API, the user interface, assistant controls, and the tests that were run.

= Problem statement and objectives

Multiple processes share a finite queue. Producers add items and consumers remove them. Uncoordinated access can attempt to insert into a full buffer, remove from an empty buffer, or corrupt shared state. The assignment requires synchronization that prevents these cases while making the operation visible to students.

The project has four objectives: implement real producer and consumer threads; protect the shared queue with counting semaphores and mutual exclusion; expose controllable state through a compact visual dashboard; and provide an assistant that can explain operating-system concepts and issue only validated simulator actions.

= Producer–Consumer model

A producer generates a uniquely numbered item and appends it to a FIFO queue. A consumer removes the oldest item. The queue is a #gls("bounded") with capacity N. Multiple worker threads can run at once, so the engine must coordinate access to each shared-state mutation.

The engine maintains the accounting relation `produced − consumed = items in buffer`. A second relation, `empty + full = capacity`, describes available and occupied slots. The snapshot API derives the displayed semaphore counts from the same captured buffer state.

#figure(image("sync-diagram.svg", width: 100%), caption: [Producer and consumer threads coordinated around a shared bounded buffer.])

= Semaphore algorithm and correctness

The simulation uses three synchronization primitives. `empty` begins at N and represents available slots. `full` begins at zero and represents items available to consume. `mutex` is a binary lock for the buffer’s #gls("critical") and related counters.

```text
Producer:
  wait(empty)
  wait(mutex)
  insert(item)
  signal(mutex)
  signal(full)

Consumer:
  wait(full)
  wait(mutex)
  remove(item)
  signal(mutex)
  signal(empty)
```

The engine uses Python `threading.BoundedSemaphore` for `empty`, `threading.Semaphore` for `full`, and `threading.Lock` for `mutex`. A producer cannot enter the insertion path without acquiring an empty-slot permit. A consumer cannot enter the removal path without acquiring a full-slot permit. The lock serializes modifications to the deque, counters, and item identifiers. These rules prevent #gls("overflow"), #gls("underflow"), and a #gls("race").

The critical section is deliberately short. Worker threads use timed semaphore waits so that pause and shutdown requests can be observed. Worker counts are bounded from one to eight. Reset signals shutdown, joins workers, and recreates the state. Applying new configuration stops the old worker group and resets the buffer before replacing its capacity.

= System architecture and implementation

The Flask application in `app.py` owns one engine and one assistant service. The simulation engine is independently implemented in `simulation/engine.py`. The assistant integration and its action allowlist are in `assistant/flowmind.py`. The browser uses HTML, CSS, and JavaScript. It reads JSON snapshots and sends JSON control requests to REST routes.

The engine supports Start, Pause, Resume, Reset, Step Forward, and configuration changes. Step Forward runs one synchronous engine operation while workers are stopped. Its repeatable demonstration cycle fills the buffer, then drains it. The operation uses the same semaphores and mutex as threaded execution; it is not an animation-only control.

The snapshot includes buffer contents, capacity, occupancy, available and occupied counts, produced and consumed totals, process states, configuration, and recent events. Worker threads and configuration sizes are bounded. Inputs are checked on the server before changing engine state.

= Interface and FlowMind

The dashboard places producers on the left, the bounded buffer in the center, and consumers on the right. Every slot is drawn separately. Occupied slots contain the item number. Process state labels distinguish RUNNING, WAITING, BLOCKED, and IDLE. Live totals, semaphore explanations, and a short event log accompany the visualization. The interface includes concise labels for semaphores, the critical section, and mutual exclusion.

FlowMind uses Groq’s official Chat Completions endpoint with the fixed model `openai/gpt-oss-120b`. It receives at most twelve recent user and assistant turns and the current simulation snapshot. A persistent browser preference selects English, French, Arabic, or Kurdish Sorani. Every request carries the locale, and the backend prompt explicitly overrides the language of the message and earlier turns. Arabic and Sorani messages use right-to-left layout. Groq’s model documentation lists function/tool use and JSON-schema capability. The implementation uses function calling for controls; the Groq documentation says tool use and structured-output mode are not currently combined in one request.

The model can propose only the `simulation_action` function. The backend checks action names, configuration keys, numeric values, and engine constraints. It performs the operation directly and reports confirmation only after calling the engine. FlowMind configuration changes are refused while workers are running or paused because applying a configuration clears the buffer. The browser never receives the API key. The simulator remains available when FlowMind has no key or the provider is unreachable.

FlowMind needs a valid private Groq credential, internet access, model availability, and remaining quota. This build does not include or redistribute a live credential. No live Groq conversation was performed for this report. Provider outcomes are covered with mocks in the automated tests.

= Testing methodology and results

The test suite contains 31 automated tests. It covers deterministic insertions and removals, capacity limits, concurrent producers and consumers, semaphore-count consistency, pause and resume, reset, safe configuration, rejected settings, REST controls, conversation history and snapshot context, allowlisted actions, selected-language system instructions across repeated turns, locale forwarding and switching, active-configuration denial, missing credentials, malformed tool payloads, localized provider errors, and timeouts, rate limits, and authentication rejection. Groq responses are mocked; tests do not claim a live provider call.

The V2 local run completed with *31 passed*. Browser checks exercised the dashboard in Chromium, confirmed no horizontal overflow at a 390-pixel viewport, checked language persistence after reload, and inspected RTL/LTR direction across repeated requests in all four locales. The browser suite captured the application in five states. A live Groq key was unavailable, so no real multilingual model replies were verified and the assistant screenshots show the returned error rather than a fabricated answer.

= Application screenshots

#figure(image("01-main-dashboard.png", width: 100%), caption: [Main dashboard with process map, buffer cells, controls, statistics, semaphores, and event log.])
#figure(image("02-running-simulation.png", width: 100%), caption: [Running simulation. Items, totals, and events reflect the live Python engine.])
#pagebreak()
#figure(image("03-synchronization-details.png", width: 100%), caption: [Full buffer with blocked producers. The displayed `empty` count is zero and `full` equals capacity.])
#figure(image("04-flowmind-chat.png", width: 100%), caption: [FlowMind conversation attempt. The backend reports that no local Groq key is configured.])
#pagebreak()
#figure(image("05-flowmind-control.png", width: 100%), caption: [Natural-language start request. No action was executed because FlowMind could not reach Groq without a key.])

= Limitations

FlowMind depends on external service availability and requires an operator-provided private key. The current test suite validates provider error handling with mocks rather than a live API call. Thread scheduling in continuous mode is nondeterministic by design; the stopped-state step operation provides a reproducible demonstration sequence. The application is an educational simulator, not a real process scheduler or production message queue.

= Conclusion

ProcessFlow makes the bounded-buffer problem observable using real Python threads, counting semaphores, and mutual exclusion. The dashboard reports backend state, and the deterministic step control applies a genuine engine operation. FlowMind adds explanations and restricted natural-language control without granting the model arbitrary access to the host. Automated tests passed locally. Live AI use remains dependent on a privately configured Groq key and internet access.

= Glossary
#print-glossary(terms, show-all: true, disable-back-references: true)

= References

- Groq, “GPT-OSS 120B.” #link("https://console.groq.com/docs/model/openai/gpt-oss-120b")[console.groq.com/docs/model/openai/gpt-oss-120b].
- Groq, “Tool Use.” #link("https://console.groq.com/docs/tool-use/overview")[console.groq.com/docs/tool-use/overview].
- Groq, “Structured Outputs.” #link("https://console.groq.com/docs/structured-outputs")[console.groq.com/docs/structured-outputs].
- Python Software Foundation, “threading — Thread-based parallelism.” #link("https://docs.python.org/3/library/threading.html")[docs.python.org/3/library/threading.html].
