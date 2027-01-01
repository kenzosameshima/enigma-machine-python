"""One-shot command-line use: result on stdout, errors on stderr with status 2."""

import io
import os
import subprocess
import sys

import pytest

from enigma import cli

NAVAL = ["--mode", "naval", "--key", "KQF", "--rotors", "V III II"]


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["AAAAA", "--key", "AAA"], "BDZGO"),
        (
            [
                "HELLO WORLD",
                *NAVAL,
                "--rings",
                "2,13,26",
                "--reflector",
                "b",
                "--plugboard",
                "az BY",
            ],
            "FXTTJ PMTAT",
        ),
        (
            [
                "hello world",
                "--mode",
                "m4",
                "--key",
                "zkqf",
                "--rotors",
                "v,iii,ii",
                "--rings",
                "7 2 13 26",
                "--greek",
                "gamma",
                "--reflector",
                "c_thin",
                "--plugboard",
                "AZ,BY",
            ],
            "KLTXE LRMDX",
        ),
    ],
)
def test_message_is_processed_without_prompting(
    arguments: list[str], expected: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(arguments) == 0
    assert capsys.readouterr() == (expected + "\n", "")


@pytest.mark.parametrize(
    ("mode", "key", "reflector", "rings"),
    [
        ("wehrmacht", "AAA", "B", "1 1 1"),
        ("naval", "AAA", "C", "1 1 1"),
        ("m4", "AAAA", "B_THIN", "1 1 1 1"),
    ],
)
def test_defaults_match_the_interactive_modes(
    mode: str,
    key: str,
    reflector: str,
    rings: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    short = ["HELLO", "--mode", mode, "--key", key]
    assert cli.main(short) == 0
    default = capsys.readouterr().out
    assert cli.main([*short, "--reflector", reflector, "--rings", rings]) == 0
    assert capsys.readouterr().out == default


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("HELLO WORLD", "ILBDA AMTAZ"),
        ("HEL LOWO\nRLD AA", "ILBDA AMTAZ KS"),
        ("", ""),
    ],
)
def test_group_prints_blocks_of_five(
    text: str, expected: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main([text, "--key", "AAA", "--group"]) == 0
    assert capsys.readouterr().out == expected + "\n"


def test_grouped_output_decrypts_to_the_same_letters(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["ATTACK AT DAWN 0600", "--key", "KQF", "--group"]) == 0
    ciphertext = capsys.readouterr().out.rstrip("\n")
    assert cli.main([ciphertext, "--key", "KQF", "--group"]) == 0
    assert capsys.readouterr().out == "ATTAC KATDA WN060 0\n"


def test_explain_shows_stepping_and_the_path_of_each_letter(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # ADU is the classic double-step: the middle rotor moves twice in a row.
    arguments = ["a-aa", "--key", "ADU", "--plugboard", "AZ", "--explain"]
    assert cli.main([*arguments, "--group"]) == 0
    explanation, _, result = capsys.readouterr().out.rpartition("\n\n")
    header, *rows = [line.split() for line in explanation.splitlines()]
    assert header == (
        "Window In Plug III II I B I II III Plug".split()  # noqa: SIM905
    )
    assert [row[:5] for row in rows] == [
        ["ADU", ">", "ADV", "A", "Z"],
        ["ADV", ">", "AEW", "A", "Z"],
        ["AEW", ">", "BFX", "A", "Z"],
    ]
    assert cli.main([*arguments[:-1], "--group"]) == 0
    plain = capsys.readouterr().out
    assert result == f"Result: {plain}"
    letters = plain.strip().replace("-", "")
    assert "".join(row[-1] for row in rows) == letters


def test_explain_without_letters_has_no_rows(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["123", "--mode", "m4", "--key", "AAAA", "--explain"]) == 0
    header, *rest = capsys.readouterr().out.splitlines()
    assert header.split()[2:7] == ["Plug", "III", "II", "I", "BETA"]
    assert rest == ["", "Result: 123"]


def test_arguments_come_from_the_command_line_by_default(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["enigma-machine", "AAAAA", "--key", "AAA"])
    assert cli.main() == 0
    assert capsys.readouterr().out == "BDZGO\n"


def test_message_is_read_from_standard_input_when_omitted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO("AAA\nAA\n"))
    assert cli.main(["--key", "AAA"]) == 0
    assert capsys.readouterr().out == "BDZ\nGO\n"


@pytest.mark.parametrize(("extra", "status"), [("", 0), ("A", 2)])
def test_standard_input_has_the_library_length_limit(
    extra: str, status: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = " " * 1_000_000 + extra + "\n"
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    if status == 0:
        assert cli.main(["--key", "AAA"]) == 0
        return
    with pytest.raises(SystemExit) as error:
        cli.main(["--key", "AAA"])
    assert error.value.code == status


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["HI"], "--key"),
        (["HI", "--key", "AB"], "Key must contain exactly 3 letters"),
        (["HI", "--key", "AAA", "--mode", "x"], "invalid choice: 'x'"),
        (["HI", "--key", "AAA", "--rotors", "I II"], "requires 3 rotor names"),
        (["HI", "--key", "AAA", "--rings", "1 x 1"], "Ring settings must be numeric"),
        (["HI", "--key", "AAA", "--rings", "1 1"], "requires 3 ring settings"),
        (["HI", "--key", "AAA", "--reflector", "D"], "Unknown reflector: D"),
        (["HI", "--key", "AAA", "--greek", "X"], "Unknown Greek rotor: X"),
        (["HI", "--key", "AAA", "--plugboard", "ABC"], "exactly two letters: 'ABC'"),
    ],
)
def test_invalid_arguments_exit_with_usage_error(
    arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as error:
        cli.main(arguments)
    output = capsys.readouterr()
    assert error.value.code == 2
    assert output.out == ""
    assert message in output.err


def test_interrupt_while_reading_input_has_no_traceback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Interrupted(io.StringIO):
        def read(self, size: int | None = -1, /) -> str:
            raise KeyboardInterrupt

    monkeypatch.setattr(sys, "stdin", Interrupted())
    assert cli.main(["--key", "AAA"]) == 130


@pytest.mark.parametrize(
    ("arguments", "stdin"),
    [
        (["AAAAA \u65e5\u672c", "--key", "AAA"], ""),
        (["--key", "AAA"], "AAAAA \u65e5\u672c"),
        # Some Windows programs start UTF-8 files with a byte order mark.
        (["--key", "AAA"], "\ufeffAAAAA \u65e5\u672c"),
    ],
)
def test_redirected_streams_use_utf8_on_any_code_page(
    arguments: list[str], stdin: str
) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "enigma.cli", *arguments],
        input=stdin.encode(),
        capture_output=True,
        env={**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"},
        check=False,
    )
    assert result.stderr == b""
    assert result.stdout.decode().rstrip("\r\n") == "BDZGO \u65e5\u672c"


def test_closed_output_pipe_has_no_traceback() -> None:
    # Far more output than a pipe buffers, as in `enigma-machine ... | head -1`.
    arguments = ["A" * 5000, "--key", "AAA", "--explain"]
    with subprocess.Popen(
        [sys.executable, "-m", "enigma.cli", *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as process:
        assert process.stdout is not None
        assert process.stderr is not None
        assert process.stdout.readline().startswith(b"Window")
        process.stdout.close()
        assert process.stderr.read() == b""
    assert process.returncode == 1


def test_undecodable_input_is_a_usage_error() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "enigma.cli", "--key", "AAA"],
        input=b"caf\xe9",
        capture_output=True,
        check=False,
    )
    assert (result.returncode, result.stdout) == (2, b"")
    assert b"Traceback" not in result.stderr
