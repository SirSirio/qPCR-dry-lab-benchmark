// Models of what is not in the room yet. PyLabRobot makes the arm, the channels and the gripper of a robot only in its setup, so their files came after
// Play: for some moments channels hung in the air, and the page stood still while the graphics card got ready for them. Here they are read, and made
// ready, before the first picture.

import * as THREE from "three";

import { view } from "/renderer.js";
import { gltfLoader, parsedByUrl } from "/models.js";
import { mergeCarried } from "./merge.js";

const FAR_BELOW = -50000; // mm: nobody sees them there

/** `urls`: where the viewer will look for the files. Begins at once; gives a function that waits for them, puts one of each into the scene, and gives back
 * how to take them out. */
export function loadSoon(urls) {
  const read = urls.map((url) => gltfLoader.loadAsync(url).then((file) => (parsedByUrl.set(url, file), file)).catch(() => null)); // without it the viewer asks again later
  return async () => {
    const roots = (await Promise.all(read)).filter(Boolean).map((file) => {
      const root = new THREE.Group().add(file.scene.clone(true));
      root.position.z = FAR_BELOW;
      root.scale.setScalar(1000);
      root.traverse((part) => {
        if (!part.isMesh) return;
        part.material = part.material.clone();
        part.castShadow = part.receiveShadow = true;
        part.userData.asModelled = {};
      });
      view.add(root);
      mergeCarried(root);
      return root;
    });
    return () => roots.forEach((root) => view.remove(root));
  };
}
