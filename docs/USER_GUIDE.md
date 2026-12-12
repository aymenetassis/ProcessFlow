# User guide

## Start the application

Install dependencies with `python -m pip install -r requirements.txt` and run `python app.py`. Open `http://127.0.0.1:5000` in a browser. FlowMind needs internet access and a privately configured Groq key; the simulator does not.

## Read the dashboard

Producers appear on the left and consumers on the right. The center buffer displays one cell per available slot. Filled cells show the item number. Process labels show RUNNING, WAITING, BLOCKED, or IDLE based on backend thread states. Live statistics and semaphore counters update from the same API snapshot. The event list contains recent engine events.

## Operate the simulation

- **Start:** create the configured producer and consumer workers.
- **Pause:** suspend worker progress while preserving buffer contents.
- **Resume:** allow paused workers to continue.
- **Step:** when stopped, perform one synchronous real operation. The demo cycle fills the buffer, then drains it.
- **Reset:** stop workers and clear buffer and totals.
- **Configure:** set producer count, consumer count, buffer capacity, and operation delays. Applying configuration stops and resets the engine safely.

Inputs are validated by the server. Counts range from one to eight. Capacity ranges from two to twelve. Delays range from 0.15 to 10 seconds.

## Ask FlowMind

Select the assistant button in the bottom-right corner. Ask a general OS question or ask about the current buffer and process states. You can use natural language to start, pause, resume, reset, step, or change supported settings. For a configuration update, the engine resets safely; FlowMind states this in its result. If the provider request fails, use Retry or continue with the simulator.
