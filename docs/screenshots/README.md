# Browser screenshots

These are genuine 1920×1080 Chromium captures from the refreshed ProcessFlow app running against its Flask backend.

1. `01-main-dashboard.png` — Dashboard, bounded buffer, controls, and live statistics.
2. `02-running-simulation.png` — Live threaded execution with items and event history.
3. `03-synchronization-details.png` — Full-buffer state and waiting producers.
4. `04-flowmind-chat.png` — Real chat request and the server's honest provider-unavailable response.
5. `05-flowmind-control.png` — Real natural-language control attempt; no action is reported without backend confirmation.

The browser tests also verify locale persistence, direction attributes, and repeated requests in English, French, Arabic, and Kurdish Sorani. Since no private Groq key is configured, these checks exercise localized unavailable-state messages, not live multilingual model responses. See `../AI_CONFIGURATION.md` for private setup.
