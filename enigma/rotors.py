"""Rotor definitions and rotor behavior."""

from __future__ import annotations

from dataclasses import dataclass

from .alphabet import BASE, index_to_letter, is_base_letter, letter_to_index


@dataclass(frozen=True)
class RotorSpec:
    """Immutable rotor definition."""

    name: str
    wiring: str
    notch: str

    def __post_init__(self) -> None:
        if not isinstance(self.wiring, str) or sorted(self.wiring) != list(BASE):
            raise ValueError("Rotor wiring must use each letter A-Z exactly once")
        if not isinstance(self.notch, str) or not all(map(is_base_letter, self.notch)):
            raise ValueError("Rotor notch must contain only letters A-Z")


@dataclass(frozen=True)
class RotorState:
    """Immutable rotor state: ring setting and window position."""

    ring: int
    position: int

    def __post_init__(self) -> None:
        for name, value in (("ring", self.ring), ("position", self.position)):
            # bool is an int subclass, but True is not a rotor offset.
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or not 0 <= value < 26
            ):
                raise ValueError(f"Rotor {name} must be an integer from 0 to 25")


class Rotor:
    """Rotor behavior backed by immutable spec and mutable state."""

    def __init__(
        self,
        spec: RotorSpec,
        state: RotorState | None = None,
        can_step: bool = True,
    ) -> None:
        self.spec = spec
        self.name = self.spec.name
        self.state = state or RotorState(ring=0, position=0)
        self.can_step = can_step
        self.wiring = tuple(letter_to_index(char) for char in self.spec.wiring)
        # Inverse permutation: input contacts ordered by the output they reach.
        self.inverse_wiring = tuple(sorted(range(26), key=self.wiring.__getitem__))
        self.notches = tuple(letter_to_index(char) for char in self.spec.notch)

    @property
    def ring(self) -> int:
        return self.state.ring

    @property
    def position(self) -> int:
        return self.state.position

    def at_notch(self) -> bool:
        """Return whether this rotor is currently at its turnover notch.

        The notch is machined into the alphabet ring, which also carries the
        window letter, so turnover always happens at the same window letter
        regardless of ring setting. The ring setting only offsets the wiring
        core relative to the ring (see encode_forward/encode_backward), it
        does not move the notch relative to the window.
        """

        return self.position in self.notches

    def get_position_letter(self) -> str:
        """Return the current window letter."""

        return index_to_letter(self.position)

    def step(self) -> None:
        """Advance the rotor if it is allowed to move."""

        if self.can_step:
            self.state = RotorState(ring=self.ring, position=(self.position + 1) % 26)

    def clone(self) -> Rotor:
        """Return an independent rotor with the same spec, state, and stepping ability.

        Safe to share self.state directly with the clone: RotorState is frozen,
        so neither rotor's later stepping can affect the other's state.
        """

        return Rotor(self.spec, self.state, can_step=self.can_step)

    def snapshot(self) -> RotorState:
        """Return the current state, safe to keep and restore later."""

        return self.state

    def restore(self, state: RotorState) -> None:
        """Reset rotor state to a previously captured snapshot."""

        self.state = state

    def encode_forward(self, index: int) -> int:
        """Encode right-to-left through the rotor."""

        shifted = (index + self.position - self.ring) % 26
        wired = self.wiring[shifted]
        return (wired - self.position + self.ring) % 26

    def encode_backward(self, index: int) -> int:
        """Encode left-to-right through the inverse rotor wiring."""

        shifted = (index + self.position - self.ring) % 26
        wired = self.inverse_wiring[shifted]
        return (wired - self.position + self.ring) % 26
