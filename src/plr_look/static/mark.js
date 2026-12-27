// The strong colour of the plate that is followed. Its sides are coloured, its top only a little, so one still sees what is in the wells. A line
// around it is seen through everything: so one finds it from afar, and in a machine. The collision report uses red and orange, see collisions.js.

import * as THREE from "three";
import { LineSegments2 } from "three/addons/lines/LineSegments2.js";
import { LineSegmentsGeometry } from "three/addons/lines/LineSegmentsGeometry.js";

import { boxMatrix, OVERLAY_ORDER } from "/drawn.js";
import { view } from "/renderer.js";
import { modelOf, sizeOf, world } from "/world.js";

const COLOUR = 0xa000f0; // violet: nothing in the lab has it
const AROUND = 3; // mm
const LINE = 3; // pixels

let mark = null;

function make() {
  const look = { color: COLOUR, emissive: COLOUR, emissiveIntensity: 0.45, roughness: 0.6 };
  const side = new THREE.MeshStandardMaterial(look);
  const lid = new THREE.MeshStandardMaterial({ ...look, transparent: true, opacity: 0.3, depthWrite: false });
  const box = new THREE.BoxGeometry(1, 1, 1);
  const body = new THREE.Mesh(box, [side, side, side, side, lid, side]);
  const edges = new LineSegmentsGeometry().fromEdgesGeometry(new THREE.EdgesGeometry(box));
  // Not transparent: for a see-through line three copies the whole picture in each frame, see blocks.js.
  const line = new LineSegments2(edges, new THREE.Line2NodeMaterial({ color: COLOUR, linewidth: LINE, transparent: false, depthTest: false, depthWrite: false, toneMapped: false }));
  line.renderOrder = OVERLAY_ORDER + 20;
  line.frustumCulled = false;
  const group = new THREE.Group();
  group.add(body, line);
  group.matrixAutoUpdate = false;
  view.add(group);
  return group;
}

/** Before each frame: the resource with this name wears the colour. No name, or one that is not in the room: nothing does. */
export function markOn(name) {
  const index = name === null ? undefined : world.indexOfName.get(name);
  if (index === undefined) {
    if (mark) mark.visible = false;
    return;
  }
  mark ??= make();
  mark.visible = true;
  const [x, y, z] = sizeOf(modelOf(index));
  mark.matrix.copy(boxMatrix(world.matrices[index], x + 2 * AROUND, y + 2 * AROUND, z + AROUND, x / 2, y / 2, z / 2));
  mark.matrixWorldNeedsUpdate = true;
}
