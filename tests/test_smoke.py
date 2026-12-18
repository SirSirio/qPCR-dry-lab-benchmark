def test_the_environment_is_the_one_this_project_was_designed_against():
    import pylabrobot, primer3
    assert pylabrobot.__version__ == "1.0.0b1"
    assert primer3.__version__ == "2.4.0"


def test_primer3_calc_tm_is_real():
    import primer3
    tm = primer3.calc_tm("GTAAAACGACGGCCAGT", mv_conc=50.0, dv_conc=1.5,
                         dntp_conc=0.2, dna_conc=250.0)
    assert 57.0 < tm < 59.0
