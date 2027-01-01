# Contributing

## Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

To run Ruff before each commit, install the hooks once per clone:

```bash
pip install pre-commit
pre-commit install
```

## Checks

CI runs these on Python 3.10 to 3.14 on Linux, and on 3.14 on Windows:

```bash
python -m pytest --cov=enigma --cov-branch
python -m ruff check .
python -m ruff format --check .
python -m mypy enigma tests
```

## Tests

`pyproject.toml` owns the 90% coverage threshold. Tests use strict markers,
strict configuration, warnings as errors, strict xfails, and randomized order.
The `slow` marker is registered for future expensive checks; the current full
suite runs in about five seconds on the development machine, including coverage.
Reproduce an order with `--randomly-seed=<reported-seed>`; Hypothesis also prints
reproduction information on failure.

Coverage includes all 60 ordered moving-rotor triples with both three-rotor
modes and reflectors, and all BETA/GAMMA and thin-reflector combinations.
Hypothesis varies Unicode/ASCII text, keys, rings and disjoint plugboard pairs.
Tests cover inverse permutations, reciprocity, no fixed points, exact reset and
continuation, state isolation, immutable settings, validation messages, the
public imports/signature, and CLI error-and-exit behavior (there is no re-prompt).
The full-period checks start at AAA, verify 16,900 distinct windows and 26
double-steps, and keep the Greek rotor fixed for M4. Notch checks exhaust every
ring and window; turnover sequences cover every ordered triple.

Published Enigma I examples come from <https://kerryb.github.io/enigma/>.
The same I-V/B examples also exercise the compatible naval three-rotor mode.
For M4 BETA/GAMMA and non-default-ring turnover cases, `tests/reference_enigma.py`
implements an independent contact-pair model from the published wiring at
<https://www.cryptomuseum.com/crypto/enigma/wiring.htm>, without importing
`enigma`. These are explicitly differential tests, not claimed historical
message vectors. Published examples anchor the reference model separately.
`tests/test_historical.py` checks published messages the code did not generate:
Wikipedia "Enigma rotor details" (`AAAAA` to `BDZGO` / `EWTYX`, rotor I
ring-setting offset), German Wikipedia "Enigma (Maschine)" section "Funkspruch"
(indicator and message body with non-default rings, crossing a turnover), the
M4 Project U-264 message of 25 November 1942
(<https://ciphermachinesandcryptology.com/en/m4project.htm>), and the Crypto
Museum message P1030681 of 1 May 1945, which uses rotors V, VI and VIII
(<https://www.cryptomuseum.com/crypto/enigma/msg/p1030681.htm>).
`tests/test_known_answers.py` remains the pre-refactor characterization set;
its 225 string/number literals are unchanged.

## Mutation testing (local development only)

Cosmic Ray 8.7.0 is isolated in the optional `mutation` extra. Install it with
`python -m pip install -e ".[dev,mutation]"`. CI installs only `dev`, so it
neither installs nor runs Cosmic Ray.
The runner copies the source and tests into a new directory outside the
checkout so mutations cannot edit the working tree:

```bash
python tools/mutation.py /absolute/path/to/new-mutation-run
```

On Windows, use an absolute Windows path for that argument. The output contains
`mutation.toml`, source hashes, `session.sqlite` and complete `results.json`,
including survivor diffs. The targets are `rotors`, `machine`, `plugboard`, `config`, `modes` and
`alphabet`, so the shared ASCII normalizer is also mutated. The complete suite
runs with fixed random/Hypothesis seeds.
The timeout is 30 seconds per mutant. Preserve each run for before/after comparison.
Annotation-only and equivalent-in-domain mutants must be reported separately;
never change an expected ciphertext to kill or accommodate a mutant.

### Recorded results (2026-11-01)

These figures predate 3.0.0 and have not been measured again since.

| Snapshot | Mutants | Killed | Survived | Raw score |
| --- | ---: | ---: | ---: | ---: |
| Baseline `bc80ac6`, 79 tests | 500 | 408 | 92 | 81.60% |
| Character fixes and stricter tests, before plugboard cleanup | 525 | 455 | 70 | 86.67% |
| Before strict ASCII validation, 845 tests | 509 | 445 | 64 | 87.43% |

All use Cosmic Ray 8.7.0's standard operators on the five core modules.
The denominator changes because character validation adds mutation sites and
removing redundant plugboard conditions removes sites. Counts are raw: no
survivors are subtracted to inflate the score. The final run completed without
incompetent mutants, worker errors or timeouts. All 22 originally actionable
survivors were killed in the intermediate run; the final run additionally
kills the incorrectly sized inverse-table mutant. The five redundant-length
survivors disappeared with their production conditions.

The final 64 survivors comprise 55 changes solely to deferred annotations,
eight accepted equivalents listed below, and one intentionally unpinned
internal `validate_mode` keyword/positional signature. Annotation changes are
not claimed equivalent under introspection; they are outside the runtime
cipher-test target. All survivor diffs remain in the runner's `results.json`.

| Accepted equivalent | Reason within the supported domain |
| --- | --- |
| Key length `!=` to `is not` | CPython shares integer counts 3 and 4. |
| Construction `zip(strict=False)` | Validated sequences have matching lengths. |
| Reset `zip(strict=False)` | Rotor/snapshot counts match absent external structural edits. |
| Window rotor count `== 4` to `>= 4` | Supported construction has only 3 or 4 rotors. |
| Mode moving-rotor count `!=` to `is not` | CPython shares integer count 3. |
| Mode ring count `!=` to `is not` | CPython shares integer counts 3 and 4. |
| Inverse-table initial value 0 to 1 | Valid permutations overwrite every entry. |
| Inverse-table initial value 0 to -1 | Valid permutations overwrite every entry. |

Coverage after strict ASCII validation is 99.49% (469/470 statements,
116/118 branches). Remaining
coverage gaps are the CLI module-entry invocation and the always-true
right-rotor stepping decision. These are retained in the coverage denominator.

## Benchmark

```bash
python3 benchmarks/throughput.py               # this checkout
python3 benchmarks/throughput.py ../other-tree # another revision's checkout
```

Prints timings, throughput, peak traced memory and an output hash; matching
hashes confirm two revisions did identical work. The script uses the
`EnigmaConfig` API, so it runs only against revisions that have it.

## Release preparation

1. Run every check above.
2. Update the version in `pyproject.toml` and the heading in `CHANGELOG.md`.
3. After the pull request is merged, create an annotated tag on `main` and a
   GitHub release that summarizes compatibility and validation changes.

Do not publish to PyPI unless distribution is an explicit goal for that release.
