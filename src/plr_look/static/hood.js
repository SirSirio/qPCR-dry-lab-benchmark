// The front window of a robot, folded up as somebody does who works at its deck. The model of PyLabRobot has it shut, as one sheet with a black strip
// at its lower edge, and that strip lies across the plates in every view from the front. No new shape is made: the sheet is cut at the hinge, and
// what is below it is turned.

import * as THREE from "three";

import { modelMeshes } from "/drawn.js";
import { world } from "/world.js";
import { corners, cutAt } from "./cut_shape.js";

const SHEET = /glaz|glass|acrylic|\.png$/i; // names of materials: the sheet, and the stickers on it, which are named after their pictures

/** `models`: the names of the models with this window. `deep`: from where to where the sheet is, front to back, in mm of the model. `above`: the lower
 * edge of what is moved. `hinge`: how high the hinge is. `turn`: degrees, 90 is level to the front, more is up. */
export function makeHood({ models, deep: [front, back], above, hinge, turn }) {
  const seen = new WeakSet();
  return () => {
    for (const built of modelMeshes) {
      if (seen.has(built)) continue;
      seen.add(built);
      if (!models.includes(world.models[built.modelIndex].model)) continue;
      for (const mesh of built.meshes) open(mesh);
    }
  };

  function open(mesh) {
    if (!mesh.material.map && !SHEET.test(mesh.material.name)) return; // the posts of the frame reach into the same place, and stay
    const here = mesh.userData.at[0]; // from the file to mm of the model
    const inSheet = (points) => points.every(({ y, z }) => y > front && y < back && z > above);
    const triangles = corners(mesh.geometry, here);
    if (!triangles.some((one) => inSheet(one.map(({ point }) => point)))) return;
    const around = new THREE.Matrix4().makeTranslation(0, 0, hinge).multiply(new THREE.Matrix4().makeRotationX(THREE.MathUtils.degToRad(-turn))).multiply(new THREE.Matrix4().makeTranslation(0, 0, -hinge));
    const turned = new THREE.Matrix3().setFromMatrix4(around);
    const all = triangles.flatMap((one) => {
      if (!inSheet(one.map(({ point }) => point))) return [one];
      const { low, high } = cutAt(one, hinge);
      for (const { point, normal } of low.flat()) {
        point.applyMatrix4(around);
        normal.applyMatrix3(turned);
      }
      return [...low, ...high];
    });
    mesh.geometry = shapeOf(all.flat(), here.clone().invert(), mesh.geometry);
  }
}

function shapeOf(points, back, before) {
  const shape = new THREE.BufferGeometry();
  const turned = new THREE.Matrix3().getNormalMatrix(back);
  shape.setAttribute("position", new THREE.Float32BufferAttribute(points.flatMap(({ point }) => point.clone().applyMatrix4(back).toArray()), 3));
  shape.setAttribute("normal", new THREE.Float32BufferAttribute(points.flatMap(({ normal }) => normal.clone().applyMatrix3(turned).normalize().toArray()), 3));
  if (before.attributes.uv) shape.setAttribute("uv", new THREE.Float32BufferAttribute(points.flatMap(({ uv }) => uv.toArray()), 2));
  shape.setIndex(points.map((_, k) => k));
  return shape;
}
