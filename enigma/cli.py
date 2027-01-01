"""Command-line interface for the Enigma machine, interactive or one-shot."""

from __future__ import annotations

import argparse
import errno
import io
import os
import sys
from collections.abc import Callable, Collection, Iterator, Sequence
from dataclasses import replace
from functools import partial

from .alphabet import (
    DEFAULT_ROTORS,
    ENIGMA_I_ROTORS,
    ascii_upper,
    is_base_letter,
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


def prompt_settings(mode: MachineModeName) -> EnigmaConfig:
    """Ask for everything but the key, which stays at the default AAA or AAAA."""

    spec = MODE_SPECS[mode]
    default_reflector = DEFAULT_REFLECTORS[mode]
    reflectors = "/".join(sorted(spec.allowed_reflectors))
    label = "Thin reflector" if spec.requires_greek else "Reflector"
    # Keyword arguments are evaluated in order, which is the order of the prompts.
    return EnigmaConfig(
        mode=mode,
        key="A" * spec.rotor_count,
        rotor_order=prompt_rotor_order(spec.moving_rotors),
        ring_settings=prompt_ring_settings(spec.rotor_count),
        greek_rotor_name=prompt_greek_rotor()
        if spec.requires_greek
        else GreekRotorName.BETA.value,
        reflector_name=prompt_reflector(
            f"{label} ({reflectors}, default {default_reflector.value}): ",
            default_reflector,
            spec.allowed_reflectors,
        ),
        plugboard_pairs=prompt_plugboard(),
    )


def run_message(mode: MachineModeName) -> str:
    """Encrypt one message and show that it decrypts."""

    text = read_message("\nEnter message (max 128 chars): ")
    example = "ABCD"[: MODE_SPECS[mode].rotor_count]
    key = input(f"Enter starting positions (e.g. {example}): ")
    return round_trip(replace(prompt_settings(mode), key=key), text)


def run_daily_key_sheet(mode: MachineModeName) -> str:
    """Simulate a historical daily key sheet."""

    spec = MODE_SPECS[mode]
    count = spec.rotor_count

    print("\n=== DAILY KEY SHEET MODE ===")
    print("Simulate a historical Enigma daily key setup.")
    print("\n--- Daily Settings (fixed for all messages that day) ---")
    daily = prompt_settings(mode)

    print("\n--- Per-Message Settings (ground setting) ---")
    ground_setting = input(
        f"Enter ground setting ({count} letters, e.g. {'A' * count}): "
    )

    print("\n--- Operator Choice (message key, encrypted) ---")
    message_key_encrypted = input(
        f"Enter encrypted message key ({count} letters, e.g. {'QWER'[:count]}): "
    )
    _, message_key = process_config(
        replace(daily, key=ground_setting), message_key_encrypted
    )

    text = read_message("\nEnter message to encrypt: ")
    if not text:
        return "No message entered."

    config = replace(daily, key=message_key)
    _, encrypted = process_config(config, text)
    _, decrypted = process_config(config, encrypted)

    greek_line = (
        f"Greek rotor: {daily.greek_rotor_name}\n" if spec.requires_greek else ""
    )
    return (
        f"Rotor order: {' '.join(daily.rotor_order)}\n"
        f"Ring settings: {' '.join(str(item) for item in daily.ring_settings)}\n"
        f"{greek_line}"
        f"Reflector: {daily.reflector_name}\n"
        f"Message key decrypted: {message_key}\n"
        f"Plaintext:  {text}\n"
        f"Ciphertext: {encrypted}\n"
        f"Decrypted: {decrypted}"
    )


def group_in_fives(text: str) -> str:
    """Replace the original spacing with blocks of five characters."""

    joined = "".join(text.split())
    return " ".join(joined[i : i + 5] for i in range(0, len(joined), 5))


def explain(config: EnigmaConfig, text: str) -> Iterator[str]:
    """Yield a table of the rotor stepping and signal path of each letter."""

    machine = EnigmaMachine.from_config(config)
    names = [rotor.name for rotor in machine.rotors]
    stages = ["In", "Plug", *reversed(names), machine.reflector_name, *names, "Plug"]
    window_width = len(f"{machine.window()} > {machine.window()}")

    yield "  ".join(["Window".ljust(window_width), *stages])
    for char in ascii_upper(text):
        if is_base_letter(char):
            before = machine.window()
            machine.step_rotors()
            path = zip(machine.signal_path(char), stages, strict=True)
            cells = [letter.ljust(len(stage)) for letter, stage in path]
            yield "  ".join([f"{before} > {machine.window()}", *cells]).rstrip()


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
    parser.add_argument(
        "--group",
        action="store_true",
        help="print blocks of five characters, dropping the original spacing",
    )
    parser.add_argument(
        "--explain",
        action="store_true",
        help="first show how the rotors step and the letter after each part",
    )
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
        result = process_config(config, text)[1]
        if options.group:
            result = group_in_fives(result)
        if options.explain:
            for line in explain(config, text):
                print(line)
            result = f"\nResult: {result}"
        print(result)
    except ValueError as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        return 130
    return 0


def use_utf8_when_redirected() -> None:
    """Read and write files and pipes as UTF-8 instead of the Windows code page.

    Both directions change together, so text piped through stays intact.
    Consoles already handle Unicode and are left alone. "utf-8-sig" skips the
    byte order mark that some Windows programs write at the start of a file.
    """

    for stream, encoding in ((sys.stdin, "utf-8-sig"), (sys.stdout, "utf-8")):
        if isinstance(stream, io.TextIOWrapper) and not stream.isatty():
            stream.reconfigure(encoding=encoding)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run once from arguments, or interactively without any."""

    use_utf8_when_redirected()
    arguments = sys.argv[1:] if arguments is None else arguments
    try:
        status = run_arguments(arguments) if arguments else run_interactive()
        sys.stdout.flush()
    except OSError as exc:
        # The reader, such as `head`, closed the pipe. Windows may report EINVAL.
        if exc.errno not in (errno.EPIPE, errno.EINVAL):
            raise
        # Python flushes standard output again on exit; give it somewhere to go.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    return status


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
    print("4 - Daily Key Sheet for M4")

    commands: dict[str, Callable[[], str]] = {
        "0": partial(run_daily_key_sheet, MachineModeName.WEHRMACHT),
        "1": partial(run_message, MachineModeName.WEHRMACHT),
        "2": partial(run_message, MachineModeName.NAVAL),
        "3": partial(run_message, MachineModeName.M4),
        "4": partial(run_daily_key_sheet, MachineModeName.M4),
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
    except EOFError:
        print("\nInput ended.")
        return 1
    except KeyboardInterrupt:
        print("\nInput ended.")
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
