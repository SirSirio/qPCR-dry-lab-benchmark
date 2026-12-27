"""Checks of a machine folder without Blender, and pictures of the machine in PyLabRobot's own 3D viewer.

    python -m src.plr_models.common.check src/plr_models/microspin                      files against spec.json
    python -m src.plr_models.common.check src/plr_models/microspin --pictures OUT_FOLDER   pictures in the viewer

The pictures come from a headless Chrome with a profile of its own, which is deleted afterwards. The browser of the
person at this computer is not touched.
"""

import argparse
import asyncio
import base64
import hashlib
import importlib
import inspect
import json
import logging
import os
import pathlib
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from typing import Dict, List, Optional, Tuple, Union

from .parts import Machine, MovingPart, load_spec

LABELS = ("published", "code", "measured", "estimate")
MAX_BYTES, MAX_TRIANGLES, NEAR = 1_500_000, 60_000, 1.0      # of one machine; mm
CHROMES = (os.environ.get("PLR_CHROME", ""), "C:/Program Files/Google/Chrome/Application/chrome.exe",
           "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


# ------------------------------------------------------------------------------------------------ files
def _local(node: dict) -> List[List[float]]:
    if "matrix" in node:
        return [[node["matrix"][c * 4 + r] for c in range(4)] for r in range(4)]
    t, s = node.get("translation", [0, 0, 0]), node.get("scale", [1, 1, 1])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[i][j] * s[j] for j in range(3)] + [t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def read_glb(path: Union[str, pathlib.Path]) -> dict:
    """Size and content of a GLB: {"min", "max", "size"} in mm, "triangles", "bytes", "materials", "nodes", "asset"."""
    data = pathlib.Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path} is not a GLB file")
    length, = struct.unpack("<I", data[12:16])
    scene = json.loads(data[20:20 + length])
    low, high, triangles = [float("inf")] * 3, [float("-inf")] * 3, 0

    def walk(index: int, above: List[List[float]]) -> None:
        nonlocal triangles
        node, here = scene["nodes"][index], _local(scene["nodes"][index])
        matrix = [[sum(above[i][k] * here[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
        for piece in scene["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            box = scene["accessors"][piece["attributes"]["POSITION"]]
            count = scene["accessors"][piece["indices"]]["count"] if "indices" in piece else box["count"]
            triangles += count // 3
            for corner in range(8):
                p = [box["max" if corner >> i & 1 else "min"][i] for i in range(3)] + [1]
                for i in range(3):
                    v = 1000 * sum(matrix[i][k] * p[k] for k in range(4))
                    low[i], high[i] = min(low[i], v), max(high[i], v)
        for child in node.get("children", ()):
            walk(child, matrix)

    unit = [[float(i == j) for j in range(4)] for i in range(4)]
    for root in scene["scenes"][scene.get("scene", 0)]["nodes"]:
        walk(root, unit)
    return {"min": low, "max": high, "size": [h - l for l, h in zip(low, high)], "triangles": triangles,
            "bytes": len(data), "materials": [m.get("name") for m in scene.get("materials", [])],
            "nodes": [n.get("name") for n in scene["nodes"]], "asset": scene["asset"]}


def check_files(folder: Union[str, pathlib.Path]) -> List[str]:
    """Everything that is wrong in a machine folder, as plain sentences. An empty list is good."""
    folder = pathlib.Path(folder)
    spec, wrong = load_spec(folder), []
    for feature in spec["features"]:
        what = feature.get("what", "?")
        missing = [key for key in ("what", "value", "unit", "source", "label") if feature.get(key) in (None, "")]
        if missing:
            wrong.append(f"feature {what!r} has no {', '.join(missing)}")
        if feature.get("label") not in LABELS:
            wrong.append(f"feature {what!r} has the label {feature.get('label')!r}")
    names = [feature.get("what") for feature in spec["features"]]
    wrong += [f"feature {name!r} stands twice" for name in sorted({n for n in names if names.count(n) > 1})]
    parts = {entry["name"]: entry for entry in spec.get("parts", [])}
    for motion in spec["motions"]:
        missing = [key for key in ("part", "kind", "axis", "from", "to", "unit", "source", "label") if key not in motion]
        if motion.get("kind") == "turn" and "pivot" not in motion:
            missing.append("pivot")
        if missing:
            wrong.append(f"motion of {motion.get('part')!r} has no {', '.join(missing)}")
        if motion.get("part") not in parts:
            wrong.append(f"motion of {motion.get('part')!r}, but there is no such part")
        if motion.get("label") not in LABELS:
            wrong.append(f"motion of {motion.get('part')!r} has the label {motion.get('label')!r}")
    for entry in spec.get("hand_over", []):
        if not entry.get("source") or entry.get("label") not in LABELS:
            wrong.append(f"hand-over {entry['name']!r} has no source or no known label")

    used = [entry["name"] for entry in spec.get("parts", []) + spec.get("hand_over", [])]
    wrong += [f"two parts or hand-overs have the name {name!r}" for name in sorted({n for n in used if used.count(n) > 1})]

    files: List[Tuple[str, Optional[dict]]] = [(spec.get("body", "body.glb"), None)]
    for entry in parts.values():
        files += [(glb, entry) for glb in entry.get("colours", {None: entry.get("glb")}).values() if glb]
    low, high, total_bytes, total_triangles = [float("inf")] * 3, [float("-inf")] * 3, 0, 0
    for name, entry in files:
        if not (folder / name).is_file():
            wrong.append(f"{name} is missing")
            continue
        found = read_glb(folder / name)
        total_bytes, total_triangles = total_bytes + found["bytes"], total_triangles + found["triangles"]
        at = entry["at"] if entry else (0, 0, 0)
        if entry and (max(abs(v) for v in found["min"]) > NEAR
                      or max(abs(a - b) for a, b in zip(found["size"], entry["size"])) > NEAR):
            wrong.append(f"{name} goes from {_mm(found['min'])} to {_mm(found['max'])}, spec.json says size {entry['size']}")
        low = [min(l, a + v) for l, a, v in zip(low, at, found["min"])]
        high = [max(h, a + v) for h, a, v in zip(high, at, found["max"])]
    # "drawn_box": {"min", "max", "why"} when something real sticks out of the published size, such as a connector
    box = spec.get("drawn_box", {"min": [0, 0, 0], "max": spec["size"]})
    if any(abs(a - b) > NEAR for a, b in zip([*low, *high], [*box["min"], *box["max"]])):
        wrong.append(f"the whole machine goes from {_mm(low)} to {_mm(high)}, not from {box['min']} to {box['max']}")
    wrong += _check_probes(folder, spec)
    if total_bytes > MAX_BYTES:
        wrong.append(f"all files together have {total_bytes} bytes, more than {MAX_BYTES}")
    if total_triangles > MAX_TRIANGLES:
        wrong.append(f"all files together have {total_triangles} triangles, more than {MAX_TRIANGLES}")
    return wrong


def _check_probes(folder: pathlib.Path, spec: dict) -> List[str]:
    """Compare numbers of spec.json with the shapes: "probes" says where a ray goes, measured.json what it hit in Blender."""
    if not spec.get("probes"):
        return []
    if not (folder / "measured.json").is_file():
        return ["measured.json is missing: end build.py with bt.measure(HERE) and run it"]
    measured, wrong = json.loads((folder / "measured.json").read_text(encoding="utf-8")), []
    for name, mark in measured["files"].items():
        if not (folder / name).is_file() or hashlib.sha256((folder / name).read_bytes()).hexdigest() != mark:
            wrong.append(f"{name} is not the file that was measured: run build.py again")
    numbers = {feature["what"]: feature["value"] for feature in spec["features"]}
    for probe in spec["probes"]:
        ray = {key: probe[key] for key in ("glb", "from", "towards")}
        entry = next((e for e in measured["probes"] if {key: e[key] for key in ray} == ray), None)
        what = probe.get("what", "a probe")
        if entry is None:
            wrong.append(f"the probe for {what!r} was not measured: run build.py again")
            continue
        if entry["hit"] is None:
            wrong.append(f"the probe for {what!r} hits nothing in {probe['glb']}")
            continue
        if "value" not in probe and what not in numbers:
            wrong.append(f"the probe for {what!r}: there is no such feature")
            continue
        wanted = probe.get("value", numbers.get(what))
        if "index" in probe:
            wanted = wanted[probe["index"]]
        wanted += probe.get("add", 0)
        axis = "xyz".index(probe["towards"][-1]) if isinstance(probe["towards"], str) else None
        got = abs(entry["hit"][axis] - probe.get("zero", 0)) if axis is not None else \
            sum((a - b) ** 2 for a, b in zip(entry["hit"], probe["from"])) ** 0.5
        if abs(got - wanted) > probe.get("within", NEAR):
            wrong.append(f"{what!r}: spec.json says {wanted:g}, the shape in {probe['glb']} has {got:g}")
    return wrong


def advice(folder: Union[str, pathlib.Path]) -> List[str]:
    """What is allowed but weak: numbers nobody can judge or that nothing compares with the shape."""
    folder = pathlib.Path(folder)
    spec, hints = load_spec(folder), []
    for feature in spec["features"]:
        if feature.get("label") == "measured" and feature.get("uncertainty") in (None, ""):
            hints.append(f"{feature.get('what')!r} is measured but has no uncertainty")
        if len(str(feature.get("source", ""))) < 10:
            hints.append(f"{feature.get('what')!r}: the source {feature.get('source')!r} tells nobody where to look")
    if not spec.get("probes"):
        hints.append("no probes: nothing compares the numbers of spec.json with the shapes")
    if spec.get("hand_over") and not spec.get("solid"):
        hints.append('no "solid": the collision check does not know what stands around the hand-over place')
    return hints


def _mm(point) -> List[float]:
    return [round(v, 1) for v in point]


# ------------------------------------------------------------------------------------------------ pictures
def _free_ports(count: int) -> List[int]:
    open_ones = [socket.socket() for _ in range(count)]
    for s in open_ones:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in open_ones]
    for s in open_ones:
        s.close()
    return ports


def find_chrome() -> str:
    """Path of Chrome, or "" when there is none. Set PLR_CHROME for an unusual place."""
    for name in CHROMES:
        if name and os.path.isfile(name):
            return name
    return next((p for n in ("google-chrome", "chromium", "chromium-browser") if (p := shutil.which(n))), "")


class _Chrome:
    """A headless Chrome that opens one page. Driven over its developer connection, with `websockets` only."""

    def __init__(self, width: int, height: int):
        self.size, self.profile, self.process, self.line, self.number = (width, height), None, None, None, 0

    async def __aenter__(self) -> "_Chrome":
        import websockets
        chrome = find_chrome()
        if not chrome:
            raise RuntimeError("Chrome was not found; set PLR_CHROME to its path")
        self.profile = tempfile.mkdtemp(prefix="plr-models-chrome-")
        self.process = subprocess.Popen(
            [chrome, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.profile}",
             "--window-size=%d,%d" % self.size, "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
             "--mute-audio", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            end = time.monotonic() + 60
            while True:
                try:
                    port = int(open(os.path.join(self.profile, "DevToolsActivePort")).readline())
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2) as answer:
                        page = next(t for t in json.load(answer) if t["type"] == "page")
                    self.line = await websockets.connect(page["webSocketDebuggerUrl"], max_size=None)
                    await self.call("Emulation.setDeviceMetricsOverride", {
                        "width": self.size[0], "height": self.size[1], "deviceScaleFactor": 1, "mobile": False})
                    return self
                except (OSError, ValueError, StopIteration):
                    if self.process.poll() is not None or time.monotonic() > end:
                        raise RuntimeError("the headless Chrome did not start") from None
                    await asyncio.sleep(0.1)
        except BaseException:
            await self.__aexit__()
            raise

    async def __aexit__(self, *_) -> None:
        if self.line is not None:
            try:
                await asyncio.wait_for(self.call("Browser.close"), 5)   # closes its helper processes too
            except Exception:
                pass
            await self.line.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        for _ in range(20):                                             # Windows frees the files a moment later
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            await asyncio.sleep(0.1)

    async def call(self, method: str, params: Optional[dict] = None, limit: float = 60) -> dict:
        self.number += 1
        number = self.number
        await self.line.send(json.dumps({"id": number, "method": method, "params": params or {}}))

        async def answer() -> dict:
            while True:
                message = json.loads(await self.line.recv())
                if message.get("id") == number:
                    return message
        reply = await asyncio.wait_for(answer(), limit)
        if "error" in reply:
            raise RuntimeError(f"{method}: {reply['error']}")
        return reply["result"]

    async def ask(self, script: str):
        """The value of a JavaScript expression; a promise is waited for."""
        reply = await self.call("Runtime.evaluate", {"expression": script, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in reply:
            raise RuntimeError(json.dumps(reply["exceptionDetails"])[:400])
        return reply["result"].get("value")

    async def until(self, script: str, limit: float = 60):
        end = time.monotonic() + limit
        while True:
            try:
                value = await self.ask(script)
            except RuntimeError:
                value = None
            if value:
                return value
            if time.monotonic() > end:
                raise TimeoutError(f"the viewer never answered yes to: {script}")
            await asyncio.sleep(0.1)


VIEWS = {"front": (0, 5), "right": (90, 5), "back": (180, 5), "left": (-90, 5), "top": (0, 89.9),
         "corner": (-35, 25), "corner_right": (35, 25), "corner_back": (145, 25), "corner_high": (-30, 45)}


# Only the picture itself: no lists, no buttons, no information panel.
CLEAN = ("#toolbar-left, #sidepanel, #zoom-controls, #scale-bar, #stats-panel, #home-button, #hover-readout, .uml-panel "
         "{ display: none !important; }")


class Stage:
    """PyLabRobot's 3D viewer in a headless Chrome.

        async with Stage(machine) as stage:
            await stage.picture("closed.png", "corner")
            machine.door.open_to(1)
            await stage.picture("open.png", "corner")

    Several machines: give a parent resource.
    """

    def __init__(self, root, width: int = 1100, height: int = 850):
        self.root, self.size = root, (width, height)

    async def __aenter__(self) -> "Stage":
        from pylabrobot.visualizer3D.server import Viewer3D
        web, line = _free_ports(2)
        self.warnings = _Warnings()
        logging.getLogger("pylabrobot").addHandler(self.warnings)
        self.viewer = Viewer3D(self.root, fs_port=web, ws_port=line, open_browser=False)
        await self.viewer.start()
        self.chrome = _Chrome(*self.size)
        try:
            await self.chrome.__aenter__()
            await self.chrome.call("Page.enable")
            await self.chrome.call("Page.navigate", {"url": self.viewer.url})
            wanted = sorted(r.name for r in [self.root, *self.root.get_all_children()]
                            if getattr(r, "mesh", None) and min(r.get_size_x(), r.get_size_y(), r.get_size_z()) > 0)
            await self.chrome.until("window.plrViewer && plrViewer.resources().length > 0")
            await self.chrome.ask(f"""(() => {{ const s = document.createElement("style"); s.textContent = {json.dumps(CLEAN)};
                document.head.append(s); }})()""")
            await self.chrome.until(f"{json.dumps(wanted)}.every(n => plrViewer.models().some(m => m.name === n))")
        except BaseException:
            await self.__aexit__()
            raise
        return self

    async def __aexit__(self, *_) -> None:
        if self.chrome.process is not None:
            await self.chrome.__aexit__()
            self.chrome.process = None
        await self.viewer.stop()
        logging.getLogger("pylabrobot").removeHandler(self.warnings)

    async def drawn(self) -> Dict[str, List[float]]:
        """Name -> where the viewer draws the corner of each resource now, in mm in the frame of the root."""
        await self._settle()
        return await self.chrome.ask(
            "Object.fromEntries(plrViewer.resources().map(n => [n, plrViewer.worldOf(n)]))")

    async def _settle(self) -> None:
        """Wait until the page has everything that was moved here: compare a moved place, then draw two frames."""
        places = {r.name: r.get_absolute_location() for r in self.root.get_all_children()
                  if r.location is not None and all(a.location is not None for a in _above(r, self.root))}
        wanted = {name: [p.x, p.y, p.z] for name, p in places.items()}
        await self.chrome.until(
            f"Object.entries({json.dumps(wanted)}).every(([n, p]) => {{ const q = plrViewer.worldOf(n); "
            "return !q || Math.hypot(p[0]-q[0], p[1]-q[1], p[2]-q[2]) < 0.05; })", 20)

    async def picture(self, path: Union[str, pathlib.Path], view: Union[str, Tuple[float, float]] = "corner",
                      around: Optional[str] = None, zoom: float = 1.0) -> pathlib.Path:
        """Save a PNG. `view` = a name of VIEWS or (azimuth, elevation) in degrees; `around` = name of a resource to frame."""
        await self._settle()
        azimuth, elevation = VIEWS[view] if isinstance(view, str) else view
        target = json.dumps(around or self.root.name)
        await self.chrome.ask(f"""(async () => {{
            const [r, f, d, w] = await Promise.all(["renderer", "frame", "drawn", "world"].map(
                n => import(`${{location.origin}}/${{n}}.js`)));
            const a = {azimuth} * Math.PI / 180, e = {elevation} * Math.PI / 180;
            const from = new r.controls.target.constructor(Math.sin(a) * Math.cos(e), -Math.cos(a) * Math.cos(e), Math.sin(e));
            plrViewer.projection("perspective");
            r.resize();
            r.frameBox(d.worldBox(w.world.indexOfName.get({target})), from);
            r.dolly(1 / {zoom});
            f.invalidate();
            await new Promise(done => {{ let n = 8; const step = () => n-- ? requestAnimationFrame(step) : done(); step(); }});
            return true; }})()""")
        box = await self.chrome.ask("(() => { const b = document.getElementById('viewport').getBoundingClientRect(); "
                                    "return {x: b.x, y: b.y, width: b.width, height: b.height, scale: 1}; })()")
        shot = await self.chrome.call("Page.captureScreenshot", {"format": "png", "clip": box})
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(shot["data"]))
        return path


def _above(resource, root):
    while resource.parent is not None and resource is not root:
        resource = resource.parent
        if resource is not root:
            yield resource


class _Warnings(logging.Handler):
    """Keeps what the viewer complained about, for example a GLB that was not found."""

    def __init__(self):
        super().__init__(logging.WARNING)
        self.texts: List[str] = []

    def emit(self, record) -> None:
        self.texts.append(record.getMessage())


async def standard_pictures(machine: Machine, folder: Union[str, pathlib.Path]) -> List[pathlib.Path]:
    """The machine at rest from four sides, and every moving part at the start, in the middle and at the end."""
    folder, made = pathlib.Path(folder), []
    async with Stage(machine) as stage:
        for view in ("front", "corner", "corner_back", "top"):
            made.append(await stage.picture(folder / f"rest-{view}.png", view))
        for name in machine.moving_parts():
            part: MovingPart = machine.parts[name]
            before = part.value
            for percent in (0, 50, 100):
                part.move_to(percent / 100)
                made.append(await stage.picture(folder / f"{name}-{percent:03d}.png", "corner"))
            part.set_value(before)
        for text in stage.warnings.texts:
            print("WARNING of the viewer:", text)
    return made


def load_machine(folder: Union[str, pathlib.Path]) -> Machine:
    """The machine class of FOLDER/resource.py if there is one, otherwise a plain Machine from its spec.json."""
    folder = pathlib.Path(folder)
    if (folder / "resource.py").is_file():
        root = pathlib.Path(__file__).resolve().parents[3]
        module = importlib.import_module(".".join([*folder.resolve().relative_to(root).parts, "resource"]))
        kinds = [k for _, k in inspect.getmembers(module, inspect.isclass)
                 if issubclass(k, Machine) and k.__module__ == module.__name__]
        if kinds:
            return kinds[0](name=folder.name)
    return Machine(folder.name, folder)


def main() -> int:
    ask = argparse.ArgumentParser(description="Check the 3D model of a machine.")
    ask.add_argument("folder", type=pathlib.Path)
    ask.add_argument("--pictures", type=pathlib.Path, metavar="FOLDER", help="also take pictures in PyLabRobot's viewer")
    said = ask.parse_args()
    for glb in sorted(said.folder.glob("*.glb")):
        found = read_glb(glb)
        print(f"{glb.name:28} {found['bytes']:8} bytes {found['triangles']:6} triangles  size {_mm(found['size'])}  "
              f"from {_mm(found['min'])}")
    wrong = check_files(said.folder)
    print("\n".join(f"WRONG: {text}" for text in wrong) or "files and spec.json agree")
    for text in advice(said.folder):
        print("HINT:", text)
    if said.pictures and any(text.endswith("is missing") for text in wrong):
        print("no pictures: a file is missing")
    elif said.pictures:
        for path in asyncio.run(standard_pictures(load_machine(said.folder), said.pictures)):
            print("picture", path)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
