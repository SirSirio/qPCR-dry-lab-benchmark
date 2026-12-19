import matplotlib

matplotlib.use("Agg")

from src.lab.truth_plot import plot_all  # noqa: E402


def test_the_three_pictures_are_written(tmp_path):
    paths = plot_all(tmp_path)
    assert sorted(p.name for p in paths) == ["cq_map_bla-1673.png", "cq_map_bla-1778.png", "ta_curves.png"]
    for p in paths:
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and p.stat().st_size > 10_000
