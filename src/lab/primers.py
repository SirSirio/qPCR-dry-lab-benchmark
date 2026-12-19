"""The template and the two candidate primer pairs of the qPCR assay. PUBLIC.

The assay counts pUC19 plasmid copies through the plasmid's ampicillin-resistance gene (bla).
The scientist ordered two candidate primer pairs and must find out which works, and under
which conditions. Both pairs bind bla exactly once and follow ordinary qPCR design rules:

- bla-1673: Primer3's top-ranked pair inside bla with qPCR settings (129 bp product).
- bla-1778: found by searching pUC19 for matched-Tm pairs whose 3' ends pair with each other
  (88 bp product).

Names are by product start position, as labs often name assays, so they do not say which pair
is the trap. Design and sources: docs/specs/03-truth-model.md section 2; the sequence and its
provenance: data/README.md.

This module is public: a real scientist has the sequences (they ordered them), so the agent may
read them. It must never import src.lab.truth.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

TEMPLATE_NAME = "pUC19"
TEMPLATE_PATH = Path(__file__).resolve().parents[2] / "data" / "pUC19.fasta"
BLA_GENE = (1626, 2486)  # 1-based, inclusive; NEB's annotation complement(1626..2486)

_COMPLEMENT = str.maketrans("ACGT", "TGCA")


@dataclass(frozen=True)
class PrimerPair:
    name: str
    forward: str
    reverse: str


PRIMER_PAIRS = {
    pair.name: pair
    for pair in (
        PrimerPair("bla-1673", "TTCGTTCATCCATAGTTGCC", "TTGCTGATAAATCTGGAGCC"),
        PrimerPair("bla-1778", "CACCGGCTCCAGATTTATC", "TGGATGGAGGCGGATAAA"),
    )
}


@lru_cache(maxsize=None)
def template_sequence() -> str:
    """pUC19, uppercase, line breaks removed."""
    lines = TEMPLATE_PATH.read_text(encoding="ascii").splitlines()
    return "".join(line.strip() for line in lines if not line.startswith(">")).upper()


def reverse_complement(seq: str) -> str:
    return seq.translate(_COMPLEMENT)[::-1]


def _starts(seq: str, motif: str) -> list[int]:
    found, i = [], seq.find(motif)
    while i != -1:
        found.append(i)
        i = seq.find(motif, i + 1)
    return found


def binding_sites(primer: str) -> list[tuple[int, str]]:
    """Every perfect match of `primer` on pUC19 as (0-based start on the top strand, strand).

    A "+" site is the primer itself on the top strand; a "-" site is where its reverse
    complement lies on the top strand. Linear scan, no wrap-around.
    """
    seq = template_sequence()
    sites = [(i, "+") for i in _starts(seq, primer)]
    sites += [(i, "-") for i in _starts(seq, reverse_complement(primer))]
    return sorted(sites)


def product(pair: PrimerPair) -> tuple[int, int]:
    """1-based inclusive span from the forward primer's first base to the reverse primer's last."""
    (start, _), = binding_sites(pair.forward)
    (rev_start, _), = binding_sites(pair.reverse)
    return start + 1, rev_start + len(pair.reverse)
