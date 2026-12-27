"""Known-answer tests against independently published references.

Each vector names the source of its settings and expected text, so the
implementation is never its own oracle. Long messages are truncated to a
prefix that still crosses a rotor turnover with a non-default ring setting.
"""

from __future__ import annotations

from typing import Any

from helpers import make_machine, make_rotor

from enigma import enigma_process


def pairs(spec: str) -> list[tuple[str, str]]:
    """Turn "AB CD" into [("A", "B"), ("C", "D")]."""

    return [(token[0], token[1]) for token in spec.split()]


# Wikipedia, "Enigma rotor details", section "Ring setting".
def test_rotor_i_wiring_and_ring_setting_offset() -> None:
    rotor = make_rotor("I")
    assert [rotor.encode_forward(index) for index in (0, 1, 10)] == [4, 10, 13]

    # "with a ring setting offset B-02 it will be encoded into K"
    assert make_rotor("I", ring_setting=2).encode_forward(0) == 10


# Wikipedia, "Enigma rotor details": rotors I II III, reflector B, start AAA.
def test_rotor_details_aaaaa_with_rings_aaa() -> None:
    assert enigma_process("AAAAA", "AAA") == "BDZGO"


def test_rotor_details_aaaaa_with_rings_bbb() -> None:
    assert enigma_process("AAAAA", "AAA", ring_settings=(2, 2, 2)) == "EWTYX"


# Wikipedia (de), "Enigma (Maschine)", section "Funkspruch": Enigma I,
# reflector B, rotors I IV III, rings 16 26 08, plugs AD CN ET FL GI JV KZ PU
# QY WX. Indicator "qwe ewg": at QWE, message key RTZ enciphers to EWG.
GERMAN_WIKI: dict[str, Any] = {
    "rotor_order": ("I", "IV", "III"),
    "ring_settings": (16, 26, 8),
    "plug_pairs": pairs("AD CN ET FL GI JV KZ PU QY WX"),
    "reflector_name": "B",
}


def test_german_wikipedia_message_key_indicator() -> None:
    assert enigma_process("RTZ", "QWE", **GERMAN_WIKI) == "EWG"
    assert enigma_process("EWG", "QWE", **GERMAN_WIKI) == "RTZ"


def test_german_wikipedia_message_body() -> None:
    # Right rotor III starts at Z with ring H: the middle rotor must step on the
    # 23rd letter (window V to W), not where V would be shifted by the ring.
    ciphertext = "EJZLB SYEQP DWDUE EJJOU PSOFL BMUIM GLCSK BKJLY"
    plaintext = "XAACH ENXAA CHENX ISTGE RETTE TXDUR QGEBU ENDEL"

    assert enigma_process(ciphertext, "RTZ", **GERMAN_WIKI) == plaintext


# M4 Project, first broken message: U-264, Kptlt. Hartwig Looks, 25 Nov 1942.
# https://ciphermachinesandcryptology.com/en/m4project.htm
# Reflector B thin, rotors Beta II IV I, rings A A A V, start V J N A,
# plugs AT BL DF GJ HM NW OP QY RZ VX.
def test_m4_project_u264_message() -> None:
    machine = make_machine(
        mode="m4",
        rotor_order=("II", "IV", "I"),
        # This API lists the Greek rotor last: rings AAAV -> (1, 1, 22, 1),
        # start VJNA -> "JNAV".
        ring_settings=(1, 1, 22, 1),
        key="JNAV",
        reflector_name="B_THIN",
        greek_rotor_name="BETA",
        plug_pairs=tuple(pairs("AT BL DF GJ HM NW OP QY RZ VX")),
    )

    assert machine.window() == "JNA V"
    ciphertext = "NCZW VUSX PNYM INHZ XMQX SFWX WLKJ AHSH NMCO CCAK UQPM KCSM"
    assert machine.process_text(ciphertext) == (
        "VONV ONJL OOKS JHFF TTTE INSE INSD REIZ WOYY QNNS NEUN INHA"
    )
