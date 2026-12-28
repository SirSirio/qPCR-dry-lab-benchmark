"""The page on which one prepares a gel run, and the way from its Start button into the 3D lab: `python -m src.ot2`.

    desk.py     what the page may ask for: the plan, new racks, Start, Stop, how the run goes. No web in it
    web.py      the same over the network of this computer, and the page itself (page/, whose files know nothing of Python)
    robot.py    a process of its own with the 3D lab in it. It lives for one run
    runs.py     our end of such a process
    program.py  all together, until Ctrl-C

There is one truth for each thing: the plan comes from src/ot2/gels/plan.py, the tips from their file (gels/tips.py). The page only draws.
"""
