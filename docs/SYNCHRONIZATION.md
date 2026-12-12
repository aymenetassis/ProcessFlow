# Producer–Consumer synchronization

## Problem

Producer processes generate values and add them to a shared queue. Consumer processes remove values. The queue has a fixed capacity. Without coordination, producers could overwrite full storage, consumers could read from an empty queue, or concurrent accesses could corrupt shared state.

## Semaphores and critical section

The engine uses three semaphores. `empty` begins at the buffer capacity and counts free slots. `full` begins at zero and counts occupied slots. `mutex` is a binary lock around the shared queue and counters. A thread that cannot acquire `empty` or `full` waits without entering the critical section.

```text
Producer: wait(empty); wait(mutex); insert(item); signal(mutex); signal(full)
Consumer: wait(full);  wait(mutex); remove(item); signal(mutex); signal(empty)
```

The Python implementation uses `threading.BoundedSemaphore` for free slots, `threading.Semaphore` for occupied items, and `threading.Lock` for mutual exclusion. Worker waits are timed so a pause or shutdown request can be observed promptly.

## Correctness properties

A producer must acquire one free-slot permit before appending. Therefore, it cannot insert when the queue has no space. A consumer must acquire one occupied-item permit before removal. Therefore, it cannot remove from an empty queue. The mutex ensures that only one thread mutates the queue and counters at a time.

At every stable snapshot, `empty + full = capacity`. Also, `produced - consumed = items in buffer`. Buffer length stays in the interval from zero to capacity. The application tests these properties under multiple concurrent producers and consumers.

The displayed `mutex` value is 1 when the snapshot is outside the short critical section and 0 while the critical section is held. The protected critical section is deliberately small: it only mutates shared buffer state and counters.
