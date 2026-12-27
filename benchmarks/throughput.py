"""Throughput benchmark for whichever ``enigma`` package is importable.

Compare two revisions by running this script from each checkout, e.g.:

    git worktree add ../enigma-old <old-commit>
    python benchmarks/throughput.py              # current checkout
    python benchmarks/throughput.py ../enigma-old

Ring settings stay at 1 so both revisions produce the same output; the
printed hash confirms they did the same work.
"""

import hashlib
import random
import statistics
import sys
import timeit
import tracemalloc

if len(sys.argv) > 1:
    sys.path.insert(0, sys.argv[1])


from enigma import EnigmaConfig, EnigmaMachine, enigma_process

random.seed(1941)
TEXT = "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(100_000))
CONFIG = EnigmaConfig(
    rotor_order=("II", "IV", "V"),
    ring_settings=(1, 1, 1),
    key="BLA",
    reflector_name="B",
    plugboard_pairs=tuple(
        (pair[0], pair[1])
        for pair in ["AV", "BS", "CG", "DL", "FU", "HZ", "IN", "KM", "OW", "RX"]
    ),
)


def long_text() -> str:
    """Encipher 100k letters on a fresh machine."""

    return EnigmaMachine.from_config(CONFIG).process_text(TEXT)


def short_call() -> str:
    """Build a machine and encipher ten letters through the high-level API."""

    return enigma_process("HELLOWORLD", "ABC", plug_pairs=[("A", "B")])


def main() -> None:
    """Print timings, throughput, output hash and peak traced memory."""

    output = long_text()
    long_times = timeit.repeat(long_text, number=1, repeat=15)
    short_times = timeit.repeat(short_call, number=2000, repeat=15)
    tracemalloc.start()
    long_text()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    best = min(long_times)
    print(f"output sha1: {hashlib.sha1(output.encode()).hexdigest()[:12]}")
    print(
        f"100k letters: min {best * 1e3:.1f} ms, "
        f"median {statistics.median(long_times) * 1e3:.1f} ms, "
        f"best throughput {len(TEXT) / best / 1e3:.0f} kchar/s"
    )
    print(f"enigma_process, 10 letters: {min(short_times) / 2000 * 1e6:.1f} us/call")
    print(f"peak traced memory, 100k letters: {peak / 1024:.0f} KiB")


if __name__ == "__main__":
    main()
