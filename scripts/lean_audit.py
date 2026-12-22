#!/usr/bin/env python3
"""lean_audit.py — strict source scan of Lean artifacts.

Rejects (exit 1) on any of, IN CODE (block/line comments are stripped
first, so doc-comment prose like "no `sorry`" is not a violation):
  - sorry / admit
  - axiom declarations
  - unsafe declarations
  - native_decide (policy: forbidden outright in this repo)
  - generated witness file missing its predicate header line

With --run or --json: build, replay UNIFORM and check named theorem dependencies.

Usage: python3 scripts/lean_audit.py [--run] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LEAN_DIR = REPO / "lean"

FORBIDDEN = [
    (r"\bsorry\b", "sorry"),
    (r"\badmit\b", "admit"),
    (r"\baxiom\b", "axiom"),
    (r"\bsorryAxiom\b", "sorryAxiom"),
    (r"\bpartial\b", "partial"),
    (r"\bimplemented_by\b", "implemented_by"),
    (r"\bunsafe\b", "unsafe"),
    (r"\bnative_decide\b", "native_decide"),
]


def strip_comments(text: str) -> str:
    # nesting-aware strip: Lean block comments /- ... -/ (nested), line --
    out = []
    i = 0
    depth = 0
    n = len(text)
    while i < n:
        if text.startswith("/-", i):
            depth += 1
            i += 2
            continue
        if text.startswith("-/", i) and depth > 0:
            depth -= 1
            i += 2
            continue
        if depth == 0:
            if text.startswith("--", i):
                # skip to end of line
                j = text.find("\n", i)
                i = n if j < 0 else j
                continue
            out.append(text[i])
        i += 1
    return "".join(out)


STANDARD = {"propext", "Classical.choice", "Quot.sound"}


def theorem_names(source):
    """Read the project's named declarations, tracking nested namespaces."""
    scopes = []
    for line in strip_comments(source).splitlines():
        tokens = line.split()
        if not tokens:
            continue
        if tokens[0] == "namespace":
            scopes.append(tokens[1])
        elif tokens[0] == "section":
            scopes.append("")
        elif tokens[0] == "end":
            scopes.pop()
        elif "theorem" in tokens or "lemma" in tokens:
            if tokens[0] not in ("theorem", "lemma") or not re.fullmatch(
                r"[\w.']+", tokens[1]
            ):
                raise ValueError(f"unsupported theorem declaration: {line}")
            yield ".".join([s for s in scopes if s] + [tokens[1]])


def parse_axioms(output, names):
    found = {}
    for match in re.finditer(
        r"^'([^'\n]+)' (?:does not depend on any axioms|depends on axioms:\s*\[([^\]]+)\])\s*$",
        output,
        re.MULTILINE,
    ):
        name, deps = match.groups()
        if name in found:
            raise ValueError(f"duplicate axiom result: {name}")
        found[name] = [] if deps is None else [s.strip() for s in deps.split(",")]
    if not names or set(found) != set(names) or len(found) != len(names):
        raise ValueError(f"incomplete #print axioms: {len(found)}/{len(names)}")
    return found


def audit(report, run):
    files = sorted(p for p in LEAN_DIR.rglob("*.lean") if ".lake" not in p.parts)
    if not files:
        raise ValueError("no Lean sources")
    violations = []
    names = []
    imports = []
    for path in files:
        raw = path.read_text(encoding="utf-8")
        if not raw.strip():
            violations.append(f"{path.name}: EMPTY tracked source file")
        code = strip_comments(raw)
        for pat, name in FORBIDDEN:
            count = len(re.findall(pat, code))
            report["source_counts"][name] += count
            if count:
                violations.append(f"{path.name}: {name} ({count})")
        if "WITNESS FILE" in raw and not re.search(r"predicate: ([a-z0-9\-]+)", raw):
            violations.append(
                f"{path.name}: generated witness file missing predicate line"
            )
        if path != LEAN_DIR / "GraphLab.lean":
            imports.append(
                "import " + ".".join(path.relative_to(LEAN_DIR).with_suffix("").parts)
            )
        names.extend(theorem_names(raw))
    report["source_files"] = len(files)
    if violations:
        raise ValueError("; ".join(violations))
    if not run:
        return

    env = os.environ.copy()
    env["PATH"] = str(Path.home() / ".elan/bin") + os.pathsep + env.get("PATH", "")
    env["ELAN_TOOLCHAIN"] = (LEAN_DIR / "lean-toolchain").read_text().strip()

    def lake(*args, source=None):
        result = subprocess.run(
            [shutil.which("lake", path=env["PATH"]) or "lake", *args],
            cwd=LEAN_DIR,
            env=env,
            input=source,
            capture_output=True,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode:
            raise ValueError(
                f"lake {' '.join(args)} exit {result.returncode}\n"
                + result.stdout[:3000]
                + result.stderr[-2000:]
            )
        return result.stdout

    lake("build")
    report["lake_build"] = True
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    from uniform_witness import fixture_certificate

    witness = fixture_certificate()
    names.extend(theorem_names(witness))
    commands = [f"#print axioms {name}" for name in names]
    source = "\n".join([*imports, witness, *commands, ""])
    dependencies = parse_axioms(lake("env", "lean", "--stdin", source=source), names)
    used = {dep for deps in dependencies.values() for dep in deps}
    report.update(
        theorems_checked=len(names),
        axioms_used=sorted(used),
        custom_axioms=sorted(used - STANDARD),
        axiom_free=sum(not deps for deps in dependencies.values()),
    )
    if used - STANDARD:
        raise ValueError(f"nonstandard dependencies: {sorted(used - STANDARD)}")
    report["uniform_witness"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument(
        "--json", action="store_true", help="run full check and emit one receipt"
    )
    args = parser.parse_args()
    run = args.run or args.json
    report = {
        "schema_version": 1,
        "theorem_or_spec": "GraphLab",
        "passed": False,
        "axioms_used": [],
        "source_counts": {name: 0 for _, name in FORBIDDEN},
    }
    try:
        audit(report, run)
        report["passed"] = True
    except (
        ImportError,
        OSError,
        ValueError,
        TypeError,
        LookupError,
        ArithmeticError,
        subprocess.SubprocessError,
    ) as exc:
        report["error"] = str(exc)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    elif not report["passed"]:
        print("lean_audit: FAIL", report["error"], file=sys.stderr)
    else:
        print(f"lean_audit: source scan clean ({report['source_files']} files)")
        if run:
            print(
                f"lake build + UNIFORM passed, {report['theorems_checked']} theorems, "
                f"dependencies: {report['axioms_used']}"
            )
    return int(not report["passed"])


if __name__ == "__main__":
    sys.exit(main())
