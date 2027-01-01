"""Programmatic entry point for running text through a configured machine."""

from __future__ import annotations

from collections.abc import Sequence

from .alphabet import DEFAULT_RINGS, DEFAULT_ROTORS
from .config import EnigmaConfig
from .machine import EnigmaMachine
from .modes import (
    GreekRotorName,
    MachineModeName,
    ReflectorName,
    mode_name_for,
)

__all__ = ["enigma_process"]


def enigma_process(  # noqa: PLR0913, PLR0917 -- public signature, kept stable
    text: str,
    key: str,
    mode: str = MachineModeName.WEHRMACHT.value,
    plug_pairs: Sequence[tuple[str, str] | str] | None = None,
    rotor_order: Sequence[str] = DEFAULT_ROTORS,
    ring_settings: Sequence[int] = DEFAULT_RINGS,
    reflector_name: str = ReflectorName.B.value,
    greek_rotor_name: str = GreekRotorName.BETA.value,
) -> str:
    """Build a configured Enigma machine and process text.

    The function returns uppercase Enigma output for alphabetic input, preserves
    non-alphabetic characters, and advances rotors only for A-Z characters.
    Invalid modes, rotors, ring settings, keys, reflectors, Greek rotors, or
    plugboard pairs, or text over 1,000,000 characters, raise ValueError.

    A historical simulation, not cryptography: never use it to protect real data.
    """

    # EnigmaConfig validates and converts the sequences; converting them here
    # would leak TypeError for non-iterables.
    config = EnigmaConfig(
        rotor_order=rotor_order,  # type: ignore[arg-type]
        ring_settings=ring_settings,  # type: ignore[arg-type]
        key=key,
        reflector_name=reflector_name,
        plugboard_pairs=() if plug_pairs is None else plug_pairs,
        greek_rotor_name=greek_rotor_name,
        mode=mode_name_for(mode),
    )
    machine = EnigmaMachine.from_config(config)
    return machine.process_text(text)
