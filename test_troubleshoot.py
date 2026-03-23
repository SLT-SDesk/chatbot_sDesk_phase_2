"""
test_troubleshooter.py
──────────────────────
Run:  python test_troubleshooter.py

Imports TroubleshootingEngine directly from server.py and
runs trigger-detection tests WITHOUT needing a real API key
or a running Flask server.
"""

import sys
import os
from unittest.mock import MagicMock

# ── Make sure server.py is importable from the same folder ────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Stub huggingface_hub so we don't need a real API key for these tests ──────
hf_mock = MagicMock()
sys.modules["huggingface_hub"] = hf_mock

# ── Stub flask_cors (optional, prevents ImportError if not installed) ──────────
sys.modules["flask_cors"] = MagicMock()

# ── Now import the engine from YOUR server.py ─────────────────────────────────
try:
    from server import TroubleshootingEngine
    print("✅ Import successful\n")
except Exception as e:
    print(f"❌ Import failed: {e}")
    sys.exit(1)

# ── Instantiate (loads the sentence-transformer model locally) ─────────────────
ts = TroubleshootingEngine()

# ── Test cases ────────────────────────────────────────────────────────────────
#   Format: (input_phrase, expected_flow_id or None)
TEST_CASES = [
    # Laptop Power
    ("my laptop won't turn on",          "TS_Laptop_Power"),
    ("laptop not working",               "TS_Laptop_Power"),
    ("laptop is dead no power",          "TS_Laptop_Power"),
    ("my notebook won't start",          "TS_Laptop_Power"),

    # Slow PC
    ("pc is running super slow",         "TS_SlowPC"),
    ("my computer is very sluggish",     "TS_SlowPC"),
    ("desktop is slow and laggy",        "TS_SlowPC"),

    # Internet
    ("internet is not working",          "TS_NoInternet"),
    ("no internet connection",           "TS_NoInternet"),
    ("wifi is not connecting",           "TS_NoInternet"),

    # Printer
    ("printer not printing",             "TS_PrinterNotWorking"),
    ("cannot print documents",           "TS_PrinterNotWorking"),
    ("printer is offline",               "TS_PrinterNotWorking"),

    # Should NOT match any TS flow
    ("the weather is nice today",        None),
    ("please send me a report",          None),
]

# ── Run ───────────────────────────────────────────────────────────────────────
print("=" * 60)
print("  TROUBLESHOOTING TRIGGER TESTS")
print("=" * 60)

passed = failed = 0

for phrase, expected_flow in TEST_CASES:
    result    = ts.check_trigger(phrase)
    got_flow  = result.get("flow_id") if result else None
    ok        = got_flow == expected_flow

    if ok:
        passed += 1
        print(f"✅ PASS | '{phrase}'")
        print(f"        → {got_flow or 'NO MATCH'}\n")
    else:
        failed += 1
        print(f"❌ FAIL | '{phrase}'")
        print(f"        Expected : {expected_flow or 'NO MATCH'}")
        print(f"        Got      : {got_flow      or 'NO MATCH'}\n")

# ── Summary ───────────────────────────────────────────────────────────────────
print("=" * 60)
print(f"  Results : {passed} passed / {failed} failed / {len(TEST_CASES)} total")
print("=" * 60)
print("  🎉 All tests passed!" if failed == 0 else f"  ⚠️  {failed} test(s) failed.")