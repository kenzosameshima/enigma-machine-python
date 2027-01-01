"""Command-line interface for the Enigma machine, interactive or one-shot."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Collection, Sequence
from dataclasses import replace
from functools import partial

from .alphabet import (
    DEFAULT_ROTORS,
    ENIGMA_I_ROTORS,
    ascii_upper,
    validate_moving_rotor_names,
)
from .config import EnigmaConfig, validate_ring_settings
from .machine import MAX_TEXT_LENGTH, EnigmaMachine
from .modes import (
    GREEK_ROTORS,
    MODE_SPECS,
    GreekRotorName,
    MachineModeName,
    ReflectorName,
)
from .plugboard import normalize_pairs

MAX_MESSAGE_LENGTH = 128
DEFAULT_REFLECTORS = {
    MachineModeName.WEHRMACHT: ReflectorName.B,
    MachineModeName.NAVAL: ReflectorName.C,
    MachineModeName.M4: ReflectorName.B_THIN,
}


def split_list(raw: str) -> tuple[str, ...]:
    """Split a setting whose items are separated by spaces or commas."""

    return tuple(raw.replace(",", " ").split())


def parse_rings(parts: Sequence[str]) -> tuple[int, ...]:
    try:
        values = tuple(int(part) for part in parts)
    except ValueError:
        raise ValueError("Ring settings must be numeric") from None
    return validate_ring_settings(values)


def prompt_rotor_order(
    available: Collection[str] = ENIGMA_I_ROTORS,
) -> tuple[str, ...]:
    print("Available moving rotors: " + " ".join(sorted(available)))
    raw = ascii_upper(
        input("Enter rotor order left-to-right (e.g. I II III): ").strip()
    )
    parts = split_list(raw)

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

    parts = split_list(raw)
    if len(parts) != count:
        raise ValueError(f"Expected {count} ring settings")
    return parse_rings(parts)


def prompt_plugboard() -> tuple[tuple[str, str], ...]:
    raw = input("Plugboard pairs (e.g. AB CD EF), blank for none: ")
    return normalize_pairs(split_list(raw))


def prompt_reflector(
    prompt: str,
    default: ReflectorName,
    allowed: Collection[str],
) -> str:
    raw = ascii_upper(input(prompt).strip())
    reflector = raw or default.value
    if reflector not in allowed:
        raise ValueError("Reflector must be one of: " + ", ".join(sorted(allowed)))
    return reflector


def prompt_greek_rotor() -> str:
    raw = ascii_upper(input("Greek rotor (BETA/GAMMA, default BETA): ").strip())
    if not raw:
        return GreekRotorName.BETA.value
    if raw in GREEK_ROTORS:
        return raw
    raise ValueError("Greek rotor must be " + " or ".join(sorted(GREEK_ROTORS)))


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
    key = input("Enter starting positions (e.g. ABC): ")
    rotor_order = prompt_rotor_order(MODE_SPECS[mode].moving_rotors)
    ring_settings = prompt_ring_settings(3)
    reflector_name = prompt_reflector(
        f"Reflector (B/C, default {default_reflector.value}): ",
        default_reflector,
        MODE_SPECS[mode].allowed_reflectors,
    )
    config = EnigmaConfig(
        key=key,
        rotor_order=rotor_order,
        ring_settings=ring_settings,
        reflector_name=reflector_name,
        plugboard_pairs=prompt_plugboard(),
        mode=mode,
    )
    return round_trip(config, text)


def run_m4() -> str:
    """Run a four-rotor M4 message."""

    text = read_message("\nEnter message (max 128 chars): ")
    key = input("Enter starting positions (e.g. ABCD): ")
    rotor_order = prompt_rotor_order(MODE_SPECS[MachineModeName.M4].moving_rotors)
    ring_settings = prompt_ring_settings(4)
    greek_rotor_name = prompt_greek_rotor()
    reflector_name = prompt_reflector(
        "Thin reflector (B_THIN/C_THIN, default B_THIN): ",
        DEFAULT_REFLECTORS[MachineModeName.M4],
        MODE_SPECS[MachineModeName.M4].allowed_reflectors,
    )
    config = EnigmaConfig(
        key=key,
        rotor_order=rotor_order,
        ring_settings=ring_settings,
        greek_rotor_name=greek_rotor_name,
        reflector_name=reflector_name,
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
        MODE_SPECS[MachineModeName.WEHRMACHT].allowed_reflectors,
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="enigma-machine",
        description="Encrypt or decrypt text on a simulated Enigma machine. "
        "Without arguments, start the interactive menu.",
        epilog="Simulation only: do not use it to protect real secrets.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "text", nargs="?", help="message; read from standard input when omitted"
    )
    parser.add_argument(
        "--key", required=True, help="starting positions, e.g. ABC (four letters in m4)"
    )
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in MachineModeName],
        default=MachineModeName.WEHRMACHT.value,
        help="machine model (default: %(default)s)",
    )
    parser.add_argument(
        "--rotors",
        default=" ".join(DEFAULT_ROTORS),
        help='moving rotors, left to right (default: "%(default)s")',
    )
    parser.add_argument(
        "--rings", help='ring settings 1-26, e.g. "1 14 26" (default: all 1)'
    )
    parser.add_argument(
        "--reflector",
        help="B or C; B_THIN or C_THIN in m4 (default: "
        + ", ".join(f"{r.value} for {m.value}" for m, r in DEFAULT_REFLECTORS.items())
        + ")",
    )
    parser.add_argument(
        "--greek",
        default=GreekRotorName.BETA.value,
        help="m4 only: BETA or GAMMA (default: %(default)s)",
    )
    parser.add_argument("--plugboard", default="", help='letter pairs, e.g. "AB CD"')
    return parser


def run_arguments(arguments: Sequence[str]) -> int:
    """Process one message described entirely by command-line arguments."""

    parser = build_parser()
    options = parser.parse_args(arguments)
    mode = MachineModeName(options.mode)
    try:
        config = EnigmaConfig(
            mode=mode,
            key=options.key,
            rotor_order=split_list(options.rotors),
            ring_settings=(1,) * MODE_SPECS[mode].rotor_count
            if options.rings is None
            else parse_rings(split_list(options.rings)),
            reflector_name=DEFAULT_REFLECTORS[mode].value
            if options.reflector is None
            else options.reflector,
            greek_rotor_name=options.greek,
            plugboard_pairs=split_list(options.plugboard),
        )
        text = options.text
        if text is None:
            # Bounded read: room for the longest valid text, its final newline
            # and one more character that makes oversized input fail.
            text = sys.stdin.read(MAX_TEXT_LENGTH + 2).removesuffix("\n")
        print(process_config(config, text)[1])
    except ValueError as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        return 130
    return 0


def main(arguments: Sequence[str] | None = None) -> int:
    """Run once from arguments, or interactively without any."""

    arguments = sys.argv[1:] if arguments is None else arguments
    return run_arguments(arguments) if arguments else run_interactive()


def run_interactive() -> int:
    """Run one interactive command and return the process exit status."""

    print("=== ENIGMA MACHINE SIMULATOR (A-Z) ===")
    print(
        "Simulation only: keys and messages are shown on screen; "
        "do not enter real secrets."
    )
    print("0 - Daily Key Sheet (historical simulation)")
    print("1 - Wehrmacht / 3-rotor")
    print("2 - Naval / 3-rotor")
    print("3 - M4 (4th thin rotor + thin reflector)")

    commands: dict[str, Callable[[], str]] = {
        "0": run_daily_key_sheet,
        "1": partial(
            run_three_rotor,
            MachineModeName.WEHRMACHT,
            DEFAULT_REFLECTORS[MachineModeName.WEHRMACHT],
        ),
        "2": partial(
            run_three_rotor,
            MachineModeName.NAVAL,
            DEFAULT_REFLECTORS[MachineModeName.NAVAL],
        ),
        "3": run_m4,
    }

    try:
        choice = input("\nSelect mode: ").strip()
        command = commands.get(choice)
        if command is None:
            print("Invalid choice.")
            return 1
        print(command())
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nInput ended.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
