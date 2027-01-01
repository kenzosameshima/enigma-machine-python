"""Interactive input/output contracts, with errors terminating the current command."""

import builtins
import re
import sys
from collections.abc import Callable
from functools import partial

import pytest
from reference_enigma import reference_process

from enigma import cli
from enigma.modes import MachineModeName, ReflectorName


@pytest.fixture(autouse=True)
def no_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide pytest's own arguments, so cli.main() starts the interactive menu."""

    monkeypatch.setattr(sys, "argv", ["enigma-machine"])


def feed(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> list[str]:
    iterator = iter(answers)
    prompts: list[str] = []

    def answer(prompt: str = "") -> str:
        prompts.append(prompt)
        return next(iterator)

    monkeypatch.setattr(builtins, "input", answer)
    return prompts


@pytest.mark.parametrize("mode", ["1", "2", "3"])
def test_main_happy_path(
    mode: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    m4 = mode == "3"
    answers = [mode, "hello world", "AAAA" if m4 else "AAA", "", ""]
    if m4:
        answers.append("")
    answers += ["", ""]
    prompts = feed(monkeypatch, answers)
    cli.main()
    output = capsys.readouterr().out
    assert ("Rotor window: [AAA A]" if m4 else "Rotor window: [AAA]") in output
    assert "Decrypted:  HELLO WORLD" in output
    assert "Encrypted:  " in output
    assert len(prompts) == len(answers)
    assert "Configuration error:" not in output


def test_daily_key_main(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # B/D/Z encodes AAA with I-II-III, UKW-B and AAA; also derived from
    # the published wiring in tests/reference_enigma.py, not pinned from production.
    answers = ["0", "", "", "", "", "AAA", "BDZ", "hello"]
    prompts = feed(monkeypatch, answers)
    cli.main()
    output = capsys.readouterr().out
    assert "Message key decrypted: AAA" in output
    assert "Decrypted: HELLO" in output
    assert len(prompts) == len(answers)


def test_main_invalid_choice_exits(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prompts = feed(monkeypatch, ["invalid"])
    cli.main()
    assert capsys.readouterr().out.endswith("Invalid choice.\n")
    assert len(prompts) == 1


@pytest.mark.parametrize("mode", ["0", "1", "2", "3", "4"])
def test_main_configuration_error_exits_without_reprompt(
    mode: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = [mode, "I II"] if mode in "04" else [mode, "hello", "AAA", "I II"]
    prompts = feed(monkeypatch, answers)
    cli.main()
    assert capsys.readouterr().out.endswith(
        "Configuration error: Rotor order must contain exactly 3 moving rotors\n"
    )
    assert len(prompts) == len(answers)


@pytest.mark.parametrize(
    ("prompt", "answer", "message"),
    [
        (
            cli.prompt_rotor_order,
            "I II",
            "Rotor order must contain exactly 3 moving rotors",
        ),
        (
            cli.prompt_rotor_order,
            "I II VI",
            "Moving rotors must be selected from I, II, III, IV, V",
        ),
        (cli.prompt_rotor_order, "I II II", "Moving rotors must be unique"),
        (lambda: cli.prompt_ring_settings(3), "1 2", "Expected 3 ring settings"),
        (lambda: cli.prompt_ring_settings(3), "1 x 3", "Ring settings must be numeric"),
        (
            lambda: cli.prompt_ring_settings(3),
            "0 1 1",
            "Ring settings must be between 1 and 26",
        ),
        (
            lambda: cli.prompt_ring_settings(3),
            "1 27 1",
            "Ring settings must be between 1 and 26",
        ),
        (
            cli.prompt_plugboard,
            "ABC",
            "Plugboard pair must contain exactly two letters: 'ABC'",
        ),
        (cli.prompt_plugboard, "1A", "Invalid plugboard pair: 1-A"),
        (cli.prompt_plugboard, "A1", "Invalid plugboard pair: A-1"),
        (cli.prompt_greek_rotor, "I", "Greek rotor must be BETA or GAMMA"),
        (
            lambda: cli.prompt_reflector(
                "Reflector: ", ReflectorName.B, {ReflectorName.B, ReflectorName.C}
            ),
            "D",
            "Reflector must be one of: B, C",
        ),
    ],
)
def test_invalid_prompt_branch(
    prompt: Callable[[], object],
    answer: str,
    message: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = feed(monkeypatch, [answer])
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        prompt()
    assert len(prompts) == 1


@pytest.mark.parametrize(
    ("command", "answers", "expected"),
    [
        (
            partial(cli.run_message, MachineModeName.WEHRMACHT),
            ["", "AAA", "", "", "", ""],
            "Encrypted:  \nDecrypted:  ",
        ),
        (
            partial(cli.run_message, MachineModeName.M4),
            ["", "AAAA", "", "", "", "", ""],
            "Encrypted:  \nDecrypted:  ",
        ),
        (
            partial(cli.run_daily_key_sheet, MachineModeName.WEHRMACHT),
            ["", "", "", "", "AAA", "BDZ", ""],
            "No message entered.",
        ),
    ],
)
def test_command_empty_message(
    command: Callable[[], str],
    answers: list[str],
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    feed(monkeypatch, answers)
    assert command().endswith(expected)


def test_cli_normalizes_names_and_separators(monkeypatch: pytest.MonkeyPatch) -> None:
    feed(monkeypatch, [" iii, ii, i ", "1, 26, 2", " az, by ", " gamma "])
    assert cli.prompt_rotor_order() == ("III", "II", "I")
    assert cli.prompt_ring_settings(3) == (1, 26, 2)
    assert cli.prompt_plugboard() == (("A", "Z"), ("B", "Y"))
    assert cli.prompt_greek_rotor() == "GAMMA"


@pytest.mark.parametrize("pair", ["\u0131Z", "\u017fZ", "Z\u0131", "Z\u017f"])
def test_cli_rejects_unicode_plug_aliases(
    pair: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    feed(monkeypatch, [pair])
    with pytest.raises(
        ValueError, match=f"^Invalid plugboard pair: {pair[0]}-{pair[1]}$"
    ):
        cli.prompt_plugboard()


@pytest.mark.parametrize(
    ("prompt", "answer", "message"),
    [
        (
            cli.prompt_rotor_order,
            "\u0131 II III",
            "Moving rotors must be selected from I, II, III, IV, V",
        ),
        (
            lambda: cli.prompt_reflector(
                "Reflector: ", ReflectorName.B, {ReflectorName.B, ReflectorName.C}
            ),
            "\u017f",
            "Reflector must be one of: B, C",
        ),
        (cli.prompt_greek_rotor, "\u00df", "Greek rotor must be BETA or GAMMA"),
    ],
)
def test_prompt_rejects_unicode_case_aliases(
    prompt: Callable[[], object],
    answer: str,
    message: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    feed(monkeypatch, [answer])
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        prompt()


def message_answers(mode: str, message: str) -> list[str]:
    """Menu choice through the last prompt of mode, using default settings."""
    if mode == "0":
        return [mode, "", "", "", "", "AAA", "BDZ", message]
    if mode == "4":
        return [mode, "", "", "", "", "", "AAAA", "AAAA", message]
    m4 = mode == "3"
    return [mode, message, "AAAA" if m4 else "AAA", *([""] * (5 if m4 else 4))]


@pytest.mark.parametrize("mode", ["0", "1", "2", "3", "4"])
def test_main_rejects_long_message_as_soon_as_entered(
    mode: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers = message_answers(mode, "A" * 129)
    if mode not in "04":
        answers = answers[:2]
    prompts = feed(monkeypatch, answers)
    cli.main()
    output = capsys.readouterr().out
    assert output.endswith(
        "Configuration error: Message must be at most 128 characters, got 129\n"
    )
    assert "Encrypted:" not in output
    assert "Ciphertext:" not in output
    assert len(prompts) == len(answers)


@pytest.mark.parametrize("mode", ["0", "1", "2", "3", "4"])
def test_main_accepts_message_of_exactly_128(
    mode: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    feed(monkeypatch, message_answers(mode, "A" * 128))
    cli.main()
    output = capsys.readouterr().out
    decrypted = output.rstrip("\n").rpartition("Decrypted:")[2].strip()
    assert decrypted.replace(" ", "") == "A" * 128


@pytest.mark.parametrize(("error", "status"), [(EOFError, 1), (KeyboardInterrupt, 130)])
@pytest.mark.parametrize(
    "answers", [[], ["0"], ["1"], ["3", "hello"], ["0", "", "", "", "", "AAA", "BDZ"]]
)
def test_main_end_of_input_or_interrupt_fails_without_traceback(
    answers: list[str],
    error: type[BaseException],
    status: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    iterator = iter(answers)

    def answer(prompt: str = "") -> str:
        for value in iterator:
            return value
        raise error

    monkeypatch.setattr(builtins, "input", answer)
    assert cli.main() == status
    assert capsys.readouterr().out.endswith("\nInput ended.\n")


@pytest.mark.parametrize(
    ("mode", "accepted"),
    [("0", False), ("1", False), ("2", True), ("3", True), ("4", True)],
)
def test_main_offers_naval_rotors_only_in_naval_modes(
    mode: str,
    accepted: bool,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    answers = message_answers(mode, "hello")
    answers[1 if mode in "04" else 3] = "VI VII VIII"
    feed(monkeypatch, answers)
    cli.main()
    output = capsys.readouterr().out
    assert ("rotors: I II III IV V VI VII VIII\n" in output) is accepted
    assert output.rstrip().endswith("HELLO") is accepted
    assert ("Configuration error: Moving rotors must" in output) is not accepted


@pytest.mark.parametrize("answers", [["9"], ["1", "hi", "AAA", "I II"]])
def test_main_returns_failure_status(
    answers: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    feed(monkeypatch, answers)
    assert cli.main() == 1


def test_main_warns_that_input_is_visible_and_not_protected(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    feed(monkeypatch, ["9"])
    cli.main()
    assert "do not enter real secrets" in capsys.readouterr().out


def test_m4_daily_key_sheet_matches_the_reference_machine(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The reference lists the Greek rotor first; the CLI lists it last.
    encrypted_key = reference_process(
        "ZKQF",
        order=("GAMMA", "V", "III", "II"),
        windows="DABC",
        rings=(26, 7, 2, 13),
        reflector="C_THIN",
        pairs=(("A", "Z"), ("B", "Y")),
    )
    answers = ["4", "V III II", "7 2 13 26", "GAMMA", "C_THIN", "AZ BY"]
    answers += ["ABCD", encrypted_key, "HELLO WORLD"]
    prompts = feed(monkeypatch, answers)
    assert cli.main() == 0
    assert capsys.readouterr().out.endswith(
        "Rotor order: V III II\n"
        "Ring settings: 7 2 13 26\n"
        "Greek rotor: GAMMA\n"
        "Reflector: C_THIN\n"
        "Message key decrypted: ZKQF\n"
        "Plaintext:  HELLO WORLD\n"
        "Ciphertext: KLTXE LRMDX\n"
        "Decrypted: HELLO WORLD\n"
    )
    assert len(prompts) == len(answers)
