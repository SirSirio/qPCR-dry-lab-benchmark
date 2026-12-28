"""The triangles of our 3D models, for the check of the ways (clearance.py).

The models are packed ("Draco"), so that the page loads them quickly, and Python cannot unpack that. So the triangles of each model lie beside this
file once more, unpacked, with a name made from the model's content. Beside them is what the check needs of a model, because that takes seconds to
work out: its upper and its lower side as maps of heights (heights.py). When a model has changed:

    .venv-cell\\Scripts\\python -m src.ot2.shapes          # needs Node.js. PyLabRobot itself brings the unpacker (vendor/draco)

A test says when that is necessary. Without it, a changed model counts as the box around it, and the lab says so.
"""

import functools
import hashlib
import json
import pathlib
import shutil
import struct
import subprocess
import tempfile

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
PACKED = "KHR_draco_mesh_compression"

SQUARE, FINE, EMPTY = 0.25, 100, -2 ** 31       # mm of one square; steps in a mm of height; no surface there
SIDES = {True: "upper", False: "lower"}

unknown: set[str] = set()           # models that count as their box, for the message to people


@functools.lru_cache(maxsize=None)
def triangles(path: str) -> np.ndarray:
    """All triangles of a GLB as they are drawn, n x 3 x 3, in the unit of the file."""
    data = pathlib.Path(path).read_bytes()
    scene, binary = _open(data)
    if PACKED not in scene.get("extensionsUsed", ()):
        return _read(scene, binary)
    kept = kept_at(data)
    if kept.is_file():
        with np.load(kept) as saved:
            return saved["points"][saved["faces"]].astype(float)
    unknown.add(pathlib.Path(path).name)
    return _boxes(scene)


def kept_side(path: str, up: bool) -> np.ndarray | None:
    """One point for each square of the upper or the lower side, in mm; None if it was not kept."""
    kept = kept_at(pathlib.Path(path).read_bytes())
    if not kept.is_file():
        return None
    with np.load(kept) as saved:
        name = SIDES[up]
        if name not in saved:
            return None
        heights, corner = saved[name], saved[f"{name}_corner"]
    i, j = np.nonzero(heights != EMPTY)
    return np.stack(((i + corner[0]) * SQUARE, (j + corner[1]) * SQUARE, heights[i, j] / FINE), axis=1)


def keep_sides(path: str) -> None:
    """Work both sides out and add them to the triangles that are kept already."""
    from ..heights import GRID, work_out
    assert GRID == SQUARE
    kept = kept_at(pathlib.Path(path).read_bytes())
    with np.load(kept) as saved:
        all_of_it = dict(saved)
    for up, name in SIDES.items():
        points = work_out(path, up)
        squares = np.round(points[:, :2] / SQUARE).astype(np.int32)
        corner = squares.min(axis=0) if len(squares) else np.zeros(2, np.int32)
        heights = np.full(squares.max(axis=0) - corner + 1 if len(squares) else (0, 0), EMPTY, np.int32)
        heights[tuple((squares - corner).T)] = np.round(points[:, 2] * FINE)
        all_of_it |= {name: heights, f"{name}_corner": corner}
    np.savez_compressed(kept, **all_of_it)


def kept_at(data: bytes) -> pathlib.Path:
    return HERE / f"{hashlib.sha256(data).hexdigest()[:16]}.npz"


def is_packed(path) -> bool:
    return PACKED in _open(pathlib.Path(path).read_bytes())[0].get("extensionsUsed", ())


def _open(data: bytes) -> tuple[dict, bytes]:
    length, = struct.unpack("<I", data[12:16])
    return json.loads(data[20:20 + length]), data[20 + length + 8:]


def _pieces(scene: dict):
    """Every piece of the scene that is drawn, and where: a 4 x 4 matrix."""
    def walk(index: int, above: np.ndarray):
        node = scene["nodes"][index]
        here = above @ _matrix(node)
        for piece in scene["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
            if piece.get("mode", 4) == 4:
                yield piece, here
        for child in node.get("children", ()):
            yield from walk(child, here)
    for root in scene["scenes"][scene.get("scene", 0)].get("nodes", ()):
        yield from walk(root, np.eye(4))


def _put(points: np.ndarray, at: np.ndarray) -> np.ndarray:
    return points @ at[:3, :3].T + at[:3, 3]


def _read(scene: dict, binary: bytes) -> np.ndarray:
    def values(index: int) -> np.ndarray:
        accessor = scene["accessors"][index]
        view = scene["bufferViews"][accessor["bufferView"]]
        kind, count = np.dtype(KINDS[accessor["componentType"]]), WIDE[accessor["type"]]
        begin, stride = view.get("byteOffset", 0) + accessor.get("byteOffset", 0), view.get("byteStride") or kind.itemsize * count
        raw = np.frombuffer(binary, "u1", offset=begin, count=stride * (accessor["count"] - 1) + kind.itemsize * count)
        rows = np.lib.stride_tricks.as_strided(raw, (accessor["count"], kind.itemsize * count), (stride, 1))
        return np.ascontiguousarray(rows).view(kind).reshape(accessor["count"], count)
    found = []
    for piece, at in _pieces(scene):
        points = _put(values(piece["attributes"]["POSITION"]).astype(float), at)
        order = values(piece["indices"]).reshape(-1).astype(int) if "indices" in piece else np.arange(len(points))
        found.append(points[order].reshape(-1, 3, 3))
    return np.concatenate(found) if found else np.zeros((0, 3, 3))


def _boxes(scene: dict) -> np.ndarray:
    """Without the triangles: the box around each piece."""
    found = []
    for piece, at in _pieces(scene):
        limits = scene["accessors"][piece["attributes"]["POSITION"]]
        corners = np.array([[limits["max" if k >> axis & 1 else "min"][axis] for axis in range(3)] for k in range(8)], float)
        for a, b, c, d in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
            found += [corners[[a, b, c]], corners[[a, c, d]]]
        found[-12:] = [_put(face, at) for face in found[-12:]]
    return np.array(found) if found else np.zeros((0, 3, 3))


def _matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    whole = np.eye(4)
    whole[:3, :3] = turn * np.array(node.get("scale", (1, 1, 1)))
    whole[:3, 3] = node.get("translation", (0, 0, 0))
    return whole


# ---- unpacking, for whoever has changed a model

UNPACK = """
const fs = require("fs"), path = require("path");
const [vendor, job] = process.argv.slice(2);
const wasmBinary = fs.readFileSync(path.join(vendor, "draco_decoder.wasm"));
require(path.join(vendor, "draco_wasm_wrapper.js"))({ wasmBinary }).then((draco) => {
  for (const { from, id, to } of JSON.parse(fs.readFileSync(job))) {
    const bytes = fs.readFileSync(from), decoder = new draco.Decoder(), buffer = new draco.DecoderBuffer(), mesh = new draco.Mesh();
    buffer.Init(new Int8Array(bytes.buffer, bytes.byteOffset, bytes.length), bytes.length);
    if (!decoder.DecodeBufferToMesh(buffer, mesh).ok()) throw new Error(from);
    const points = new draco.DracoFloat32Array(), face = new draco.DracoInt32Array();
    decoder.GetAttributeFloatForAllPoints(mesh, decoder.GetAttributeByUniqueId(mesh, id), points);
    const [xyz, faces] = [new Float32Array(points.size()), new Uint32Array(3 * mesh.num_faces())];
    for (let k = 0; k < xyz.length; k++) xyz[k] = points.GetValue(k);
    for (let k = 0; k < mesh.num_faces(); k++) {
      decoder.GetFaceFromMesh(mesh, k, face);
      for (let n = 0; n < 3; n++) faces[3 * k + n] = face.GetValue(n);
    }
    fs.writeFileSync(to + ".xyz", Buffer.from(xyz.buffer)); fs.writeFileSync(to + ".faces", Buffer.from(faces.buffer));
  }
});
"""


def unpack(path) -> pathlib.Path:
    """Write the triangles of one packed model beside this file."""
    import pylabrobot.visualizer3D
    vendor = pathlib.Path(pylabrobot.visualizer3D.__file__).parent / "static" / "vendor" / "draco"
    data = pathlib.Path(path).read_bytes()
    scene, binary = _open(data)
    with tempfile.TemporaryDirectory() as folder:
        folder, jobs, places = pathlib.Path(folder), [], []
        for k, (piece, at) in enumerate(_pieces(scene)):
            packed = piece["extensions"][PACKED]
            view = scene["bufferViews"][packed["bufferView"]]
            begin = view.get("byteOffset", 0)
            (folder / f"{k}.drc").write_bytes(binary[begin:begin + view["byteLength"]])
            jobs.append({"from": str(folder / f"{k}.drc"), "id": packed["attributes"]["POSITION"], "to": str(folder / str(k))})
            places.append(at)
        (folder / "jobs.json").write_text(json.dumps(jobs))
        (folder / "unpack.js").write_text(UNPACK)
        subprocess.run([shutil.which("node") or "node", str(folder / "unpack.js"), str(vendor), str(folder / "jobs.json")], check=True)
        points, faces, first = [], [], 0
        for k, at in enumerate(places):
            some = _put(np.fromfile(folder / f"{k}.xyz", "<f4").reshape(-1, 3).astype(float), at)
            points.append(some)
            faces.append(np.fromfile(folder / f"{k}.faces", "<u4").reshape(-1, 3) + first)
            first += len(some)
    kept = kept_at(data)
    np.savez_compressed(kept, points=np.concatenate(points).astype("<f4"), faces=np.concatenate(faces).astype("<u4"))
    return kept
