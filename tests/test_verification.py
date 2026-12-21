"""Regression checks for witness transfer and fail-closed verification."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lean_audit import parse_axioms, strip_comments, theorem_names
from uniform_witness import FIXTURES, certificate, fixture_certificate


def test_uniform_transfer():
    assert list(theorem_names(fixture_certificate())) == [
        f"GraphLab.Uniform.{name}"
        for name in ("indifferent0", "indifferent1", "support", "model", "minor")
    ]


@pytest.mark.parametrize("bad", ["1/2", "0", "1", "2/0", "0.6666666666666666", 2 / 3])
def test_reject_changed_probability(bad):
    game = json.loads((FIXTURES / "two_player_cycle.json").read_text())
    profile = json.loads((FIXTURES / "two_player_cycle_equilibrium.json").read_text())
    profile["profile"][0][1] = bad
    with pytest.raises((ValueError, ZeroDivisionError)):
        certificate(game, profile)


def test_comments_and_dependencies():
    assert strip_comments("/- /- nested -/ -/ok -- comment") == "ok "
    line = "'X' depends on axioms: [propext, Quot.sound]\n"
    assert parse_axioms(line, ["X"]) == {"X": ["propext", "Quot.sound"]}
    for text in ("", line * 2, line.replace("'X'", "'Y'")):
        with pytest.raises(ValueError):
            parse_axioms(text, ["X"])


def test_missing_quint_spec_fails_closed(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            SCRIPTS / "verification_receipt.py",
            "quint",
            tmp_path / "missing.qnt",
            "inv",
        ],
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert json.loads(result.stdout)["passed"] is False
