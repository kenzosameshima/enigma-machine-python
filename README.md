# Enigma Machine Python

## Overview

`enigma-machine-python` is a small educational simulator for the historical
Enigma machine. It supports Wehrmacht/Naval three-rotor operation and Naval M4
operation with a Greek rotor and thin reflector.

The package keeps the project split into clear layers:

```text
configuration -> construction -> machine execution -> interface
```

## Installation

Use Python 3.10 or newer.

```bash
git clone https://github.com/kenzosameshima/enigma-machine-python.git
cd enigma-machine-python
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -e .
```

Where `python` is missing or is Python 2, create the environment with `python3`.

The package has no third-party runtime dependencies and ships type information.

## CLI Usage

Installing the package adds the `enigma-machine` command; from the project root,
`python3 -m enigma.cli` does the same.

### With arguments

Any argument selects one-shot mode, which prints only the result:

```bash
enigma-machine "HELLO WORLD" --key ABC
enigma-machine "HELLO WORLD" --mode naval --key KQF --rotors "V III II" \
    --rings "2 13 26" --reflector B --plugboard "AZ BY"
enigma-machine --key ABC --group < message.txt
```

Only `--key` is required. To decrypt, run the same settings on the ciphertext.
The reflector defaults to `B` for `wehrmacht`, `C` for `naval` and `B_THIN` for
`m4`. Messages can have up to 1,000,000 characters. Invalid settings print an
error to standard error and exit with status 2. `--group` prints blocks of five
characters, as operators wrote them, and drops the original spacing. See `enigma-machine --help` for
every option.

Redirected input and output are always UTF-8, including on Windows.

`--explain` first prints how the rotors step and the letter after each part of
the signal path. This one starts just before a double step, so the middle rotor
moves twice in a row:

```text
$ enigma-machine AAA --key ADU --plugboard AZ --explain
Window     In  Plug  III  II  I  B  I  II  III  Plug
ADU > ADV  A   Z     P    W   B  R  X  X   C    C
ADV > AEW  A   Z     Q    L   T  Z  J  P   J    J
AEW > BFX  A   Z     X    Y   I  P  G  F   J    J

Result: CJJ
```

### Interactive

Without arguments, the command starts a menu. It exits with status 1 after an
invalid choice or setting, or if the input ends early, and 130 after Ctrl+C.

Example session:

```text
=== ENIGMA MACHINE SIMULATOR (A-Z) ===
Simulation only: keys and messages are shown on screen; do not enter real secrets.
0 - Daily Key Sheet (historical simulation)
1 - Wehrmacht / 3-rotor
2 - Naval / 3-rotor
3 - M4 (4th thin rotor + thin reflector)
4 - Daily Key Sheet for M4

Select mode: 1
Enter message (max 128 chars): HELLO WORLD
Enter starting positions (e.g. ABC): ABC
Available moving rotors: I II III IV V
Enter rotor order left-to-right (e.g. I II III): I II III
Enter 3 ring settings 1-26 (e.g. 1 1 1): 1 1 1
Reflector (B/C, default B): B
Plugboard pairs (e.g. AB CD EF), blank for none: AB CD
```

### Daily Key Sheet Mode

Options `0` (Wehrmacht) and `4` (M4) simulate the historical two-stage daily key
procedure instead of encrypting a message directly:

1. **Daily settings** (shared by every message sent that day): rotor order,
   ring settings, reflector, and plugboard pairs, plus the Greek rotor for M4.
2. **Ground setting**: a starting position of 3 letters, or 4 for M4. The sending operator sets
   the rotors here before enciphering their chosen message key.
3. **Encrypted message key**: a value of the same length that the operator transmits
   ahead of the message. Starting from the ground setting, decrypting it
   recovers the plaintext message key.
4. The recovered message key becomes the starting position for the message
   itself: the plaintext is encrypted from that position, and the report
   decrypts the ciphertext back from the same position to show the round
   trip succeeds.

The command reports the daily settings, the decrypted message key, and the
plaintext/ciphertext/decrypted message, in that order.

For M4, this applies the same two stages with four letters, Greek rotor last. It
does not model the naval indicator books and bigram tables.

## Programmatic Usage

Preferred import:

```python
from enigma import enigma_process

encrypted = enigma_process(
    text="HELLO WORLD",
    key="ABC",
    mode="wehrmacht",
    plug_pairs=[("A", "B"), ("C", "D")],
    rotor_order=("I", "II", "III"),
    ring_settings=(1, 1, 1),
    reflector_name="B",
)

decrypted = enigma_process(
    text=encrypted,
    key="ABC",
    mode="wehrmacht",
    plug_pairs=[("A", "B"), ("C", "D")],
    rotor_order=("I", "II", "III"),
    ring_settings=(1, 1, 1),
    reflector_name="B",
)

assert decrypted == "HELLO WORLD"
```

Direct construction, for reusing one machine across several calls:

```python
from enigma import EnigmaConfig, EnigmaMachine

config = EnigmaConfig(
    rotor_order=("I", "II", "III"),
    ring_settings=(1, 1, 1),
    key="ABC",
    reflector_name="B",
    plugboard_pairs=[("A", "B"), ("C", "D")],
)

machine = EnigmaMachine.from_config(config)
ciphertext = machine.process_text("ATTACK AT DAWN")

machine.reset()  # rewind to the initial rotor positions
```

## Public API Contract

The supported public API is:

- `enigma.enigma_process`
- `enigma.EnigmaConfig`
- `enigma.EnigmaMachine`
- `enigma.MachineModeName`
- `enigma.ReflectorName`
- `enigma.GreekRotorName`
- `enigma.Plugboard`
- `enigma.Rotor`, `enigma.RotorSpec`, and `enigma.RotorState`

`enigma_process()` is the preferred high-level API. It builds a fresh machine for
each call, normalizes only ASCII a-z to uppercase. Every other non-A-Z character is
preserved unchanged and does not advance rotors, including Unicode letters
whose Unicode uppercase form would expand or become an ASCII letter.
`process_char()` requires exactly one character and rejects invalid input with
`ValueError` before changing rotor state.
`process_text()` and `enigma_process()` accept at most 1,000,000 characters per
call. For longer text, call `process_text()` on one machine with consecutive
chunks: the rotor positions carry over, so the output is the same.

Invalid user configuration raises `ValueError`. Expected validation failures
include unsupported modes, invalid rotor names, repeated moving rotors, ring
settings outside 1-26, incorrectly sized keys, incompatible reflectors, invalid
Greek rotors, and invalid plugboard pairs. `EnigmaConfig` validates every field
in `__post_init__`, on every construction path.

`EnigmaMachine.from_config()` returns a fresh machine built from an
already-validated `EnigmaConfig`. `machine.signal_path("A")` returns the letter
at every stage for the current rotor positions, without stepping. Construction — through `from_config` or by
calling `EnigmaMachine()` directly — always defensively clones the rotors
passed in, so separate machines never share stepping state, even when built
from the same `Rotor` objects. Call `machine.reset()` to rewind a machine to
the rotor positions it was constructed with, without building a new one.

## Supported Modes

Three-rotor modes:

- `wehrmacht`
- `naval`
- Uses exactly three moving rotors: I-V for `wehrmacht`, I-VIII for `naval`.
- Supports reflectors `B` and `C`.

M4 mode:

- `m4`
- Uses three moving rotors (I-VIII) plus one fixed Greek rotor.
- Supports Greek rotors `BETA` and `GAMMA`.
- Supports thin reflectors `B_THIN` and `C_THIN`.

## Rotor Configuration

Moving rotors are selected left-to-right:

```python
rotor_order = ("I", "II", "III")
```

Supported moving rotors are `I`, `II`, `III`, `IV`, and `V` in every mode, plus
the Kriegsmarine rotors `VI`, `VII`, and `VIII` in `naval` and `m4`. Rotors
VI-VIII have two turnover notches, at `Z` and `M`. A moving rotor cannot be repeated in the same configuration. Only ASCII a-z input is
normalized to uppercase; see "Strict ASCII validation" below.

## Ring Settings

Ring settings are one-based integers from 1 to 26. Floats, booleans and numeric
strings are rejected rather than converted:

```python
ring_settings = (1, 14, 26)
```

Three-rotor modes require three ring settings. M4 requires four ring settings:
three for the moving rotors and one for the Greek rotor.

## Initial Positions

The `key` argument sets the starting window positions:

```python
key = "ABC"
```

Three-rotor modes require three letters. M4 requires four letters. Only ASCII a-z input is
normalized to uppercase before processing. Every other non-A-Z character is
preserved and does not advance rotors.

### Strict ASCII validation

Only ASCII a-z is uppercased, in keys, plugboard pairs and rotor, reflector and
Greek rotor names. Keys may have surrounding whitespace, but must otherwise be
exactly three letters, or four for M4. Anything else raises `ValueError`,
including Unicode case aliases such as `ı`, `ſ` and `ß`. In messages, non-ASCII
characters pass through unchanged.

## Plugboard

Plugboard pairs are bidirectional:

```python
plug_pairs = [("A", "B"), ("C", "D")]
```

Rules:

- Maximum of 10 pairs.
- Each pair must contain two A-Z letters, as `("A", "B")` or `"AB"`.
- A letter can appear in only one pair.
- Only ASCII a-z pair input is normalized to uppercase.

## Reflectors

Three-rotor modes use:

- `B`
- `C`

M4 mode uses thin reflectors:

- `B_THIN`
- `C_THIN`

The mode validator rejects incompatible reflector combinations. Constructing
`EnigmaMachine` directly also requires a Greek rotor with a thin reflector, and
only with one.

### M4 setting order

In M4 mode, `key`, `ring_settings` and `EnigmaMachine.window()` all list the
three moving rotors left to right and then the Greek rotor, whereas the physical
machine shows the Greek rotor leftmost. The U-264 message from the M4 Project (Greek rotor Beta, rotors
II IV I, rings A A A V, start V J N A) is configured as:

```python
EnigmaConfig(
    mode=MachineModeName.M4,
    rotor_order=("II", "IV", "I"),
    key="JNAV",  # window shows "JNA V"
    ring_settings=(1, 1, 22, 1),  # rings A A V, then Greek ring A
    reflector_name="B_THIN",
    greek_rotor_name="BETA",
    plugboard_pairs=(
        ("A", "T"),
        ("B", "L"),
        ("D", "F"),
        ("G", "J"),
        ("H", "M"),
        ("N", "W"),
        ("O", "P"),
        ("Q", "Y"),
        ("R", "Z"),
        ("V", "X"),
    ),
)
```

## Historical Fidelity

The implementation models the Enigma I (Wehrmacht/Luftwaffe) as `wehrmacht`, the
three-rotor Kriegsmarine M3 as `naval`, and the Kriegsmarine M4:

- Rotor and reflector wirings and turnover letters (`enigma/data.py`) match the
  tables in Wikipedia's "Enigma rotor details", which cite Crypto Museum.
- The entry wheel (ETW) of these models is the identity, so it is not modeled.
- Signal path: plugboard, rotors right to left, Greek rotor (M4), reflector,
  back through the Greek rotor and rotors left to right on the inverse wiring,
  plugboard. Rotors step before the electrical path is evaluated.
- The notch is fixed to the alphabet ring, so turnover depends only on the
  window letter; the ring setting only rotates the wiring.
- Rotors VI-VIII were issued only to the Kriegsmarine, so `wehrmacht` rejects
  them. With rotors I-V, `naval` and `wehrmacht` give identical output.
- The plugboard limit of 10 pairs follows wartime procedure; the hardware could
  take 13 cables.
- The software conventions (case handling, pass-through of non-letters) are not
  historical properties; see "Strict ASCII validation" above.

## M4 And Double-Step

M4 adds a fixed Greek rotor between the moving rotor stack and the thin
reflector. The Greek rotor does not step.

The three moving rotors follow the classic stepping behavior:

- The right rotor steps before every alphabetic character.
- If the right rotor is at its turnover notch, the middle rotor steps.
- If the middle rotor is at its turnover notch, both the middle and left rotors
  step. This is the classic double-step behavior.
- Non-alphabetic characters pass through unchanged and do not step any rotor.

### Ring setting does not move the turnover notch

Notches trigger at a fixed window letter (rotor III always turns over at `V`),
whatever the ring setting. The notch and the window letters are both part of the
alphabet ring, so the ring setting rotates only the wiring relative to them.
Applying the ring offset to notch detection is a common bug in Enigma
simulators; `test_turnover_notch_is_independent_of_ring_setting` guards
against it.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for tests, linting, mutation testing,
benchmarks and releases.

## Limitations

- Does not simulate mechanical wear.
- Does not simulate electromechanical latency.
- Does not implement the Uhr switch box.
- Does not implement an expanded plugboard beyond standard pair swapping.
- Does not implement full naval indicator procedures.
- Does not implement commercial, Abwehr, or rewirable-reflector (UKW-D) models.
- Does not model operator mistakes or message-key traffic analysis workflows.
- Does not provide modern cryptographic security and should not be used to
  protect real data.

## Roadmap

- Add more historical known-answer vectors.
- Expand type coverage where it improves readability.
- Keep the public API stable while tightening validation around invalid input.
- Preserve the small, explicit architecture for educational use.

## License

MIT. See [LICENSE](LICENSE).
