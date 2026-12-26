"""The cell lab as a digital model: machines, clock and world are processes, one program runs the lab.

Public side (what a real lab program would also have): experiments, workflow, control, rooms, screen.
Private side (the truth, and what plays the machines): mocks, world, referee. The public side never
imports the private one; tests_cell/test_isolation.py checks it. Both sides use net.py and clock.
"""
