"""Replay UNIFORM's two_player_cycle fixture in GraphLab's action graph."""

import json
from fractions import Fraction
from itertools import product
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def certificate(game, profile):
    # This instance only. Payoff keys are bit masks of quitting players.
    if game != {
        "schema": "uniform.quitting-game/v1",
        "players": 2,
        "continuation": [0, 0],
        "payoffs": {"1": [1, -1], "2": [-1, 1], "3": [-2, -2]},
    }:
        raise ValueError("unexpected two-player game")
    if (
        profile["schema"] != "uniform.periodic-profile/v1"
        or profile["period"] != 1
        or len(profile["profile"]) != 1
    ):
        raise ValueError("expected one stationary phase")
    row = profile["profile"][0]
    if (
        not isinstance(row, list)
        or len(row) != 2
        or not all(isinstance(x, str) for x in row)
    ):
        raise ValueError("expected two rational strings")
    probs = [Fraction(x) for x in row]
    equations = []
    for i, p in enumerate(probs):
        # Against the other player's positive stationary quit probability p,
        # always continuing gives -1. Quitting now must have the same value.
        if not 0 < p < 1 or (1 - p) - 2 * p != -1:
            raise ValueError("not an interior indifferent profile")
        a, b = p.numerator, p.denominator
        equations.append(f"""theorem indifferent{i} :
    0 < {a} ∧ {a} < {b} ∧ ({b} : Int) - {a} - 2 * {a} = -{b} := by decide""")

    actions = list(product((0, 1), repeat=2))
    edges = [
        (i, j)
        for i, u in enumerate(actions)
        for j, v in enumerate(actions)
        if sum(x != y for x, y in zip(u, v)) == 1
    ]
    return (
        """namespace GraphLab.Uniform
"""
        + "\n".join(equations)
        + f"""
def actionGraph : Matrix := fun i j => decide ((i, j) ∈ {edges})
theorem support : ∀ i j : Fin 4,
    actionGraph i.val j.val = HypercubeA 2 i.val j.val := by decide
theorem model : validBranchModel 4 3 actionGraph 229 = true := by decide
theorem minor : hasKMinor 4 3 actionGraph = true :=
  hasKMinor_of_model 4 3 actionGraph 229 (by decide) model (by decide)
end GraphLab.Uniform
"""
    )


def fixture_certificate():
    def read(name):
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

    return certificate(
        read("two_player_cycle.json"), read("two_player_cycle_equilibrium.json")
    )
