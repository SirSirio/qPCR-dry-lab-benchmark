"""The second proof: what PyLabRobot sends for our protocol is given to Opentrons' own engine, which says where the robot really goes. Not a test.

    .venv-cell python    -m tests_cell.ot2_protocol.replay_ours dump FOLDER       writes the requests of each case
    python of `opentrons` tests_cell/ot2_protocol/replay_ours.py replay FOLDER    runs them in the engine and compares with original/
"""

import asyncio
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent


async def dump(folder):
    from pylabrobot.resources import set_volume_tracking

    from src.ot2.protocol import Choices, main
    from src.ot2.protocol.places import Places
    from src.ot2.protocol.plain_deck import fill, plain_deck
    from src.ot2.protocol.recorder import recorded_ot2
    from .cases import CASES
    set_volume_tracking(True)
    for name, choices in CASES.items():
        chosen, deck = Choices(**choices), plain_deck()
        fill(Places(deck), chosen)
        robot, recorder = await recorded_ot2(deck)
        try:
            await main(robot, deck, chosen, say=lambda text: None)
        except RuntimeError as stop:
            print(name, "stops:", stop)
        sent = [(path, data["data"]) for method, path, data in recorder.requests if method == "POST" and path.endswith(("commands", "definitions"))]
        (folder / f"{name}.json").write_text(json.dumps(sent), encoding="utf-8")


async def in_the_engine(sent, hardware) -> list[list]:
    """What the robot does with these requests: the same kind of steps as record_original.py writes down."""
    from opentrons import simulate
    from opentrons.protocol_engine import commands, error_recovery_policy
    from opentrons.protocol_engine.create_protocol_engine import create_protocol_engine
    from opentrons_shared_data.labware.labware_definition import LabwareDefinition2

    import record_original
    record_original.ways.clear()
    engine = await create_protocol_engine(hardware_api=hardware.wrapped(), config=simulate._get_protocol_engine_config("OT-2 Standard", True),
                                          error_recovery_policy=error_recovery_policy.never_recover)
    waiting = asyncio.Queue()

    async def next_command():
        while (command := await waiting.get()) is not None:
            yield command
    engine.set_and_start_queue_worker(next_command)
    engine.play()
    done = []
    for path, data in sent:
        if path.endswith("definitions"):
            engine.add_labware_definition(LabwareDefinition2.model_validate(data))
            continue
        if data["commandType"] == "loadPipette":
            data["params"]["pipetteId"] = "pipette"
        command = engine.add_command(commands.CommandCreateAdapter.validate_python({**data, "intent": "protocol"}))
        waiting.put_nowait(command.id)
        await engine.wait_for_command(command.id)
        command = engine.state_view.commands.get(command.id)
        assert command.status.value == "succeeded", command.error
        done.append(command)
    waiting.put_nowait(None)
    moved = [c.commandType for c in done if c.commandType.startswith(("pickUp", "moveTo"))]
    assert len(moved) == len(record_original.ways)
    way = iter([w for w, kind in zip(record_original.ways, moved) if kind != "pickUpTip"])
    return [["home"]] + [s for s in (record_original.step(c, way) for c in done if c.commandType != "savePosition") if s]


def a_simulated_robot():
    from opentrons import simulate
    return simulate._make_hardware_simulator(override=None, robot_type="OT-2 Standard")


async def replay(folder):
    from cases import CASES
    from steps import differences, read
    hardware, total = a_simulated_robot(), 0
    for name in CASES:
        steps = await in_the_engine(json.loads((folder / f"{name}.json").read_text(encoding="utf-8")), hardware)
        original, _ = read(HERE / "original" / f"{name}.txt")
        found = differences(original, steps, comments=False)
        total += len(found)
        print(f"{name:32} {sum(step[0] != 'say' for step in original):4} steps, {len(found)} differences {found[:3]}")
    print("differences in all:", total)
    hardware.clean_up()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    what, folder = sys.argv[1], pathlib.Path(sys.argv[2])
    folder.mkdir(exist_ok=True)
    asyncio.run({"dump": dump, "replay": replay}[what](folder))
