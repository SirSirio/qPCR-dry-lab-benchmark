// What the picture is drawn into. Three draws the scene into a large picture of its own, with four samples for each point, and from there onto
// the page. For a small graphics chip that alone was a large part of the work, whatever stood in the scene:
// - the page itself had four samples for each point, too, which nobody sees (ONE_SAMPLE in look.py takes them away);
// - the small axes in the corner were drawn as a second whole picture. Now they are a small one, that is only drawn when the view turns;
// - while something moves on a slow computer, one sample is enough: `soften` then makes the edges soft, on the way to the page. See light.js.

import * as THREE from "three";

const { abs, dot, float, Fn, If, ivec2, max, min, renderOutput, screenUV, select, sqrt, texture, textureLoad, textureSize, uniform, uv, vec2, vec3, vec4 } = THREE.TSL;

const SAMPLES = 4;
const AXES = 128; // pixels, as in the viewer's ViewHelper.js
const LAST = 1e10; // of the order of drawing: over everything

const fine = { samples: SAMPLES, target: null, quad: null };
const quick = { samples: 0, target: null, quad: null };
let now = fine;

/** From the next picture on: with one sample for each point and softened edges, or with four samples. */
export const drawQuick = (wanted) => (now = wanted ? quick : fine);

/** Once, before the first picture. */
export function prepareSurface({ renderer }) {
  const nodes = renderer._nodes;
  // The viewer may have drawn a frame already, into one without samples.
  renderer._frameBufferTarget?.dispose();
  fine.quad = renderer._quad;
  quick.quad = new THREE.QuadMesh(new THREE.NodeMaterial());
  const targetOf = renderer._getFrameBufferTarget.bind(renderer);
  renderer._getFrameBufferTarget = () => {
    renderer._frameBufferTarget = now.target;
    renderer._quad = now.quad;
    renderer.samples = now.samples;
    const target = targetOf();
    renderer.samples = 0; // of the page
    if (!target) return null; // this picture is not for the page: a shadow, the axes. Then the one for the page must stay
    if (target !== now.target) dress(target, renderer);
    return (now.target = target);
  };
  const onto = nodes.getOutputNode.bind(nodes);
  nodes.getOutputNode = (picture) => {
    const plain = onto(picture); // also when it is not used: so three knows that this picture has its way onto the page
    return quick.target?.texture === picture ? renderOutput(soften(picture), renderer.toneMapping, renderer.currentColorSpace) : plain;
  };
}

function dress(target, { backend }) {
  // Its depth picture must have as many samples as its colours. If three makes one by itself, that takes the number of whatever target is drawn into at
  // this moment. When somebody clears the page before the first picture (the axes do), that is none: then the graphics card refuses each picture, and
  // the page stays white. A depth picture that is given to a target knows it, and asks that one.
  if (backend.isWebGPUBackend) target.depthTexture = new THREE.DepthTexture(target.width, target.height);
  if (now === quick) target.texture.minFilter = target.texture.magFilter = THREE.LinearFilter;
}

/** Soft edges from one sample: along an edge, the colours of its two sides are mixed. The known method "FXAA" (T. Lottes, NVIDIA 2009), in its short form.
 * Most points lie on no edge, and are done after five looks at the picture. */
const soften = (picture) => Fn(() => {
  const size = ivec2(textureSize(texture(picture)));
  const point = vec2(1).div(vec2(size));
  const here = ivec2(screenUV.mul(vec2(size))).toVar();
  const lightAt = (x, y) => light(textureLoad(picture, here.add(ivec2(x, y)).clamp(ivec2(0), size.sub(1))).rgb).toVar();
  const light = (colour) => sqrt(dot(min(colour, vec3(1)), vec3(0.299, 0.587, 0.114)));
  const colour = textureLoad(picture, here).rgb.toVar();
  const middle = light(colour).toVar();
  const [a, b, c, d] = [lightAt(-1, -1), lightAt(1, -1), lightAt(-1, 1), lightAt(1, 1)];
  const darkest = min(middle, min(min(a, b), min(c, d))).toVar();
  const brightest = max(middle, max(max(a, b), max(c, d))).toVar();
  If(brightest.sub(darkest).greaterThan(max(float(0.03), brightest.mul(0.125))), () => {
    const along = vec2(c.add(d).sub(a.add(b)), a.add(c).sub(b.add(d))).toVar();
    const least = max(a.add(b).add(c).add(d).mul(0.03125), 1 / 128);
    const way = along.div(min(abs(along.x), abs(along.y)).add(least)).clamp(-8, 8).mul(point).toVar();
    const on = (share) => texture(picture, screenUV.add(way.mul(share))).level(0).rgb;
    const near = on(-1 / 6).add(on(1 / 6)).mul(0.5).toVar();
    const far = near.mul(0.5).add(on(-0.5).add(on(0.5)).mul(0.25)).toVar();
    const tooFar = light(far).lessThan(darkest).or(light(far).greaterThan(brightest));
    colour.assign(select(tooFar, near, far));
  });
  return vec4(colour, 1);
})();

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
