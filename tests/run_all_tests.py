from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = PROJECT_ROOT / "tests"


def main():
    project_root = str(PROJECT_ROOT)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
        
    print(f"Discovering unit tests in: {TESTS_DIR}")
    
    suite = unittest.defaultTestLoader.discover(start_dir=str(TESTS_DIR), pattern="test_*.py")
    
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    
    total_run = result.testsRun
    failures = len(result.failures)
    errors = len(result.errors)
    skipped = len(getattr(result, "skipped", []))
    
    passed = total_run - failures - errors - skipped
    effective_total = total_run - skipped
    success_rate = (passed / effective_total * 100) if effective_total > 0 else 100.0
    
    if result.wasSuccessful():
        print(f"\nAll unit tests passed! ({passed}/{total_run} tests passed — {success_rate:.1f}% success rate)")
        if skipped > 0:
            print(f"Note: {skipped} test(s) were skipped.")
        return 0
    
    print(f"\nUnit tests failed: {failures} failure(s), {errors} error(s), {skipped} skipped, {total_run} total run.")
    print(f"Success Rate: {success_rate:.1f}% ({passed}/{effective_total} executed tests passed)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
