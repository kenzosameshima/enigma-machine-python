"""Configuration model for Enigma machines."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import islice
from typing import TypeVar

from .alphabet import (
    DEFAULT_POSITIONS,
    DEFAULT_RINGS,
    DEFAULT_ROTORS,
    ascii_upper,
    is_base_letter,
    validate_moving_rotor_names,
)
from .data import REFLECTORS
from .modes import (
    GREEK_ROTORS,
    MODE_SPECS,
    GreekRotorName,
    MachineModeName,
    ReflectorName,
    mode_name_for,
    validate_mode,
)
from .plugboard import MAX_PAIRS, normalize_pairs, require_pair_sequence

_T = TypeVar("_T")
_MAX_ROTORS = max(spec.rotor_count for spec in MODE_SPECS.values())


def _take(items: Iterable[_T], limit: int) -> tuple[_T, ...]:
    """Materialize at most limit + 1 items, so oversized input still fails.

    The length checks that follow reject the extra item without ever
    consuming the rest of an endless iterable.
    """

    return tuple(islice(items, limit + 1))


def _normalize_key_positions(key: str, rotor_count: int) -> str:
    if not isinstance(key, str):
        raise ValueError("Key must be text containing rotor position letters")
    normalized = ascii_upper(key.strip())
    if len(normalized) != rotor_count or not all(
        is_base_letter(char) for char in normalized
    ):
        raise ValueError(f"Key must contain exactly {rotor_count} letters")
    return normalized


def _normalize_rotor_name(name: str) -> str:
    if not isinstance(name, str):
        raise ValueError("Rotor names must be text")
    return ascii_upper(name.strip())


def _normalize_reflector_name(name: str) -> str:
    # ReflectorName is itself a str subclass, so an enum member already
    # normalizes correctly through the plain-string path below.
    if not isinstance(name, str):
        raise ValueError("Reflector name must be text")
    return ascii_upper(name.strip())


def _normalize_greek_rotor_name(name: str) -> str:
    # GreekRotorName is itself a str subclass; see _normalize_reflector_name.
    if not isinstance(name, str):
        raise ValueError("Greek rotor must be text")
    return ascii_upper(name.strip())


def _validate_moving_rotors(
    rotor_order: Sequence[str], allowed: frozenset[str]
) -> tuple[str, ...]:
    message = "Rotor order must be a sequence of rotor names"
    if isinstance(rotor_order, str):
        raise ValueError(message)
    try:
        names = _take(rotor_order, _MAX_ROTORS)
    except TypeError as exc:
        raise ValueError(message) from exc
    normalized = tuple(_normalize_rotor_name(name) for name in names)
    validate_moving_rotor_names(normalized, allowed)
    return normalized


def validate_ring_settings(ring_settings: Sequence[int]) -> tuple[int, ...]:
    """Shared rule for ring values; the count depends on the mode."""

    message = "Ring settings must be integers between 1 and 26"
    try:
        normalized = _take(ring_settings, _MAX_ROTORS)
    except TypeError as exc:
        raise ValueError(message) from exc
    # bool is an int subclass, but True is not a ring setting.
    if any(isinstance(s, bool) or not isinstance(s, int) for s in normalized):
        raise ValueError(message)
    if any(setting < 1 or setting > 26 for setting in normalized):
        raise ValueError("Ring settings must be between 1 and 26")
    return normalized


def _validate_reflector_and_greek(config: EnigmaConfig) -> None:
    """Validate reflector and Greek rotor identity, regardless of mode.

    The Greek rotor is checked unconditionally, even in three-rotor mode
    where it goes unused, so there is one rule for what counts as a valid
    Greek rotor rather than a silently-ignored field.
    """

    if config.reflector_name not in REFLECTORS:
        raise ValueError(f"Unknown reflector: {config.reflector_name}")
    if config.greek_rotor_name not in GREEK_ROTORS:
        raise ValueError(f"Unknown Greek rotor: {config.greek_rotor_name}")


@dataclass(frozen=True)
class EnigmaConfig:
    """Complete machine settings: rotors, rings, key, reflector, plugboard.

    Validated once, in __post_init__, on every construction path. Defaults
    describe a default three-rotor machine; they are not adjusted for mode,
    so e.g. mode="m4" without matching ring_settings/key raises a ValueError
    just as any other wrong count would.
    """

    rotor_order: tuple[str, ...] = DEFAULT_ROTORS
    ring_settings: tuple[int, ...] = DEFAULT_RINGS
    key: str = DEFAULT_POSITIONS
    reflector_name: str = ReflectorName.B.value
    # Accepts any sequence of pairs; stored as uppercase letter tuples.
    plugboard_pairs: Sequence[tuple[str, str] | str] = field(default_factory=tuple)
    greek_rotor_name: str = GreekRotorName.BETA.value
    mode: MachineModeName = MachineModeName.WEHRMACHT

    def __post_init__(self) -> None:
        """Validate and normalize fields identically for every construction path."""

        mode = mode_name_for(self.mode)

        object.__setattr__(self, "mode", mode)
        object.__setattr__(
            self,
            "rotor_order",
            _validate_moving_rotors(self.rotor_order, MODE_SPECS[mode].moving_rotors),
        )
        object.__setattr__(
            self, "ring_settings", validate_ring_settings(self.ring_settings)
        )
        object.__setattr__(
            self,
            "key",
            _normalize_key_positions(self.key, MODE_SPECS[mode].rotor_count),
        )
        object.__setattr__(
            self, "reflector_name", _normalize_reflector_name(self.reflector_name)
        )
        object.__setattr__(
            self,
            "greek_rotor_name",
            _normalize_greek_rotor_name(self.greek_rotor_name),
        )
        require_pair_sequence(self.plugboard_pairs)
        try:
            pairs = tuple(
                pair if isinstance(pair, str) else _take(pair, 2)
                for pair in _take(self.plugboard_pairs, MAX_PAIRS)
            )
        except TypeError as exc:
            raise ValueError(
                "Plugboard pairs must be a sequence of two-letter pairs"
            ) from exc

        _validate_reflector_and_greek(self)
        validate_mode(
            mode,
            rotor_order=self.rotor_order,
            ring_settings=self.ring_settings,
            reflector_name=self.reflector_name,
        )
        object.__setattr__(self, "plugboard_pairs", normalize_pairs(pairs))  # type: ignore[arg-type]
