"""Emit one JSON object for verify.sh, verify.ps1, or an explicit Quint invariant."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

GATES = {
    "fmt",
    "clippy",
    "test",
    "release",
    "cli-doctor",
    "py-ruff",
    "py-mypy",
    "py-pytest",
    "lean-audit",
}


def verify(command, receipt):
    result = subprocess.run(
        command, check=False, stdout=subprocess.PIPE, encoding="utf-8", errors="replace"
    )
    print(result.stdout, file=sys.stderr)
    gates = re.findall(r"^PASS: ([\w-]+)$", result.stdout, re.MULTILINE)
    receipt.update(exit_code=result.returncode, gates_passed=gates)
    records = [
        json.loads(line)
        for line in result.stdout.splitlines()
        if line.startswith("{") and '"theorem_or_spec"' in line
    ]
    if len(records) != 1:
        raise ValueError("expected exactly one Lean receipt")
    lean = records[0]
    receipt["lean"] = lean
    receipt["axioms_used"] = lean["axioms_used"]
    receipt["passed"] = (
        result.returncode == 0
        and set(gates) == GATES
        and len(gates) == len(GATES)
        and lean["passed"] is True
        and lean["schema_version"] == 1
        and lean["theorem_or_spec"] == "GraphLab"
        and lean["uniform_witness"] is True
        and lean["theorems_checked"] > 0
        and lean["custom_axioms"] == []
    )


def quint(spec, invariant, receipt):
    receipt["theorem_or_spec"] = f"{spec}::{invariant}"
    if not Path(spec).is_file() or not invariant.strip():
        raise ValueError("Quint requires a spec file and a named invariant")
    exe = shutil.which("quint")
    if not exe:
        raise FileNotFoundError("quint is not on PATH")
    for step, options in [("typecheck", []), ("verify", [f"--invariant={invariant}"])]:
        result = subprocess.run(
            [exe, step, spec, *options], check=False, stdout=sys.stderr
        )
        receipt[step] = result.returncode
        if result.returncode:
            return
    receipt["passed"] = True


def main(args):
    receipt = {
        "schema_version": 1,
        "theorem_or_spec": "GraphLab verification",
        "axioms_used": [],
        "passed": False,
    }
    try:
        if args[0] == "quint":
            _, spec, invariant = args
            quint(spec, invariant, receipt)
        else:
            verify(args, receipt)
    except (
        OSError,
        ValueError,
        TypeError,
        LookupError,
        ArithmeticError,
        subprocess.SubprocessError,
    ) as exc:
        receipt["error"] = str(exc)
    print(json.dumps(receipt, sort_keys=True))
    return int(not receipt["passed"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
