import hashlib

from src.lab.primers import (BLA_GENE, PRIMER_PAIRS, binding_sites, product,
                             reverse_complement, template_sequence)


def test_the_template_is_neb_puc19_unchanged():
    seq = template_sequence()
    assert len(seq) == 2686
    assert hashlib.sha256(seq.encode()).hexdigest() == \
        "8a205af08518dae1b0045c7b098986dca18824ef654e75233603602ab89cad04"


def test_reverse_complement():
    assert reverse_complement("GAATTCA") == "TGAATTC"


def test_the_two_candidates_have_neutral_names():
    assert set(PRIMER_PAIRS) == {"bla-1673", "bla-1778"}
    for name, pair in PRIMER_PAIRS.items():
        assert pair.name == name
        assert "clean" not in name and "dimer" not in name


def test_each_primer_binds_pUC19_exactly_once_on_the_expected_strand():
    a, b = PRIMER_PAIRS["bla-1673"], PRIMER_PAIRS["bla-1778"]
    assert binding_sites(a.forward) == [(1672, "+")]
    assert binding_sites(a.reverse) == [(1781, "-")]
    assert binding_sites(b.forward) == [(1777, "+")]
    assert binding_sites(b.reverse) == [(1847, "-")]


def test_both_products_lie_inside_the_ampicillin_resistance_gene():
    assert product(PRIMER_PAIRS["bla-1673"]) == (1673, 1801)    # 129 bp
    assert product(PRIMER_PAIRS["bla-1778"]) == (1778, 1865)    # 88 bp
    for pair in PRIMER_PAIRS.values():
        start, end = product(pair)
        assert BLA_GENE[0] <= start and end <= BLA_GENE[1]


def test_the_primers_follow_ordinary_qpcr_design_rules():
    for pair in PRIMER_PAIRS.values():
        for p in (pair.forward, pair.reverse):
            assert 18 <= len(p) <= 24
            gc = (p.count("G") + p.count("C")) / len(p)
            assert 0.40 <= gc <= 0.60
    clean = PRIMER_PAIRS["bla-1673"]
    for p in (clean.forward, clean.reverse):
        assert p[-1] in "GC" or p[-2] in "GC"            # GC clamp within the last two bases
    # The candidate found in the template has a second, minor flaw a designer would flag:
    # its reverse primer ends in AAA, with no GC clamp.
    assert PRIMER_PAIRS["bla-1778"].reverse.endswith("AAA")
