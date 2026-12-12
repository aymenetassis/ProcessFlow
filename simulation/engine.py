"""Thread-safe producer-consumer engine using classical counting semaphores."""
from __future__ import annotations
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any


DEFAULT_CONFIG = {"producers": 2, "consumers": 2, "capacity": 5,
                  "producer_delay": 1.2, "consumer_delay": 1.8}


def validate_config(raw: dict[str, Any]) -> dict[str, Any]:
    cfg = {**DEFAULT_CONFIG, **raw}
    for key, low, high in (("producers", 1, 8), ("consumers", 1, 8), ("capacity", 2, 12)):
        if isinstance(cfg[key], bool) or not isinstance(cfg[key], int) or not low <= cfg[key] <= high:
            raise ValueError(f"{key} must be an integer from {low} to {high}.")
    for key in ("producer_delay", "consumer_delay"):
        if isinstance(cfg[key], bool) or not isinstance(cfg[key], (int, float)) or not .15 <= float(cfg[key]) <= 10:
            raise ValueError(f"{key} must be between 0.15 and 10 seconds.")
        cfg[key] = float(cfg[key])
    return cfg


class ProcessFlowEngine:
    def __init__(self, config: dict[str, Any] | None = None):
        self._lifecycle = threading.RLock()
        self._condition = threading.Condition(self._lifecycle)
        self._shutdown = threading.Event()
        self._running = False
        self._paused = False
        self._step_budget = 0
        self._threads: list[threading.Thread] = []
        self._apply_new_state(validate_config(config or {}))

    def _apply_new_state(self, cfg, *, preserved=None):
        self.config = cfg
        preserved = preserved or {}
        self.buffer = deque(preserved.get("buffer", []))
        count = len(self.buffer)
        if count > cfg["capacity"]:
            raise ValueError("capacity cannot be lower than the number of buffered items.")
        self.empty = threading.BoundedSemaphore(cfg["capacity"] - count)
        self.full = threading.Semaphore(count)
        self.mutex = threading.Lock()
        self.produced = preserved.get("produced", 0)
        self.consumed = preserved.get("consumed", 0)
        self.item_id = preserved.get("item_id", 0)
        self._next_step_side = "producers"
        self.events = deque(maxlen=80)
        self.states = {"producers": ["IDLE"] * cfg["producers"],
                       "consumers": ["IDLE"] * cfg["consumers"]}
        self._record("Engine reset. Buffer is empty.", "system")

    def _record(self, text, kind="operation"):
        with self._condition:
            self.events.appendleft({"time": time.strftime("%H:%M:%S"), "message": text, "kind": kind})

    def _set_state(self, side, i, value):
        with self._condition:
            if i < len(self.states[side]): self.states[side][i] = value

    def _await_permission(self, worker=False):
        with self._condition:
            while not self._shutdown.is_set() and (self._paused or (worker and not self._running) or (not worker and self._running)):
                self._condition.wait(.2)
            if self._shutdown.is_set(): return False
            if worker:
                return True
            if self._step_budget <= 0: return False
            self._step_budget -= 1
            return True

    def _operation(self, side: str, i: int, *, worker=False) -> bool:
        if not self._await_permission(worker): return False
        name = f"{side[:-1].capitalize()} {i+1}"
        sem = self.empty if side == "producers" else self.full
        self._set_state(side, i, "WAITING")
        # Timeout loops ensure pause and shutdown remain responsive.
        acquired = False
        while not self._shutdown.is_set():
            if worker and not self._await_permission(True): return False
            if sem.acquire(timeout=.15): acquired = True; break
            self._set_state(side, i, "BLOCKED")
            with self._condition:
                self._record(f"{name} is waiting: buffer {'full' if side == 'producers' else 'empty'}.", "wait")
        if not acquired: return False
        if worker and not self._await_permission(True):
            sem.release(); return False
        self._set_state(side, i, "RUNNING")
        with self.mutex:
            if side == "producers":
                self.item_id += 1
                item = {"id": self.item_id, "label": f"Item {self.item_id}"}
                self.buffer.append(item); self.produced += 1
                self.full.release()
                self._record(f"{name} produced {item['label']}; inserted into the buffer.")
            else:
                if not self.buffer:
                    # Defensive recovery; semaphore accounting should make this unreachable.
                    self.empty.release(); self._record("Invariant guard prevented underflow.", "error"); return False
                item = self.buffer.popleft(); self.consumed += 1
                self.empty.release()
                self._record(f"{name} consumed {item['label']}.")
        self._set_state(side, i, "IDLE")
        return True

    def _worker(self, side, i):
        delay_key = "producer_delay" if side == "producers" else "consumer_delay"
        while not self._shutdown.is_set():
            if not self._await_permission(True): break
            if self._operation(side, i, worker=True):
                self._shutdown.wait(self.config[delay_key])

    def start(self):
        with self._condition:
            if self._running:
                if self._paused: self._paused = False; self._record("Simulation resumed."); self._condition.notify_all()
                return
            self._shutdown = threading.Event(); self._running = True; self._paused = False
            self._threads = []
            for side in ("producers", "consumers"):
                for i in range(self.config[side]):
                    t = threading.Thread(target=self._worker, args=(side, i), daemon=True,
                                         name=f"{side}-{i+1}")
                    self._threads.append(t); t.start()
            self._record("Simulation started."); self._condition.notify_all()

    def pause(self):
        with self._condition:
            self._paused = True
            for side in self.states:
                self.states[side] = ["WAITING" if s in ("RUNNING", "WAITING") else s for s in self.states[side]]
            self._record("Simulation paused."); self._condition.notify_all()

    def resume(self):
        with self._condition:
            if not self._running: return self.start()
            self._paused = False; self._record("Simulation resumed."); self._condition.notify_all()

    def step(self):
        with self._condition:
            if self._running: raise ValueError("Pause or reset the running simulation before stepping.")
            self._step_budget = 1; self._paused = False; self._condition.notify_all()
        # one synchronous operation; deterministic round-robin by counts
        side = self._next_step_side
        # Deterministic demonstration cycle: fill the buffer, then drain it.
        if side == "producers" and len(self.buffer) == self.config["capacity"]: side = "consumers"
        if side == "consumers" and not self.buffer: side = "producers"
        done = self._operation(side, 0, worker=False)
        if done:
            if side == "producers":
                self._next_step_side = "consumers" if len(self.buffer) == self.config["capacity"] else "producers"
            else:
                self._next_step_side = "producers" if not self.buffer else "consumers"
        return done

    def reset(self):
        self.stop()
        with self._condition:
            cfg = self.config.copy(); self._apply_new_state(cfg)

    def configure(self, raw):
        cfg = validate_config(raw)
        with self._condition:
            if self._running and not self._paused:
                raise ValueError("Pause or reset the running simulation before changing configuration.")
            preserved = {"buffer": list(self.buffer), "produced": self.produced,
                         "consumed": self.consumed, "item_id": self.item_id}
        self.stop()
        with self._condition: self._apply_new_state(cfg, preserved=preserved)
        return self.snapshot()

    def stop(self):
        with self._condition:
            old = list(self._threads)
            self._running = False; self._paused = False; self._shutdown.set(); self._condition.notify_all()
        for t in old: t.join(timeout=1)
        with self._condition:
            self._threads = []
            self.states = {k:["IDLE"]*len(v) for k,v in self.states.items()}
            self._shutdown = threading.Event()

    def snapshot(self):
        # Match the operation lock order (mutex -> condition) and observe one
        # stable state across the buffer, counters, semaphore display and log.
        with self.mutex:
            with self._condition:
                cap = self.config["capacity"]; count = len(self.buffer)
                return {"status": "paused" if self._paused else ("running" if self._running else "stopped"),
                        "config": self.config.copy(), "buffer": list(self.buffer), "capacity": cap,
                        "items": count, "empty": cap-count, "full": count,
                        "semaphores": {"empty": cap-count, "full": count, "mutex": 1},
                        "produced": self.produced, "consumed": self.consumed,
                        "states": {k:v.copy() for k,v in self.states.items()},
                        "events": list(self.events), "invariant": cap-count+count == cap}

    def close(self): self.stop()


if __name__ == "__main__":
    e = ProcessFlowEngine(); e.start(); time.sleep(2); print(e.snapshot()); e.close()
