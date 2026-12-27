"""Known-answer tests against independently published references.

Each vector names the source of its settings and expected text, so the
implementation is never its own oracle. Long messages are truncated to a
prefix that still crosses a rotor turnover with a non-default ring setting,
unless only the full text reaches the turnover under test.
"""

from __future__ import annotations

from typing import Any

import pytest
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


# Wikipedia, "Enigma rotor details", turnover table: rotors VI, VII and VIII
# advance the next rotor "from Z to A, or from M to N".
@pytest.mark.parametrize("rotor", ["VI", "VII", "VIII"])
@pytest.mark.parametrize(
    ("slot", "start", "after"),
    [
        ("right", "AAZ", "ABA"),  # Z->A turns the middle over
        ("right", "AAM", "ABN"),  # M->N turns the middle over
        ("right", "AAL", "AAM"),  # no notch: only the right rotor moves
        ("middle", "AZA", "BAB"),  # at Z: double step turns the left over
        ("middle", "AMA", "BNB"),  # at M: double step turns the left over
    ],
)
def test_naval_rotor_turns_over_at_both_notches(
    rotor: str, slot: str, start: str, after: str
) -> None:
    order = ("I", "II", rotor) if slot == "right" else ("I", rotor, "II")
    machine = make_machine(mode="naval", rotor_order=order, key=start)

    machine.process_char("A")

    assert machine.window() == after


# Crypto Museum, "Enigma M4 message P1030681" (Doenitz, 1 May 1945, recovered
# from U-534, broken by Michael Hoerenberg):
# https://www.cryptomuseum.com/crypto/enigma/msg/p1030681.htm
# Reflector C thin, Greek Beta, wheel order 5 6 8, rings EPEL, start NAEM,
# plugs AE BF CM DQ HU JN LX PR SZ VW. The page's prose also says "NEAM"; its
# settings table says NAEM, and only NAEM turns QEOB into the stated key CDSZ.
P1030681: dict[str, Any] = {
    "mode": "m4",
    "rotor_order": ("V", "VI", "VIII"),
    # This API lists the Greek rotor last: rings EPEL -> (16, 5, 12, 5).
    "ring_settings": (16, 5, 12, 5),
    "reflector_name": "C_THIN",
    "greek_rotor_name": "BETA",
    "plug_pairs": pairs("AE BF CM DQ HU JN LX PR SZ VW"),
}


def test_crypto_museum_p1030681_message_key() -> None:
    # Grundstellung NAEM -> "AEMN"; the indicator decodes to message key CDSZ.
    assert enigma_process("QEOB", "AEMN", **P1030681) == "CDSZ"


def test_crypto_museum_p1030681_message_body() -> None:
    # The full text is needed: rotor VI sits in the middle and turns rotor V
    # over at Z (letter 80) and again at M (letter 236), while rotor VIII on
    # the right turns VI over at both of its notches every 13 letters.
    ciphertext = (
        "LANO TCTO UARB BFPM HPHG CZXT DYGA HGUF XGEW KBLK GJWL QXXT "
        "GPJJ AVTO CKZF SLPP QIHZ FXOE BWII EKFZ LCLO AQJU LJOY HSSM BBGW HZAN "
        "VOII PYRB RTDJ QDJJ OQKC XWDN BBTY VXLY TAPG VEAT XSON PNYN QFUD BBHH "
        "VWEP YEYD OHNL XKZD NWRH DUWU JUMW WVII WZXI VIUQ DRHY MNCY EFUA PNHO "
        "TKHK GDNP SAKN UAGH JZSM JBMH VTRE QEDG XHLZ WIFU SKDQ VELN MIMI THBH "
        "DBWV HDFY HJOQ IHOR TDJD BWXE MEAY XGYQ XOHF DMYU XXNO JAZR SGHP LWML "
        "RECW WUTL RTTV LBHY OORG LGOW UXNX HMHY FAAC QEKT HSJW"
    )
    plaintext = (
        "KRKRALLEXXFOLGENDESISTSOFORTBEKANNTZUGEBENXXICHHABEFOLGELNBEBEFEHLERH"
        "ALTENXXJANSTERLEDESBISHERIGXNREICHSMARSCHALLSJGOERINGJSETZTDERFUEHRER"
        "SIEYHVRRGRZSSADMIRALYALSSEINENNACHFOLGEREINXSCHRIFTLSCHEVOLLMACHTUNTE"
        "RWEGSXABSOFORTSOLLENSIESAEMTLICHEMASSNAHMENVERFUEGENYDIESICHAUSDERGEG"
        "ENWAERTIGENLAGEERGEBENXGEZXREICHSLEITEIKKTULPEKKJBORMANNJXXOBXDXMMMDU"
        "RNHFKSTXKOMXADMXUUUBOOIEXKP"
    )
    message = enigma_process(ciphertext, "DSZC", **P1030681)  # key CDSZ

    assert message.replace(" ", "") == plaintext
