"""Plugboard mapping."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .alphabet import ascii_upper, is_base_letter

MAX_PAIRS = 10


def require_pair_sequence(pairs: object) -> None:
    """Reject containers whose iteration would silently yield the wrong pairs."""

    if isinstance(pairs, (str, bytes, Mapping)):
        raise ValueError("Plugboard pairs must be a sequence of two-letter pairs")


class Plugboard:
    """Bidirectional plugboard mapping."""

    def __init__(self, pairs: Sequence[tuple[str, str] | str] | None = None) -> None:
        self._mapping = self._build_mapping(pairs or ())

    @property
    def mapping(self) -> dict[str, str]:
        """Return a copy of the normalized bidirectional mapping."""

        return dict(self._mapping)

    def swap(self, char: str) -> str:
        """Swap a character through the plugboard."""

        return self._mapping.get(char, char)

    def _build_mapping(self, pairs: Sequence[tuple[str, str] | str]) -> dict[str, str]:
        mapping: dict[str, str] = {}
        require_pair_sequence(pairs)
        if len(pairs) > MAX_PAIRS:
            raise ValueError(f"Plugboard supports up to {MAX_PAIRS} pairs")

        for pair in pairs:
            a, b = normalize_pair(pair)
            if a == b:
                raise ValueError(f"Plugboard pair cannot repeat a letter: {a}-{b}")
            if a in mapping or b in mapping:
                raise ValueError(f"Plugboard letter already used: {a}-{b}")
            mapping[a] = b
            mapping[b] = a
        return mapping


def normalize_pairs(
    pairs: Sequence[tuple[str, str] | str],
) -> tuple[tuple[str, str], ...]:
    """Validate and normalize plugboard pairs."""

    Plugboard(pairs)
    return tuple(normalize_pair(pair) for pair in pairs)


def normalize_pair(pair: object) -> tuple[str, str]:
    """Normalize one pair, given as two letters or a string such as "AB"."""

    if isinstance(pair, str):
        if len(pair) != 2:
            raise ValueError(
                f"Plugboard pair must contain exactly two letters: {pair!r}"
            )
        pair = tuple(pair)
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise ValueError("Plugboard pair must contain exactly two letters")

    first, second = pair
    if not isinstance(first, str) or not isinstance(second, str):
        raise ValueError("Plugboard pair values must be letters")

    a = ascii_upper(first)
    b = ascii_upper(second)
    if not is_base_letter(a) or not is_base_letter(b):
        raise ValueError(f"Invalid plugboard pair: {first}-{second}")
    return a, b
