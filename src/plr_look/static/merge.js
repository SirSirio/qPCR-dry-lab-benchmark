// Fewer things to draw. A model from a drawing program has one mesh for each colour, and a graphics card gets each of them as an order of
// its own: a lab with ten machines has more than 700. Here all meshes of one model become one, and the colours go into its corners.
// The viewer goes on as if the file had been like that: it moves, hides and forgets the new mesh as its own.

import * as THREE from "three";

import { modelMeshes, own, remember } from "/drawn.js";
import { GLAZED_MAX_OPACITY } from "/constants.js";
import { invalidate } from "/frame.js";
import { view } from "/renderer.js";

const { attribute } = THREE.TSL;
const PLAIN = ["map", "normalMap", "roughnessMap", "metalnessMap", "emissiveMap", "alphaMap", "aoMap", "bumpMap", "displacementMap", "lightMap"];
const ITSELF = new THREE.Matrix4();
const shapes = new Map(); // the shapes of the old meshes -> the new one: the same file is merged once, for however many scenes

/** Looks at the models that have come since the last call. Before each frame; without new models it costs nothing. */
export function makeMerged() {
  const seen = new WeakSet();
  return () => {
    for (const built of modelMeshes) {
      if (seen.has(built)) continue;
      seen.add(built);
      merge(built);
    }
  };
}

/** What may share one mesh: "" for a mesh that must stay alone. */
function kindOf({ material, geometry }) {
  const shiny = material.isMeshPhysicalMaterial && (material.clearcoat > 0 || material.transmission > 0 || material.sheen > 0 || material.iridescence > 0);
  if (!material.isMeshStandardMaterial || shiny || material.flatShading || material.alphaTest > 0 || PLAIN.some((map) => material[map])) return "";
  if (geometry.attributes.color || !geometry.attributes.normal || Object.keys(geometry.morphAttributes).length) return "";
  return `${material.side} ${material.transparent ? material.opacity : "solid"} ${material.depthWrite}`;
}

function merge(built) {
  const groups = new Map();
  for (const mesh of built.meshes) {
    const kind = kindOf(mesh);
    if (kind) groups.set(kind, [...(groups.get(kind) ?? []), mesh]);
  }
  for (const meshes of groups.values()) {
    if (meshes.length < 2) continue;
    const first = meshes[0];
    const { side, transparent, opacity, depthWrite } = first.material;
    const material = new THREE.MeshStandardNodeMaterial({ side, transparent, opacity, depthWrite });
    material.colorNode = attribute("paint", "vec4").xyz;
    material.roughnessNode = attribute("paint", "vec4").w;
    material.emissiveNode = attribute("glow", "vec4").xyz;
    material.metalnessNode = attribute("glow", "vec4").w;
    const key = meshes.map(({ geometry, material }) => `${geometry.uuid} ${material.color.getHex()}`).join();
    if (!shapes.has(key)) shapes.set(key, shapeOf(meshes));
    const mesh = new THREE.InstancedMesh(shapes.get(key), material, first.count);
    mesh.instanceMatrix.copy(first.instanceMatrix); // the places come below, from the resources themselves
    mesh.visible = first.visible;
    Object.assign(mesh.userData, {
      at: [ITSELF], // its corners already stand where the file has them
      instances: first.userData.instances,
      lit: material,
      asModelled: { transparent, opacity, depthWrite, color: 0xffffff, glazed: transparent && opacity <= GLAZED_MAX_OPACITY },
    });
    own(built, mesh, material);
    place(mesh, first);
    view.add(mesh);
    built.meshes = built.meshes.filter((old) => !meshes.includes(old));
    built.meshes.push(mesh);
    for (const old of meshes) {
      view.remove(old);
      old.count = 0; // the viewer still writes places into it, and nobody reads them
    }
  }
  invalidate();
}

/** Each instance where the first of the old meshes has it, without that mesh's own place in the file. */
function place(mesh, old) {
  const back = old.userData.at[0].clone().invert();
  const matrix = new THREE.Matrix4();
  old.userData.instances.forEach((index, slot) => {
    old.getMatrixAt(slot, matrix);
    mesh.setMatrixAt(slot, matrix.multiply(back));
    remember(index, mesh, slot, mesh.userData.at); // now it goes with its resource
  });
  mesh.instanceMatrix.needsUpdate = true;
}

/** One shape from many. Every corner keeps the colour, the roughness, the metal and the light of its old mesh. */
function shapeOf(meshes) {
  const [places, normals, paint, glow, corners] = [[], [], [], [], []];
  const point = new THREE.Vector3();
  for (const { geometry, material, userData } of meshes) {
    const { position, normal } = geometry.attributes;
    const matrix = userData.at[0];
    const turn = new THREE.Matrix3().getNormalMatrix(matrix);
    const start = places.length / 3;
    const light = material.emissive.clone().multiplyScalar(material.emissiveIntensity);
    for (let i = 0; i < position.count; i++) {
      places.push(...point.fromBufferAttribute(position, i).applyMatrix4(matrix));
      normals.push(...point.fromBufferAttribute(normal, i).applyMatrix3(turn).normalize());
      paint.push(material.color.r, material.color.g, material.color.b, material.roughness);
      glow.push(light.r, light.g, light.b, material.metalness);
    }
    const count = geometry.index?.count ?? position.count;
    const mirrored = matrix.determinant() < 0; // then the front would be the back
    for (let i = 0; i < count; i += 3)
      for (const k of mirrored ? [0, 2, 1] : [0, 1, 2]) corners.push(start + (geometry.index?.getX(i + k) ?? i + k));
  }
  const shape = new THREE.BufferGeometry();
  shape.setAttribute("position", new THREE.Float32BufferAttribute(places, 3));
  shape.setAttribute("normal", new THREE.Float32BufferAttribute(normals, 3));
  shape.setAttribute("paint", new THREE.Float32BufferAttribute(paint, 4));
  shape.setAttribute("glow", new THREE.Float32BufferAttribute(glow, 4));
  shape.setIndex(corners);
  return shape;
}
