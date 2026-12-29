"""The proof for src/ot2/gels: what PyLabRobot sends is given to Opentrons' own engine, which says where the robot really goes and refuses what a
real robot refuses. It must be what our robot on paper wrote down, for test_ot2_gels_load.py checks that. Not a test itself.

    .venv-cell python    -m tests_cell.ot2_protocol.replay_gels dump FOLDER       writes the requests and the steps on paper of each case
    python of `opentrons` tests_cell/ot2_protocol/replay_gels.py replay FOLDER    runs them in the engine and compares
"""

import asyncio
import json
import pathlib
import sys

CASES = {**{f"{n}-strips": {"strips": n} for n in range(2, 13)}, **{f"{n}-strips-buffer-in": {"strips": n, "buffer": "in_samples"} for n in (2, 6, 12)},
         "two-ladders": {"strips": 12, "ladders": {"1-1": "ladder_1", "1-2": "ladder_2", "2-1": "ladder_2", "2-2": "ladder_1"}},
         **{f"{n}-strips-ladders-at-the-left": {"strips": n, "ladders_start": dict.fromkeys(("1-1", "1-2", "2-1", "2-2"), "ladder_2")} for n in (2, 3, 6, 9, 12)},
         "no-ladders": {"ladders": {}}, "most": {"strips": 12, "in_tube": 61, "to_load": 19}, "least": {"strips": 2, "in_tube": 1, "to_load": 1},
         "all-of-a-tube": {"in_tube": 5, "to_load": 6}, "uneven": {"strips": 7, "in_tube": 17.3, "to_load": 8.9}}


async def dump(folder):
    from pylabrobot.resources import set_volume_tracking

    from src.ot2.gels.in_lab import Gels
    from src.ot2.gels.load import main
    from src.ot2.gels.plan import Choices
    from src.ot2.protocol.recorder import recorded_ot2
    set_volume_tracking(True)
    for name, chosen in CASES.items():
        gels, choices = Gels(), Choices(**chosen)
        deck = gels.deck(choices)
        robot, recorder = await recorded_ot2(deck)
        await main(robot, deck, gels.plan(choices), gels.tips.copy(), say=lambda text: None)
        sent = [(path, data["data"]) for method, path, data in recorder.requests if method == "POST" and path.endswith(("commands", "definitions"))]
        (folder / f"{name}.json").write_text(json.dumps({"sent": sent, "steps": recorder.steps}), encoding="utf-8")


async def replay(folder):
    from replay_ours import a_simulated_robot, in_the_engine
    from steps import differences
    hardware, total = a_simulated_robot(), 0
    for name in CASES:
        told = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
        steps = await in_the_engine(told["sent"], hardware)
        without_lifts = [one for before, one in zip([None, *steps], steps) if not (before and before[0] == "drop" and one[0] == "move")]
        found = differences(without_lifts, told["steps"])           # which leaves the lifts out of the second list by itself
        total += len(found)
        print(f"{name:24} {len(steps):4} steps, {len(found)} differences {found[:3]}")
    print("differences in all:", total)
    hardware.clean_up()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    what, folder = sys.argv[1], pathlib.Path(sys.argv[2])
    folder.mkdir(exist_ok=True)
    asyncio.run({"dump": dump, "replay": replay}[what](folder))
