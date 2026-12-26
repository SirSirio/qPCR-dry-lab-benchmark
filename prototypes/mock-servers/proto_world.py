"""Hidden world and sealed plan: the logic only, no sockets. All positions here are TOY numbers."""
import hashlib, json, secrets
import numpy as np

class World:
    """Where things really are. Machines report physical acts and read sensors; nobody else may ask."""
    def __init__(self, nests, tolerance_mm):
        self.nests, self.tol, self.at, self.plates, self.journal = nests, tolerance_mm, {}, {}, []
    def add(self, plate, place, wells): self.plates[plate] = {"wells": np.array(wells, float), "turned": False}; self.at[place] = plate
    def move(self, machine, src, dst):
        """One physical act, all or nothing. An empty source moves nothing; a full target is a crash."""
        plate = self.at.get(src)
        event = "nothing there" if plate is None else "crash" if dst in self.at else "moved"
        if event == "moved": self.at[dst] = self.at.pop(src)
        self.journal.append((machine, src, dst, plate, event)); return event
    def nest_at(self, xyz):
        """The arm knows only coordinates. Which nest, if any, is there?"""
        near = [n for n, p in self.nests.items() if max(abs(a - b) for a, b in zip(p, xyz)) <= self.tol]
        return near[0] if near else None
    def occupied(self, place): return place in self.at                  # what a presence sensor sees
    def optics(self, place):
        """What the reader's light meets, position by position, whatever the well is called."""
        p = self.plates[self.at[place]]; return np.rot90(p["wells"], 2) if p["turned"] else p["wells"]

def draw(seed, catalogue, healthy_share=0.25):
    rng = np.random.default_rng([seed, 104729])                          # its own stream, like samples.py
    if rng.random() < healthy_share: return []                           # the blank: a run with no fault
    return [{"id": catalogue[rng.integers(len(catalogue))], "nth": int(rng.integers(1, 4))}]
def seal(plan):
    body = json.dumps({"nonce": secrets.token_hex(16), "plan": plan}, sort_keys=True)
    return body, hashlib.sha256(body.encode()).hexdigest()

if __name__ == "__main__":
    nests = {"incubator.transfer": (900, 300, 200), "deck.site1": (300, 100, 180), "reader.tray": (1400, 200, 220)}
    density = [[0.1, 1, 2, 3, 4, 5]] + [[6, 7, 8, 9, 10, 11]] * 3        # a blank in A1 only
    for stuck in (False, True):
        w = World(nests, tolerance_mm=2); w.add("P1", "incubator.shovel", density)
        if not stuck: w.move("incubator", "incubator.shovel", "incubator.transfer")
        nest = w.nest_at((900.5, 299.4, 200))
        print(f"shovel stuck={stuck}: gripper closes at {nest}: {w.move('star', nest, 'star.gripper')}; "
              f"incubator handler_occupied={w.occupied('incubator.shovel')}, gripper really holds {w.at.get('star.gripper')}")
    w = World(nests, 2); w.add("P1", "reader.tray", density)
    right = w.optics("reader.tray"); w.plates["P1"]["turned"] = True; turned = w.optics("reader.tray")
    print("A1 blank, plate right:", right[0, 0], " turned:", turned[0, 0], " blank now read at D6:", turned[3, 5], " same mean:", right.mean() == turned.mean())
    cat = ["star.clogged_tip", "cytomat.shovel_stuck", "microspin.stop_never_reported", "reader.plate_turned"]
    plans = [draw(s, cat) for s in range(400)]
    print("seed 7 twice:", draw(7, cat) == draw(7, cat), " runs with no fault:", sum(not p for p in plans), "of 400")
    body, promise = seal(draw(7, cat)); print("shown at the start:", promise[:16] + "...", " checks at the reveal:", hashlib.sha256(body.encode()).hexdigest() == promise)
