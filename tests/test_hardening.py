"""Fail-fast and bounded-input behavior at the public interfaces."""

from itertools import count, repeat
from typing import Any

import pytest
from helpers import make_machine

from enigma import (
    EnigmaConfig,
    Plugboard,
    RotorSpec,
    RotorState,
    enigma_process,
)

WIRING = "EKMFLGDQVZNTOWYHXUSPAIBRCJ"


@pytest.mark.parametrize(
    "fields",
    [
        {"rotor_order": repeat("I")},
        {"ring_settings": repeat(1)},
        {"plugboard_pairs": repeat(("A", "B"))},
        {"plugboard_pairs": (repeat("A"),)},
    ],
)
def test_config_rejects_endless_iterables(fields: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match=r"."):
        EnigmaConfig(**fields)


@pytest.mark.parametrize(
    ("field", "item", "limit"),
    [("rotor_order", "I", 4), ("ring_settings", 1, 4), ("plugboard_pairs", "AB", 10)],
)
def test_config_reads_one_item_past_the_limit(
    field: str, item: object, limit: int
) -> None:
    counter = count()
    fields: dict[str, Any] = {field: (item for _ in counter)}
    with pytest.raises(ValueError, match=r"."):
        EnigmaConfig(**fields)
    assert next(counter) == limit + 1


def test_config_does_not_drop_the_third_item_of_a_plugboard_pair() -> None:
    pairs: Any = (("A", "B", "C"),)
    with pytest.raises(ValueError, match="exactly two letters"):
        EnigmaConfig(plugboard_pairs=pairs)


@pytest.mark.parametrize("pairs", [{"AB": "CD"}, "AB", b"AB"])
@pytest.mark.parametrize(
    "build", [Plugboard, lambda pairs: EnigmaConfig(plugboard_pairs=pairs)]
)
def test_mapping_or_text_is_not_a_pair_sequence(build: Any, pairs: object) -> None:
    with pytest.raises(ValueError, match="must be a sequence"):
        build(pairs)


@pytest.mark.parametrize(
    ("wiring", "notch"),
    [
        (WIRING[:-1], "Q"),
        ("A" * 26, "Q"),
        (WIRING + "A", "Q"),
        (WIRING.lower(), "Q"),
        (WIRING, "q"),
        (WIRING, "1"),
        (None, "Q"),
        (WIRING, None),
    ],
)
def test_rotor_spec_rejects_malformed_tables(wiring: Any, notch: Any) -> None:
    with pytest.raises(ValueError, match="Rotor"):
        RotorSpec("X", wiring, notch)


@pytest.mark.parametrize("value", [-1, 26, 27, True, 1.0])
@pytest.mark.parametrize("field", ["ring", "position"])
def test_rotor_state_rejects_out_of_range(field: str, value: Any) -> None:
    with pytest.raises(ValueError, match=field):
        RotorState(**{"ring": 0, "position": 0, field: value})


def test_machine_rotors_and_tables_cannot_be_edited() -> None:
    machine = make_machine()
    assert isinstance(machine.rotors, tuple)
    with pytest.raises(AttributeError):
        machine.rotors = ()  # type: ignore[misc]
    rotor = machine.rotors[0]
    for table in (rotor.wiring, rotor.inverse_wiring, rotor.notches):
        assert isinstance(table, tuple)


@pytest.mark.parametrize("char", ["a", "1", "", "AB", None])
def test_encode_signal_rejects_non_base_letters(char: Any) -> None:
    with pytest.raises(ValueError, match="A-Z"):
        make_machine().encode_signal(char)


def test_oversized_text_is_rejected_before_stepping() -> None:
    text = " " * 1_000_001
    machine = make_machine()
    with pytest.raises(ValueError, match="at most 1000000 characters"):
        machine.process_text("A" + text)
    assert machine.window() == "AAA"
    with pytest.raises(ValueError, match="at most 1000000 characters"):
        enigma_process(text, "AAA")
    assert machine.process_text(text[1:]) == text[1:]
