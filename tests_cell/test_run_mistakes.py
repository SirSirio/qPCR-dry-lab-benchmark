"""What the user sees after a mistake in an experiment."""

from tests_cell.run_bench import assert_nothing_left, command, write  # noqa: F401

PLATES = 'PLATES = {"P1": "incubator"}\n'
OPTIONS = ("--speed", "200", "--no-page")

WRONG_PLACE = PLATES + '''
async def main(lab):
    await there(lab)

async def there(lab):
    await lab.together(lab.move("P1", "centrifug"))
'''
WRONG_NAME = PLATES + '''
async def main(lab):
    await lab.move("P1", target)
'''


def test_a_wrong_place_name(command, write):
    path = write(WRONG_PLACE)
    run = command(path, *OPTIONS)
    code, output = run.end()
    assert code == 2, output
    assert "P1 cannot go to centrifug: there is no place 'centrifug'" in output and "Traceback" not in output
    assert f'File "{path}", line 7' in output
    assert [line["kind"] for line in run.lines()] == ["appeared"]       # nothing has moved
    assert output.splitlines()[-1].split()[:2] == ["P1", "incubator.slot1"]
    assert_nothing_left(run)


def test_a_mistake_in_python(command, write):
    path = write(WRONG_NAME)
    run = command(path, *OPTIONS)
    code, output = run.end()
    assert code == 2, output
    assert "NameError: name 'target' is not defined" in output
    assert output.count("File ") == 1 and f'File "{path}", line 4, in main' in output
    assert_nothing_left(run)


def test_a_mistake_that_shows_while_the_file_is_loaded(command, write):
    path = write("import no_such_thing\n" + WRONG_NAME)
    run = command(path, *OPTIONS)
    code, output = run.end()
    assert code == 2, output
    assert "ModuleNotFoundError: No module named 'no_such_thing'" in output
    assert output.count("File ") == 1 and f'File "{path}", line 1' in output
