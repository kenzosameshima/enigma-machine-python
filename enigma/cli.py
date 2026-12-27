"""Interactive command-line interface for the Enigma machine."""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import replace
from functools import partial

from .alphabet import (
    DEFAULT_ROTORS,
    ENIGMA_I_ROTORS,
    ascii_upper,
    is_base_letter,
    validate_moving_rotor_names,
)
from .config import EnigmaConfig
from .machine import EnigmaMachine
from .modes import MODE_SPECS, MachineModeName, ReflectorName
from .plugboard import normalize_pairs

MAX_MESSAGE_LENGTH = 128


def prompt_rotor_order(
    available: Collection[str] = ENIGMA_I_ROTORS,
) -> tuple[str, ...]:
    print("Available moving rotors: " + " ".join(sorted(available)))
    raw = ascii_upper(
        input("Enter rotor order left-to-right (e.g. I II III): ").strip()
    )
    parts = tuple(part for part in raw.replace(",", " ").split() if part)

    if not parts:
        print("Using default rotor order I II III.")
        return DEFAULT_ROTORS
    if len(parts) != 3:
        raise ValueError("Rotor order must contain exactly 3 moving rotors")
    validate_moving_rotor_names(parts, available)
    return parts


def prompt_ring_settings(count: int) -> tuple[int, ...]:
    default = tuple(1 for _ in range(count))
    example = " ".join(["1"] * count)
    raw = input(f"Enter {count} ring settings 1-26 (e.g. {example}): ").strip()
    if not raw:
        print(f"Using default ring settings: {example}.")
        return default

    parts = tuple(part for part in raw.replace(",", " ").split() if part)
    if len(parts) != count:
        raise ValueError(f"Expected {count} ring settings")

    try:
        values = tuple(int(part) for part in parts)
    except ValueError:
        raise ValueError("Ring settings must be numeric") from None

    if any(value < 1 or value > 26 for value in values):
        raise ValueError("Ring settings must be between 1 and 26")
    return values


def prompt_plugboard() -> tuple[tuple[str, str], ...]:
    raw = ascii_upper(
        input("Plugboard pairs (e.g. AB CD EF), blank for none: ").strip()
    )
    if not raw:
        return ()

    pairs: list[tuple[str, str]] = []
    for token in raw.replace(",", " ").split():
        if (
            len(token) != 2
            or not is_base_letter(token[0])
            or not is_base_letter(token[1])
        ):
            raise ValueError(f"Invalid plugboard pair: {token}")
        pairs.append((token[0], token[1]))
    return normalize_pairs(pairs)


def prompt_reflector(
    prompt: str,
    default: ReflectorName,
    allowed: set[ReflectorName],
) -> str:
    raw = ascii_upper(input(prompt).strip())
    reflector = raw or default.value
    if reflector not in {item.value for item in allowed}:
        raise ValueError(
            "Reflector must be one of: "
            + ", ".join(sorted(item.value for item in allowed))
        )
    return reflector


def prompt_greek_rotor() -> str:
    raw = ascii_upper(input("Greek rotor (BETA/GAMMA, default BETA): ").strip())
    if not raw:
        return "BETA"
    if raw in {"BETA", "GAMMA"}:
        return raw
    raise ValueError("Greek rotor must be BETA or GAMMA")


def process_config(config: EnigmaConfig, text: str) -> tuple[str, str]:
    """Build a fresh machine from config and process text through it once."""

    machine = EnigmaMachine.from_config(config)
    return machine.window(), machine.process_text(text)


def read_message(prompt: str) -> str:
    text = input(prompt)
    if len(text) > MAX_MESSAGE_LENGTH:
        raise ValueError(
            f"Message must be at most {MAX_MESSAGE_LENGTH} characters, got {len(text)}"
        )
    return text


def round_trip(config: EnigmaConfig, text: str) -> str:
    """Encrypt, then decrypt from the same initial rotor positions."""

    window, encrypted = process_config(config, text)
    _, decrypted = process_config(config, encrypted)
    return (
        f"\nRotor window: [{window}]\nEncrypted:  {encrypted}\nDecrypted:  {decrypted}"
    )


def run_three_rotor(mode: MachineModeName, default_reflector: ReflectorName) -> str:
    """Run a Wehrmacht/Naval three-rotor message."""

    text = read_message("\nEnter message (max 128 chars): ")
    # Arguments are evaluated in order, so this is also the prompt order.
    config = EnigmaConfig(
        key=input("Enter starting positions (e.g. ABC): "),
        rotor_order=prompt_rotor_order(MODE_SPECS[mode].moving_rotors),
        ring_settings=prompt_ring_settings(3),
        reflector_name=prompt_reflector(
            f"Reflector (B/C, default {default_reflector.value}): ",
            default_reflector,
            {ReflectorName.B, ReflectorName.C},
        ),
        plugboard_pairs=prompt_plugboard(),
        mode=mode,
    )
    return round_trip(config, text)


def run_m4() -> str:
    """Run a four-rotor M4 message."""

    text = read_message("\nEnter message (max 128 chars): ")
    # Arguments are evaluated in order, so this is also the prompt order.
    config = EnigmaConfig(
        key=input("Enter starting positions (e.g. ABCD): "),
        rotor_order=prompt_rotor_order(MODE_SPECS[MachineModeName.M4].moving_rotors),
        ring_settings=prompt_ring_settings(4),
        greek_rotor_name=prompt_greek_rotor(),
        reflector_name=prompt_reflector(
            "Thin reflector (B_THIN/C_THIN, default B_THIN): ",
            ReflectorName.B_THIN,
            {ReflectorName.B_THIN, ReflectorName.C_THIN},
        ),
        plugboard_pairs=prompt_plugboard(),
        mode=MachineModeName.M4,
    )
    return round_trip(config, text)


def run_daily_key_sheet() -> str:
    """Simulate a historical daily key sheet."""

    print("\n=== DAILY KEY SHEET MODE ===")
    print("Simulate a historical Enigma daily key setup.")
    print("\n--- Daily Settings (fixed for all messages that day) ---")

    rotor_order = prompt_rotor_order()
    ring_settings = prompt_ring_settings(3)
    reflector_name = prompt_reflector(
        "Reflector (B/C, default B): ",
        ReflectorName.B,
        {ReflectorName.B, ReflectorName.C},
    )
    plug_pairs = prompt_plugboard()

    print("\n--- Per-Message Settings (ground setting) ---")
    ground_setting = input("Enter ground setting (3 letters, e.g. AAA): ")

    print("\n--- Operator Choice (message key, encrypted) ---")
    message_key_encrypted = input("Enter encrypted message key (3 letters, e.g. QWE): ")

    config = EnigmaConfig(
        key=ground_setting,
        mode=MachineModeName.WEHRMACHT,
        rotor_order=rotor_order,
        ring_settings=ring_settings,
        reflector_name=reflector_name,
        plugboard_pairs=plug_pairs,
    )
    _, message_key = process_config(config, message_key_encrypted)

    text = read_message("\nEnter message to encrypt: ")
    if not text:
        return "No message entered."

    config = replace(config, key=message_key)
    _, encrypted = process_config(config, text)
    _, decrypted = process_config(config, encrypted)

    return (
        f"Rotor order: {' '.join(rotor_order)}\n"
        f"Ring settings: {' '.join(str(item) for item in ring_settings)}\n"
        f"Reflector: {reflector_name}\n"
        f"Message key decrypted: {message_key}\n"
        f"Plaintext:  {text}\n"
        f"Ciphertext: {encrypted}\n"
        f"Decrypted: {decrypted}"
    )


def main() -> None:
    print("=== ENIGMA MACHINE SIMULATOR (A-Z) ===")
    print("0 - Daily Key Sheet (historical simulation)")
    print("1 - Wehrmacht / 3-rotor")
    print("2 - Naval / 3-rotor")
    print("3 - M4 (4th thin rotor + thin reflector)")

    commands: dict[str, Callable[[], str]] = {
        "0": run_daily_key_sheet,
        "1": partial(run_three_rotor, MachineModeName.WEHRMACHT, ReflectorName.B),
        "2": partial(run_three_rotor, MachineModeName.NAVAL, ReflectorName.C),
        "3": run_m4,
    }

    try:
        choice = input("\nSelect mode: ").strip()
        command = commands.get(choice)
        if command is None:
            print("Invalid choice.")
            return
        print(command())
    except ValueError as exc:
        print(f"Configuration error: {exc}")
    except (EOFError, KeyboardInterrupt):
        print("\nInput ended.")


if __name__ == "__main__":
    main()
