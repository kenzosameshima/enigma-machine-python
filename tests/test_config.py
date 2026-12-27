"""EnigmaConfig construction and validation tests."""

from __future__ import annotations

from typing import Any

import pytest
from helpers import make_machine, make_rotor

from enigma import (
    EnigmaConfig,
    EnigmaMachine,
    MachineModeName,
    Plugboard,
    enigma_process,
)


def test_from_config_creates_independent_rotor_states() -> None:
    first_machine = make_machine(key="AAA")
    second_machine = make_machine(key="AAA")

    first_states = [rotor.state for rotor in first_machine.rotors]
    second_states = [rotor.state for rotor in second_machine.rotors]

    assert len({id(state) for state in first_states}) == 3
    assert {id(state) for state in first_states}.isdisjoint(
        {id(state) for state in second_states}
    )


def test_m4_rejects_invalid_greek_rotor() -> None:
    with pytest.raises(ValueError, match="Greek rotor"):
        make_machine(
            key="AAAA",
            mode="m4",
            ring_settings=(1, 1, 1, 1),
            reflector_name="B_THIN",
            greek_rotor_name="I",
        )


def test_three_rotor_mode_also_rejects_invalid_greek_rotor() -> None:
    """Greek rotor identity is checked for every mode, not only M4.

    Three-rotor mode never uses the Greek rotor, but an explicitly invalid
    value is still rejected rather than silently accepted and ignored.
    """

    with pytest.raises(ValueError, match="Greek rotor"):
        make_machine(greek_rotor_name="I")


def test_m4_rejects_incompatible_reflector() -> None:
    with pytest.raises(ValueError, match="thin reflectors"):
        make_machine(
            key="AAAA",
            mode="m4",
            ring_settings=(1, 1, 1, 1),
            reflector_name="B",
        )


def test_three_rotor_mode_rejects_incorrect_rotor_count() -> None:
    with pytest.raises(ValueError, match="3 rotor names"):
        make_machine(rotor_order=("I", "II"))


def test_key_with_incorrect_size_fails() -> None:
    with pytest.raises(ValueError, match="exactly 3 letters"):
        make_machine(key="AB")


def test_enigma_process_rejects_non_integer_ring_settings() -> None:
    with pytest.raises(ValueError, match="Ring settings must be integers"):
        enigma_process(
            text="HELLO",
            key="AAA",
            ring_settings=(1, "bad", 3),  # type: ignore[arg-type]
        )


def test_enigma_process_rejects_non_text_rotor_names() -> None:
    with pytest.raises(ValueError, match="Rotor names must be text"):
        enigma_process(
            text="HELLO",
            key="AAA",
            rotor_order=("I", "II", 3),  # type: ignore[arg-type]
        )


def test_direct_config_creates_machine_with_expected_window() -> None:
    machine = make_machine(key="ABC")

    assert machine.window() == "ABC"


def test_config_mode_defaults_to_wehrmacht() -> None:
    config = EnigmaConfig(
        rotor_order=("I", "II", "III"),
        ring_settings=(1, 1, 1),
        key="AAA",
        reflector_name="B",
    )

    assert config.mode == MachineModeName.WEHRMACHT


def test_config_mode_accepts_explicit_value() -> None:
    config = EnigmaConfig(
        rotor_order=("I", "II", "III"),
        ring_settings=(1, 1, 1, 1),
        key="AAAA",
        reflector_name="B_THIN",
        mode=MachineModeName.M4,
    )

    assert config.mode == MachineModeName.M4


def test_direct_config_normalizes_mutable_containers_to_hashable_tuples() -> None:
    config = EnigmaConfig(
        rotor_order=["I", "II", "III"],  # type: ignore[arg-type]
        ring_settings=(1, 1, 1),
        key="AAA",
        reflector_name="B",
    )

    assert config.rotor_order == ("I", "II", "III")
    hash(config)


@pytest.mark.parametrize(
    "arguments",
    [
        {"rotor_order": None},
        {"rotor_order": "III"},
        {"ring_settings": None},
        {"ring_settings": (1, float("inf"), 1)},
        {"plug_pairs": 0},
        {"plug_pairs": (1,)},
    ],
)
def test_enigma_process_raises_value_error_for_bad_containers(
    arguments: dict[str, Any],
) -> None:
    with pytest.raises(ValueError, match="must be"):
        enigma_process("HELLO", "AAA", **arguments)


def test_enigma_process_accepts_none_generators_and_string_pairs() -> None:
    expected = enigma_process("HELLO", "AAA", plug_pairs=[("A", "B")])

    assert enigma_process("HELLO", "AAA", plug_pairs=None) == enigma_process(
        "HELLO", "AAA"
    )
    assert (
        enigma_process(
            "HELLO",
            "AAA",
            rotor_order=(name for name in ("I", "II", "III")),  # type: ignore[arg-type]
            ring_settings=(ring for ring in (1, 1, 1)),  # type: ignore[arg-type]
            plug_pairs=(pair for pair in [("A", "B")]),  # type: ignore[arg-type]
        )
        == expected
    )
    assert enigma_process("HELLO", "AAA", plug_pairs=["AB"]) == expected  # type: ignore[list-item]


def test_config_stores_normalized_plugboard_pairs() -> None:
    lower = EnigmaConfig(plugboard_pairs=[["a", "b"]])  # type: ignore[arg-type]
    upper = EnigmaConfig(plugboard_pairs=(("A", "B"),))

    assert lower == upper
    assert lower.plugboard_pairs == (("A", "B"),)
    assert hash(lower) == hash(upper)


@pytest.mark.parametrize("rotor", ["VI", "VII", "VIII"])
def test_wehrmacht_rejects_kriegsmarine_rotors(rotor: str) -> None:
    with pytest.raises(
        ValueError, match=r"^Moving rotors must be selected from I, II, III, IV, V$"
    ):
        make_machine(rotor_order=("I", "II", rotor))


@pytest.mark.parametrize("rotor", ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"])
def test_naval_m4_and_direct_machine_accept_every_moving_rotor(rotor: str) -> None:
    others = [name for name in ("I", "II", "III") if name != rotor]
    order = (rotor, *others[:2])

    make_machine(mode="naval", rotor_order=order)
    make_machine(
        mode="m4",
        rotor_order=order,
        key="AAAA",
        ring_settings=(1, 1, 1, 1),
        reflector_name="B_THIN",
    )
    EnigmaMachine([make_rotor(name) for name in order], "B", Plugboard())


@pytest.mark.parametrize("mode", ["naval", "m4"])
def test_naval_rotor_error_lists_all_eight_in_numeric_order(mode: str) -> None:
    with pytest.raises(
        ValueError,
        match=r"from I, II, III, IV, V, VI, VII, VIII$",
    ):
        EnigmaConfig(mode=MachineModeName(mode), rotor_order=("I", "II", "IX"))
