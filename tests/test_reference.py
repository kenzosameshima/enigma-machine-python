"""Published vectors and explicitly labeled independent-model comparisons."""

from itertools import permutations

import pytest
from reference_enigma import REFLECTION, TURNOVER, contacts, reference_process

from enigma import EnigmaConfig, EnigmaMachine, MachineModeName, enigma_process


@pytest.mark.parametrize("order", list(permutations(("I", "II", "III", "IV", "V"), 3)))
def test_every_order_against_independent_contacts(order: tuple[str, str, str]) -> None:
    key = "A" + TURNOVER[order[1]] + TURNOVER[order[2]]
    rings = (26, 13, 2)
    text = "AZBYCXDW"
    expected = reference_process(
        text, order=order, windows=key, rings=rings, reflector="C"
    )
    assert (
        enigma_process(
            text, key, rotor_order=order, ring_settings=rings, reflector_name="C"
        )
        == expected
    )


ALL_ROTORS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")
NAVAL_ORDERS = [
    order for order in permutations(ALL_ROTORS, 3) if {"VI", "VII", "VIII"} & set(order)
]


@pytest.mark.parametrize("order", NAVAL_ORDERS)
def test_every_naval_order_against_independent_contacts(
    order: tuple[str, str, str],
) -> None:
    # [-1] starts VI-VIII on their second notch, M.
    key = "A" + TURNOVER[order[1]][-1] + TURNOVER[order[2]][-1]
    rings = (26, 13, 2)
    text = "AZBYCXDW"
    expected = reference_process(
        text, order=order, windows=key, rings=rings, reflector="C"
    )
    assert (
        enigma_process(
            text,
            key,
            mode="naval",
            rotor_order=order,
            ring_settings=rings,
            reflector_name="C",
        )
        == expected
    )


@pytest.mark.parametrize(
    "order",
    [
        ("VI", "VII", "VIII"),
        ("VIII", "VI", "VII"),
        ("VII", "VIII", "VI"),
        ("I", "VI", "III"),
    ],
)
@pytest.mark.parametrize("mode", ["naval", "m4"])
def test_double_notch_differential_long_text(
    mode: str, order: tuple[str, str, str]
) -> None:
    m4 = mode == "m4"
    reflector = "C_THIN" if m4 else "C"
    # Long enough for the right rotor to pass both Z and M several times.
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 10
    expected = reference_process(
        text,
        order=("GAMMA", *order) if m4 else order,
        windows="QALK" if m4 else "ALK",
        rings=(7, 26, 13, 2) if m4 else (26, 13, 2),
        reflector=reflector,
    )
    assert (
        enigma_process(
            text,
            "ALKQ" if m4 else "ALK",
            mode=mode,
            rotor_order=order,
            ring_settings=(26, 13, 2, 7) if m4 else (26, 13, 2),
            reflector_name=reflector,
            greek_rotor_name="GAMMA",
        )
        == expected
    )


# Published examples, including rings, plugboard, turnover and double-step:
# https://kerryb.github.io/enigma/#test-cases
# M3 I-V/B share Enigma I wiring: https://www.cryptomuseum.com/crypto/enigma/wiring.htm
@pytest.mark.parametrize("mode", ["wehrmacht", "naval"])
@pytest.mark.parametrize(
    ("rings", "key", "pairs", "expected"),
    [
        ((1, 1, 1), "AAA", (), "MFNCZBBFZM"),
        ((20, 13, 5), "AAA", (), "JCEESPSDYR"),
        ((1, 1, 1), "AAA", (("C", "Q"), ("X", "P")), "MFNQZBBFZM"),
        ((1, 1, 1), "AEQ", (), "NIJMQPUDGW"),
        ((1, 1, 1), "ADP", (), "XUWJPJIBIE"),
    ],
)
def test_published_vectors_also_anchor_reference_model(
    mode: str,
    rings: tuple[int, ...],
    key: str,
    pairs: tuple[tuple[str, str], ...],
    expected: str,
) -> None:
    assert (
        reference_process(
            "HELLOWORLD",
            order=("III", "II", "I"),
            rings=rings,
            windows=key,
            reflector="B",
            pairs=pairs,
        )
        == expected
    )
    assert (
        enigma_process(
            "HELLOWORLD",
            key,
            mode=mode,
            rotor_order=("III", "II", "I"),
            ring_settings=rings,
            plug_pairs=pairs,
        )
        == expected
    )


@pytest.mark.parametrize("greek", ["BETA", "GAMMA"])
@pytest.mark.parametrize("reflector", ["B_THIN", "C_THIN"])
@pytest.mark.parametrize("rings", [(1, 1, 1, 1), (26, 13, 2, 7)])
def test_m4_differential_across_turnover(
    greek: str, reflector: str, rings: tuple[int, ...]
) -> None:
    # Differential oracle, not a claimed historical M4 known-answer vector.
    text = "aßz! " + "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 3
    pairs = (("A", "Z"), ("B", "Y"), ("C", "X"))
    expected = reference_process(
        text,
        order=(greek, "I", "II", "III"),
        windows="QADU",
        rings=(rings[3], *rings[:3]),
        reflector=reflector,
        pairs=pairs,
    )
    assert (
        enigma_process(
            text,
            "ADUQ",
            mode="m4",
            ring_settings=rings,
            reflector_name=reflector,
            greek_rotor_name=greek,
            plug_pairs=pairs,
        )
        == expected
    )


@pytest.mark.parametrize("mode", ["wehrmacht", "naval"])
@pytest.mark.parametrize("reflector", ["B", "C"])
@pytest.mark.parametrize("rings", [(2, 13, 26), (26, 2, 13)])
def test_three_rotor_differential_nondefault_ring_double_step(
    mode: str,
    reflector: str,
    rings: tuple[int, ...],
) -> None:
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 3
    pairs = (("A", "Z"), ("B", "Y"))
    expected = reference_process(
        text,
        order=("I", "II", "III"),
        windows="ADU",
        rings=rings,
        reflector=reflector,
        pairs=pairs,
    )
    assert (
        enigma_process(
            text,
            "ADU",
            mode=mode,
            ring_settings=rings,
            reflector_name=reflector,
            plug_pairs=pairs,
        )
        == expected
    )


def test_signal_path_matches_independent_contacts_at_every_stage() -> None:
    machine = EnigmaMachine.from_config(
        EnigmaConfig(
            mode=MachineModeName.M4,
            rotor_order=("V", "III", "II"),
            ring_settings=(7, 2, 13, 26),
            key="ZKQF",
            greek_rotor_name="GAMMA",
            reflector_name="C_THIN",
            plugboard_pairs=("AZ", "BY"),
        )
    )
    # Physical order, Greek rotor first.
    stack = (("GAMMA", "F", 26), ("V", "Z", 7), ("III", "K", 2), ("II", "Q", 13))
    maps = [contacts(*rotor) for rotor in stack]
    plugs = {"A": "Z", "Z": "A", "B": "Y", "Y": "B"}
    for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        expected = [char, plugs.get(char, char)]
        for mapping in reversed(maps):
            expected.append(mapping[expected[-1]])
        expected.append(
            REFLECTION["C_THIN"]["ABCDEFGHIJKLMNOPQRSTUVWXYZ".index(expected[-1])]
        )
        for mapping in maps:
            expected.append({b: a for a, b in mapping.items()}[expected[-1]])
        expected.append(plugs.get(expected[-1], expected[-1]))
        assert machine.signal_path(char) == expected
    assert machine.window() == "ZKQ F"
