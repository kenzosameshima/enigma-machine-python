"""CLI command tests."""

from __future__ import annotations

import builtins
from collections.abc import Iterator

import pytest

from enigma.cli import run_daily_key_sheet, run_message
from enigma.modes import MachineModeName


def test_three_rotor_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    inputs: Iterator[str] = iter(
        ["HELLO WORLD", "KQF", "V III II", "2 13 26", "B", "AZ BY"]
    )
    monkeypatch.setattr(builtins, "input", lambda _prompt="": next(inputs))

    output = run_message(MachineModeName.NAVAL)

    assert output == (
        "\nRotor window: [KQF]\nEncrypted:  FXTTJ PMTAT\nDecrypted:  HELLO WORLD"
    )


def test_m4_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    inputs: Iterator[str] = iter(
        ["HELLO WORLD", "ZKQF", "V III II", "7 2 13 26", "GAMMA", "C_THIN", "AZ BY"]
    )
    monkeypatch.setattr(builtins, "input", lambda _prompt="": next(inputs))

    output = run_message(MachineModeName.M4)

    assert output == (
        "\nRotor window: [ZKQ F]\nEncrypted:  KLTXE LRMDX\nDecrypted:  HELLO WORLD"
    )


def test_daily_key_sheet_generates_valid_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs: Iterator[str] = iter(
        [
            "I II III",
            "1 1 1",
            "",
            "",
            "AAA",
            "ABC",
            "HELLO",
        ]
    )
    monkeypatch.setattr(builtins, "input", lambda _prompt="": next(inputs))

    output = run_daily_key_sheet(MachineModeName.WEHRMACHT)

    assert "Rotor order: I II III" in output
    assert "Ring settings: 1 1 1" in output
    assert "Decrypted: HELLO" in output
