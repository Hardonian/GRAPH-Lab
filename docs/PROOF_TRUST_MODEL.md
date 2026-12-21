# PROOF TRUST MODEL

What each label means, and exactly what you are trusting when you see it.

## Labels

- `EXPERIMENTAL` — numeric/computational clue. No theorem. Floating point
  may be involved; tolerances documented at the call site.
- `EXACT_FINITE` — a claim restricted to an explicit finite domain (e.g.
  "all simple graphs on ≤6 vertices") verified by exhaustive enumeration
  whose coverage is independently checked against known counts and a second
  implementation.
- `SAT_WITNESS` — a solver assignment was DECODED and re-evaluated by an
  independent exact checker (Rust and/or Python). The SAT solver is not
  trusted for the claim; it is trusted only to propose candidates.
- `LEAN_CHECKED` — the exact statement (audited against the English
  statement in the same file) compiles under a pinned toolchain from a fresh
  checkout, `lake build` exits 0, and a source scan proves the proof term
  contains no `sorry`, `admit`, unjustified `axiom`, `unsafe`, or
  `native_decide` escape hatch. You trust: Lean's kernel + Mathlib + the
  statement audit performed by a named reviewer in the evidence ledger.
- `NOVELTY_REVIEWED` — literature/conjecture-tracker cross-check completed
  and dated. Subject to independent expert review; not a priority claim.
- `OPEN` / `INCONCLUSIVE` — nothing established. A bounded search that found
  no counterexample rules out exactly what its scope says it rules out.

## The gap between English and formal

A proof checker validates the formal statement supplied, not the intended
conjecture. For every `LEAN_CHECKED` artifact this repo requires a
side-by-side semantic audit: English definition, Mathlib definition,
quantifier/domain comparison, and an explicit note on any definitional
divergence (e.g. whether "graph" allows n=0, whether coloring counts
colorability vs a specific coloring). The audit lives next to the .lean file.

## Witnesses crossing into Lean

The witness bridge does not "trust" the Rust engine. It re-encodes the
concrete graph inside Lean (as an explicit adjacency matrix / Fin-valued
SimpleGraph) and re-evaluates the violated property by kernel computation on
that concrete instance. If Rust were systematically wrong, the Lean
re-evaluation would disagree — disagreement is a hard pipeline failure, not
a warning.

## What is never claimed here

- SMT `sat` alone, timeouts, or `unknown` are not results.
- AI model confidence is not evidence.
- A compiled Lean file is not a proof of the open problem it resembles.

## Machine-readable verification

Run `python scripts/lean_audit.py --json` for the Lean gate or add `--json`
to `bash scripts/verify.sh` or `pwsh -File scripts/verify.ps1` for the full
suite. Read one JSON object from stdout. Require both exit code zero and
`passed: true`. Schema version 1 reports the union of dependencies in
`axioms_used`. Only `propext`, `Quot.sound` and `Classical.choice` are allowed.
The audit expects a separate `#print axioms` result for each named theorem
or lemma in the project's line-oriented declaration style. Anonymous
examples are checked during compilation and excluded from this count.

For a separately supplied Quint spec, run
`python scripts/verification_receipt.py quint path/to/file.qnt invariantName`.
This requires the Quint CLI and runs typecheck before verify. The repository
ships no Quint spec. The normal suite makes no Quint claim.

## UNIFORM two-player fixture

The two JSON files in `tests/fixtures` come from Hardonian/UNIFORM
commit `5f459f19b689ec55328261c85ec2f23535f24ea0` (Apache-2.0).
SHA256 values refer to the Git blobs with LF line endings.

| Upstream path | SHA256 |
| --- | --- |
| `examples/two_player_cycle.json` | `250d3878c91ccd64e74742ebd19d8f3d7b382264f41bd8afd5b9df1f5197997f` |
| `examples/profiles/two_player_cycle_equilibrium.json` | `fe21f64e3996f702cb78c7a042034f8357133abaffda0b78bbb3ef11224a34b0` |

For each opponent probability p = a/b, Python checks the exact payoff
identity (1 − p) − 2p = −1. Lean checks 0 < a < b and the equivalent
integer equation b − a − 2a = −b. Both players mix, so all four binary
action pairs have positive probability. Python enumerates pairs in
lexicographic order and joins those differing in one coordinate. Lean
compares all 16 ordered adjacency entries to `HypercubeA 2`, checks
branch code 229 and derives `hasKMinor` for K₃. The JSON decoding and
translation are trusted Python steps. The formal claims cover these
finite identities and the action graph. General game-theoretic optimality
remains outside their scope.
