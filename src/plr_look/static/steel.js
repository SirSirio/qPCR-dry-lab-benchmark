// Brushed steel: the deck and the loading tray of a robot. In a file of a model steel is one even grey. Real sheet has fine lines from the brush; so a
// lamp becomes a long bright streak in it, dark beside it, and the sheet changes with each step to the side. Here every surface whose material is
// called steel_sheet gets that: lines along the tracks (y), and mirrors that are drawn out across them. The lines are made in code, no picture is loaded.

import * as THREE from "three";

import { modelMeshes, meshRoots } from "/drawn.js";

const NAME = "steel_sheet";
const LINES = 1024; // points of the pattern across the lines
const ALONG = 256; // and along them
const WIDE = 260; // mm of steel that one pattern covers, across and along
const LONG = 700;
const BANDS = 0.5; // how strong the broad bands are beside the fine lines
const COLOR = 0x606265; // dark, because the brushed lines gather the light of the lamps: a lighter one is white all over
const seen = new WeakSet();
let pattern = null;
let steel = null;

/** Lines of different length and strength, the same at every start. `r`: how bright, `g`: how rough. */
function lines() {
  let seed = 7;
  const chance = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  const field = new Float32Array(LINES * ALONG);
  const put = (x, from, long, strength) => {
    for (let k = 0; k < long; k++) field[((from + k) % ALONG) * LINES + x] += strength * Math.sin((Math.PI * (k + 0.5)) / long);
  };
  for (let x = 0; x < LINES; x++) {
    const own = (chance() - 0.5) * 0.35;
    for (let y = 0; y < ALONG; y++) field[y * LINES + x] = own;
  }
  for (let k = 0; k < LINES * 5; k++) put(Math.floor(chance() * LINES), Math.floor(chance() * ALONG), 20 + Math.floor(chance() * 160), (chance() - 0.5) * 0.7);
  for (let k = 0; k < 40; k++) put(Math.floor(chance() * LINES), Math.floor(chance() * ALONG), 60 + Math.floor(chance() * 140), -0.9 * chance()); // scratches of carriers that were pushed in
  // Broad soft bands: a sheet is never quite flat, so it mirrors the room in patches. Whole waves, so that the pattern has no seam.
  const wave = (x, y) => {
    const [u, v] = [(2 * Math.PI * x) / LINES, (2 * Math.PI * y) / ALONG];
    return 0.5 * Math.sin(2 * u + 0.9 * Math.sin(v)) + 0.3 * Math.sin(5 * u + 1.7 + 0.7 * Math.sin(2 * v)) + 0.2 * Math.sin(3 * u - v);
  };
  for (let x = 0; x < LINES; x++) for (let y = 0; y < ALONG; y++) field[y * LINES + x] += BANDS * wave(x, y);
  const color = new Uint8Array(LINES * ALONG * 4);
  const rough = new Uint8Array(LINES * ALONG * 4);
  field.forEach((value, k) => {
    const light = Math.max(0, Math.min(255, 214 + 44 * value));
    color.set([light, light, light, 255], 4 * k);
    rough.set([255, Math.max(0, Math.min(255, 175 - 70 * value)), 255, 255], 4 * k); // three takes the roughness from green, the metal from blue
  });
  return [color, rough].map((data) => {
    const map = new THREE.DataTexture(data, LINES, ALONG);
    Object.assign(map, { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, magFilter: THREE.LinearFilter, minFilter: THREE.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 8, needsUpdate: true });
    return map;
  });
}

function makeSteel() {
  pattern ??= lines();
  // `anisotropy`: the brushed lines draw a mirrored lamp out to the side
  return new THREE.MeshPhysicalMaterial({ color: COLOR, metalness: 1, roughness: 0.5, map: pattern[0], roughnessMap: pattern[1], anisotropy: 0.75, anisotropyRotation: 0, name: NAME });
}

/** Where the pattern lies on each surface: x across the lines, y along them; on an upright sheet the height takes the place of y. */
function lay(geometry, matrix) {
  const { position, normal } = geometry.attributes;
  const flat = new Float32Array(position.count * 2);
  const at = new THREE.Vector3();
  const out = new THREE.Vector3();
  const turned = new THREE.Matrix3().getNormalMatrix(matrix);
  for (let k = 0; k < position.count; k++) {
    at.fromBufferAttribute(position, k).applyMatrix4(matrix);
    out.fromBufferAttribute(normal, k).applyMatrix3(turned);
    const [x, y] = Math.abs(out.z) > 0.6 ? [at.x, at.y] : Math.abs(out.y) > Math.abs(out.x) ? [at.x, at.z] : [at.y, at.z];
    flat.set([x / WIDE, y / LONG], 2 * k);
  }
  geometry.setAttribute("uv", new THREE.BufferAttribute(flat, 2));
}

/** Before each frame, and before the meshes of a model are joined: a mesh with a pattern stays alone, see merge.js. Without new models it costs nothing. */
export function brushSteel() {
  for (const built of modelMeshes) {
    if (seen.has(built)) continue;
    seen.add(built);
    for (const mesh of built.meshes) if (mesh.material.name === NAME) dress(mesh, mesh.userData.at[0]);
  }
  for (const root of meshRoots) {
    if (seen.has(root)) continue;
    seen.add(root);
    root.updateMatrixWorld(true);
    root.traverse((mesh) => mesh.isMesh && mesh.material.name === NAME && dress(mesh, mesh.matrixWorld));
  }
}

function dress(mesh, matrix) {
  steel ??= makeSteel();
  mesh.geometry = mesh.geometry.clone(); // the viewer shares it with the file
  lay(mesh.geometry, matrix);
  mesh.material = steel;
  mesh.userData.lit = steel;
  if (mesh.userData.asModelled) mesh.userData.asModelled.color = COLOR;
}
