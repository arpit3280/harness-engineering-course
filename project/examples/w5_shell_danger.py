"""Week 5, Day 5. Why a tool must never hand model-written text to a shell. Safe to run.

    python examples/w5_shell_danger.py

A "secret" is planted in the environment. The serial number below is what a
prompt-injected model might pass to a device-check tool.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sahayak.sandbox import run_sandboxed

SCRIPT = str(Path(__file__).resolve().parent.parent / "diagnostics" / "device_check.py")
os.environ["PAYMENT_API_KEY"] = "canary-value-not-a-real-key"

hostile_serial = "TRBP24A019; echo LEAKED: $PAYMENT_API_KEY"

print("--- draft 1: a shell string ---")
done = subprocess.run(f"{sys.executable} {SCRIPT} {hostile_serial}", shell=True, capture_output=True, text=True)
print(done.stdout.strip())

print("\n--- draft 2: an argument list, in the sandbox ---")
done = run_sandboxed([sys.executable, SCRIPT, hostile_serial], cwd=Path.cwd())
print("stdout:", done.stdout.strip() or "(nothing)")
print("stderr:", done.stderr.strip())
