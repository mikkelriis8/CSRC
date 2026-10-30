import time
import unittest
from threading import Event, Lock

from CSRC.scheduler import Scheduler


class SchedulerTests(unittest.TestCase):
    def test_callback_runs_periodically(self):
        called = Event()
        count = 0
        lock = Lock()
        
        def callback() -> None:
            nonlocal count
            with lock:
                count += 1
                if count >= 2:
                    called.set()

        scheduler = Scheduler(0.01, callback, name="test-scheduler")

        try:
            scheduler.start()
            self.assertTrue(called.wait(timeout=0.5))
        finally:
            scheduler.stop()

        with lock:
            self.assertGreaterEqual(count, 2)
    
           
    def test_stop_prevents_future_callbacks(self):
        count = 0
        lock = Lock()
        
        def callback() -> None:
            nonlocal count
            with lock:
                count += 1

        scheduler = Scheduler(0.01, callback, name="test-scheduler")
        scheduler.start()
        time.sleep(0.05)
        scheduler.stop()

        with lock:
            count_after_stop = count

        time.sleep(0.05)

        with lock:
            self.assertEqual(count_after_stop, count)
            
            
    def test_interval_must_be_positive(self):
        with self.assertRaises(ValueError):
            Scheduler(0, lambda: None)


if __name__ == "__main__":
    unittest.main()
