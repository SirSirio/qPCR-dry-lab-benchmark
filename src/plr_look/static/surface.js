// What the picture is drawn into. Three draws the scene into a large picture of its own, with four samples for each point, and from there onto
// the page. For a small graphics chip that alone was a third of the work, whatever stood in the scene:
// - the page itself had four samples for each point, too, which nobody sees (ONE_SAMPLE in look.py takes them away);
// - each colour took 8 bytes. 4 are enough for a picture without a see-through background;
// - the small axes in the corner were drawn as a second whole picture. Now they are a small one, that is only drawn when the view turns.

import * as THREE from "three";

const { texture, uniform, uv, vec2, vec4 } = THREE.TSL;

const SAMPLES = 4;
const AXES = 128; // pixels, as in the viewer's ViewHelper.js
const LAST = 1e10; // of the order of drawing: over everything

/** Once, before the first picture. */
export function prepareSurface({ renderer }) {
  const { backend } = renderer;
  const small = backend.isWebGPUBackend && backend.device.features.has("rg11b10ufloat-renderable");
  const targetOf = renderer._getFrameBufferTarget.bind(renderer);
  renderer._getFrameBufferTarget = () => {
    const isNew = renderer._frameBufferTarget === null;
    renderer.samples = SAMPLES;
    const target = targetOf();
    renderer.samples = 0; // of the page
    if (isNew && target && small) Object.assign(target.texture, { format: THREE.RGBFormat, type: THREE.UnsignedInt101111Type });
    return target;
  };
}

/** The axes in the corner, as a picture of their own on a small sheet in the scene. Returns what must be called before each frame. */
export function makeAxes(picture) {
  const { renderer, view, viewportEl } = picture;
  const shown = new THREE.RenderTarget(2 * AXES, 2 * AXES, { samples: SAMPLES, type: THREE.HalfFloatType });
  const [corner, size] = [uniform(new THREE.Vector2()), uniform(new THREE.Vector2(1, 1))];
  const material = new THREE.NodeMaterial();
  Object.assign(material, { transparent: true, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
  material.vertexNode = vec4(corner.add(uv().mul(size)).mul(2).sub(1), 0, 1);
  material.fragmentNode = texture(shown.texture, renderer.backend.isWebGPUBackend ? vec2(uv().x, uv().y.oneMinus()) : uv());
  const sheet = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), material);
  Object.assign(sheet, { frustumCulled: false, renderOrder: LAST });
  view.add(sheet);
  // The viewer's helper thinks that it draws into the corner of the page.
  const page = { isWebGPURenderer: true, clearDepth() {}, getViewport() {}, setViewport() {}, render: (axes, camera) => renderer.render(axes, camera) };
  const turned = new THREE.Quaternion();
  let known = null;
  let draw = null;
  return () => {
    const { viewHelper, camera } = picture;
    sheet.visible = !!viewHelper && renderer.getRenderTarget() === null;
    if (!viewHelper) return;
    size.value.set(AXES / (viewportEl.clientWidth || 1), AXES / (viewportEl.clientHeight || 1));
    corner.value.set(viewHelper.corner === "left" ? 0 : 1 - size.value.x, 0);
    const isNew = viewHelper !== known;
    if (isNew) {
      [known, draw] = [viewHelper, viewHelper.render];
      viewHelper.render = () => {};
    }
    if (!isNew && turned.equals(camera.quaternion)) return;
    turned.copy(camera.quaternion);
    renderer.setRenderTarget(shown);
    draw.call(viewHelper, page);
    renderer.setRenderTarget(null);
  };
}
