
import time
from azure_uploader import process_pending_batch



def calculate_retry_delay(
    consecutive_failures,
    base_seconds=5,
    max_seconds=300
):
    """Calculate an exponential retry delay in seconds."""

    if (
        isinstance(consecutive_failures, bool)
        or not isinstance(consecutive_failures, int)
        or consecutive_failures < 0
    ):
        raise ValueError(
            "consecutive_failures must be a non-negative integer"
        )

    if not (0 < base_seconds <= max_seconds):
        raise ValueError("Invalid retry delay settings")

    # No failures: no backoff required.
    if consecutive_failures == 0:
        return 0

    # First failure: wait base_seconds.
    delay = base_seconds

    # Double the delay after each additional failure.
    for _ in range(consecutive_failures - 1):
        delay = min(delay * 2, max_seconds)

        if delay >= max_seconds:
            break

    return delay



def run_retry_scheduler(
    batch_size=10,
    poll_seconds=5,
    max_cycles=None
):
    """Periodically process pending messages with exponential backoff."""

    if (
        isinstance(batch_size, bool)
        or not isinstance(batch_size, int)
        or batch_size < 1
    ):
        raise ValueError("batch_size must be a positive integer")

    if (
        isinstance(poll_seconds, bool)
        or not isinstance(poll_seconds, int)
        or poll_seconds < 1
    ):
        raise ValueError("poll_seconds must be a positive integer")

    if max_cycles is not None and (
        isinstance(max_cycles, bool)
        or not isinstance(max_cycles, int)
        or max_cycles < 1
    ):
        raise ValueError("max_cycles must be a positive integer or None")

    consecutive_failures = 0
    cycles = 0

    while max_cycles is None or cycles < max_cycles:

        # Step 1: Process a batch.
        result = process_pending_batch(limit=batch_size)
        cycles += 1

        print(f"\n--- Scheduler Cycle {cycles} ---")
        print("Selected:", result["selected"])
        print("Delivered:", result["delivered"])
        print("Not confirmed:", result["not_confirmed"])

        # Step 2: Stop on authentication failure.
        if result["stop_reason"] == "authentication":
            print("Scheduler stopped: authentication failure.")

            return {
                "cycles": cycles,
                "stop_reason": "authentication"
            }

        # Step 3: Calculate the next waiting period.
        if result["not_confirmed"] > 0:
            consecutive_failures += 1

            delay = calculate_retry_delay(
                consecutive_failures,
                base_seconds=poll_seconds,
                max_seconds=300
            )

        else:
            consecutive_failures = 0
            delay = poll_seconds

        # Step 4: Stop if the test cycle limit is reached.
        if max_cycles is not None and cycles >= max_cycles:
            break

        # Step 5: Wait before the next batch.
        print(f"Next cycle in {delay} seconds.")
        time.sleep(delay)

    return {
        "cycles": cycles,
        "stop_reason": "max_cycles_reached"
    }
