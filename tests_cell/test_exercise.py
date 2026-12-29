"""star.cmd: a script of my_experiments with the true robot, while nothing in my_experiments changes."""

import pytest

from src.exercise import __main__ as exercise

PATCH = """--- a/player.py
+++ b/player.py
@@ -1,3 +1,4 @@
 import a
-SPEED = 1
+import motion
+
 def play():
@@ -9,3 +10,2 @@
     walk()
-    old()
     end()
"""
PLAYER = "import a\nSPEED = 1\ndef play():\n    walk()\n    more()\n    walk()\n    old()\n    end()\n"
WANTED = "import a\nimport motion\n\ndef play():\n    walk()\n    more()\n    walk()\n    end()\n"


def test_the_changes_are_found_by_their_lines():
    assert exercise.patched(PLAYER, PATCH) == WANTED
    assert exercise.patched("# a line more\n" + PLAYER, PATCH) == "# a line more\n" + WANTED


def test_a_player_that_has_them_already_stays_as_it_is():
    assert exercise.patched(WANTED, PATCH) == WANTED


def test_another_player_is_refused_and_not_half_changed():
    with pytest.raises(exercise.DoesNotFit, match="SPEED|import a"):
        exercise.patched(PLAYER.replace("SPEED = 1", "SPEED = 2"), PATCH)


def test_the_real_patch_holds_what_it_promises():
    patch = (exercise.HERE / "player.patch").read_text(encoding="utf-8")
    new = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
    old = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("-"))
    assert "show_star(viewer)" in new and "motion.trip(" in new and "stay=self.stay" in new and "motion.tip_on()" in new and "motion.tip_off()" in new
    assert "watch(star" in new and "story.hear(" in new and "sentence(" in new and "round_of(" in new
    assert "SPEED = {" in old and "def _walk" in old


def test_the_first_line_says_which_pylabrobot_runs(tmp_path, monkeypatch):
    package = tmp_path / "pylabrobot-source" / "pylabrobot"
    (package / "lib" / "liquid_handling").mkdir(parents=True)
    spec = type("Spec", (), {"origin": str(package / "__init__.py")})
    monkeypatch.setattr(exercise.importlib.util, "find_spec", lambda name: spec)
    assert "the installed one, without our repairs" in exercise.which_pylabrobot()
    (package / "lib" / "liquid_handling" / "liquid_sharing.py").touch()
    assert "our repaired copy (pylabrobot-source)" in exercise.which_pylabrobot()


def test_the_repaired_pylabrobot_stands_first_if_it_is_there(tmp_path, monkeypatch):
    monkeypatch.setattr(exercise.sys, "path", ["installed"])
    monkeypatch.setenv("PYTHONPATH", "before")
    monkeypatch.setattr(exercise, "ROOT", tmp_path / "main" / ".claude" / "worktrees" / "one")
    exercise.take_the_repaired_pylabrobot()
    assert exercise.sys.path == ["installed"], "without the folder nothing changes"
    package = tmp_path / "main" / "pylabrobot-source" / "pylabrobot"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    exercise.take_the_repaired_pylabrobot()
    assert exercise.sys.path == [str(package.parent), "installed"]
    assert exercise.os.environ["PYTHONPATH"].split(exercise.os.pathsep) == [str(package.parent), "before"]
