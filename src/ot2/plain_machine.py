"""A stand-in for the OT-2 while its model is not there: a few boxes behind the same interface."""

from pylabrobot.resources import Coordinate, Resource

import numpy as np


class PlainOT2(Resource):
    CORNER = Coordinate(3, 30, 60)

    def __init__(self, deck, left=None, right="p20_multi_gen2", name="ot2"):
        super().__init__(name, 630, 570, 660, category="device")
        self.deck = deck
        self.assign_child_resource(deck, self.CORNER)
        self.beam = Resource("ot2_beam", 624, 60, 40, category="part")
        self.assign_child_resource(self.beam, Coordinate(3, 0, 480))
        self.carriage = Resource("ot2_carriage", 120, 60, 120, category="part")
        self.beam.assign_child_resource(self.carriage, Coordinate(0, -60, -20))
        self.mounts, self.shafts = {}, {}
        for mount, kind in (("left", left), ("right", right)):
            if kind:
                body = Resource(f"ot2_pipette_{mount}", 32, 80, 180, category="part")
                self.carriage.assign_child_resource(body, Coordinate(0, 0, 0))
                self.mounts[mount] = body
                self.shafts[mount] = [Resource(f"ot2_{mount}_nozzle_{k + 1}", 4, 4, 14, category="shaft") for k in range(8)]
                for k, shaft in enumerate(self.shafts[mount]):
                    body.assign_child_resource(shaft, Coordinate(14, 80 - 8.5 - 9 * k - 2, -14))

    def set_gantry(self, x, y):
        self.beam.location = Coordinate(3, y + self.CORNER.y + 40, 480)
        self.carriage.location = Coordinate(x + self.CORNER.x - 16 - 3, -40 - 71.5, -20)

    def set_mount_z(self, mount, z):
        self.mounts[mount].location = Coordinate(0, 0, z + 14 + self.CORNER.z - 460)

    def set_plunger(self, mount, share):
        pass

    def set_ejector(self, mount, share):
        pass

    def set_door(self, share):
        pass

    def set_lights(self, on):
        pass

    def shaft(self, mount, channel):
        return self.shafts[mount][channel]

    def clearance_parts(self, mount):
        def box(low, high):
            (a, b, c), (d, e, f) = low, high
            return np.array([[(a, b, c), (d, b, c), (d, e, c)], [(a, b, c), (d, e, c), (a, e, c)]], float)
        body = box((-16, -71.5, 14), (16, 8.5, 190))
        return [("the pipette", body)] + [(f"nozzle {k + 1}", box((-2, -9 * k - 2, 0), (2, -9 * k + 2, 14))) for k in range(8)]
