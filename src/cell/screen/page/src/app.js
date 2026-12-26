/* one version of the room: builds the scene, the lists and the controls. unmount() removes everything again,
   state() tells the other version what to take over */
function mount(version, carried = {}) {
const LAB = DATA.versions[version], isMain = version === 'g';
const { MACHINES, PLACES, ROUTES, HIGHEST, NEST, SPOT_A, SPOT_B, DECK, READER, TECAN, CAPPER, BIN, shelfGroup } = facts(isMain);
const { room, rail, arm, boxes, stations, paths, extras } = LAB;
let alive = true; const stopper = new AbortController(), listen = (el, type, fn) => el.addEventListener(type, fn, { signal: stopper.signal });
const BOX = Object.fromEntries(boxes.map(b => [b.id, b]));
const RAD = Math.PI / 180, GRIP_ABOVE_SEAT = 20, OUT = 220;
const PLATE = { l: 127.76, w: 85.48, h: 25 };
const machine = id => MACHINES.find(m => m.id === id);
const place = st => PLACES.find(p => p[0] === st), placeName = st => place(st)[1];
const lower = s => /^(STAR|Tecan)/.test(s) ? s : s[0].toLowerCase() + s.slice(1);

/* ---------- arm mathematics (same formulas as the layout check) ---------- */
const mod = (a, n) => ((a % n) + n) % n;
function ik(wx, wy, side) {
  const r = Math.hypot(wx, wy), c = (r * r - arm.L1 ** 2 - arm.L2 ** 2) / (2 * arm.L1 * arm.L2);
  if (Math.abs(c) > 1) return null;
  const j3 = side * Math.acos(c);
  const j2 = mod(Math.atan2(wy, wx) - Math.atan2(arm.L2 * Math.sin(j3), arm.L1 + arm.L2 * Math.cos(j3)) + Math.PI, 2 * Math.PI) - Math.PI;
  const e = mod(j3, 2 * Math.PI);
  if (Math.abs(j2) > 93 * RAD || e < 12 * RAD || e > 348 * RAD) return null;
  return [j2, e];
}
function fk(p) {                                   // room position of the plate centre in the gripper
  const a = p.j2 + p.j3;
  return [p.s + arm.L1 * Math.cos(p.j2) + arm.L2 * Math.cos(a) + arm.tool * Math.cos(p.yaw),
    rail.y + arm.L1 * Math.sin(p.j2) + arm.L2 * Math.sin(a) + arm.tool * Math.sin(p.yaw), p.z];
}
/* one entry per station, direction and rail position: only positions with a checked path stay in the list */
const OPTIONS = paths.map(p => {
  const s = stations.find(q => q.station === p.station && p.dir[0] === q.gripper_points[0] && p.dir[1] === q.gripper_points[1]);
  return s && s.full_path_at_shoulder_x.includes(p.s) ? { station: s, name: s.station.replace(', plate turned', ''), grip: s.grip, dir: s.gripper_points, path: p, z: s.seat_height + GRIP_ABOVE_SEAT } : null;
}).filter(Boolean);
const HOME = { j2: LAB.fold[0] * RAD, j3: LAB.fold[1] * RAD, yaw: LAB.fold[2] * RAD };
const optionsFor = name => OPTIONS.filter(o => o.name === name);
const optionAt = (name, grip) => optionsFor(name).find(o => !grip || o.grip === grip);
/* places the pipetting robot's own gripper serves: they are no stations of the arm, or it shares them with the arm */
const ownAt = (name, x, y, seat) => ({ name, station: { plate_centre: [x, y], seat_height: seat }, z: seat + GRIP_ABOVE_SEAT, dir: [0, 1], grip: 'short sides' });
const ownStation = name => { const s = stations.find(q => q.station === name); return ownAt(name, ...s.plate_centre, s.seat_height); };
const OWN = isMain ? { [SPOT_A]: ownStation(SPOT_A), [SPOT_B]: ownStation(SPOT_B), [DECK]: ownAt(DECK, 1316, 1692, 1022) }
  : { [NEST]: ownStation(NEST), [READER]: ownAt(READER, BOX.cytation5.x + BOX.cytation5.w + 67, 2072, 940) };
const SWAP_X = 743;                                 // the plate spots outside the left wall
const plateYaw = o => Math.atan2(o.dir[1], o.dir[0]) + (o.grip === 'short sides' ? Math.PI / 2 : 0);   // direction of the long side in the room

/* ---------- scene ---------- */
const scene = new T.Scene(), camera = new T.PerspectiveCamera(32, 1, 0.05, 60), world = new T.Group();
world.rotation.x = -Math.PI / 2; world.scale.setScalar(0.001); world.position.set(-room.L / 2000, 0, room.W / 2000);
scene.add(world); world.updateMatrixWorld(true);
const toView = (x, y, z) => new T.Vector3(x, y, z).applyMatrix4(world.matrixWorld);
const hemi = new T.HemisphereLight(0xffffff, 0x8a949a, 2.1), sun = new T.DirectionalLight(0xffffff, 2.1);
sun.position.set(-2.2, 6, 3.4); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.01;
Object.assign(sun.shadow.camera, { left: -3.6, right: 3.6, top: 3, bottom: -3, near: 1, far: 13 });
const lamp = new T.DirectionalLight(0xffffff, .7); lamp.position.set(0, 0, 1); camera.add(lamp); lamp.target = camera; scene.add(hemi, sun, camera);   // a weak lamp on the camera


const COLORS = {
  light: { bg: 0xe9edef, floor: 0xd9dfe2, grid: 0xbcc6cb, wall: 0xf1f4f5, line: 0x5a6870, shell: 0xf1f3f4, shell2: 0xcfd6da, dark: 0x3b464d, metal: 0x9ba7ae, rack: 0x87949c, glass: 0xa9c6cf, cap: 0x2f6fb0, tube: 0xdfe9ee, liquid: 0xd39a2f, accent: 0x0a6c74, plate: 0xe8762c, tip: 0x6f9aa8, warm: 0xc9583a, cold: 0x3f7fae, stop: 0xb8322a, arm: 0xfafbfb, column: 0x2b3238, edge: 0x37434a, edgeA: .34, hemi: 1.75, sun: 1.6 },
  dark: { bg: 0x141b1f, floor: 0x222b30, grid: 0x36424a, wall: 0x27323850 >>> 8, line: 0x8b9aa3, shell: 0x9aa6ad, shell2: 0x75828a, dark: 0x20282d, metal: 0x6c7981, rack: 0x5c6971, glass: 0x4f7680, cap: 0x4c8fd0, tube: 0xa9b8bf, liquid: 0xd9a441, accent: 0x5cc4cc, plate: 0xf28a3d, tip: 0x5b8896, warm: 0xd06a4b, cold: 0x5795c4, stop: 0xc9473d, arm: 0xc6d0d5, column: 0x10161a, edge: 0x0b1013, edgeA: .55, hemi: 1.35, sun: 1.4 }
};
COLORS.dark.wall = 0x273238;
let theme = 'light';
const mats = [];                                   // every material with its colour name, for the theme switch
function material(kind, extra = {}) {
  const m = new T.MeshStandardMaterial({ roughness: .72, metalness: kind === 'metal' ? .25 : .02, ...extra });
  m.userData = { kind, base: extra.opacity ?? 1 }; mats.push(m); return m;
}
const lineMats = [];
function lineMaterial(kind, opacity = 1, extra = {}) { const m = new T.LineBasicMaterial({ transparent: opacity < 1, opacity, ...extra }); m.userData = { kind, base: opacity }; lineMats.push(m); return m; }

/* a "part" is one selectable thing with its own materials, so it can become see-through alone */
const PARTS = {};
class Part {
  constructor(id, side) { this.id = id; this.side = side; this.g = new T.Group(); this.g.userData.part = this; this.m = {}; this.fade = 1; this.aim = 1; this.edge = lineMaterial('edge', .34); world.add(this.g); PARTS[id] = this; }
  mat(kind) { return this.m[kind] ??= kind === 'glass' ? material('glass', { transparent: true, opacity: .28, depthWrite: false, roughness: .2 }) : material(kind); }
  add(geo, kind, x = 0, y = 0, z = 0, edges = true, shadow = true) {
    const me = new T.Mesh(geo, this.mat(kind)); me.position.set(x, y, z); me.castShadow = shadow && kind !== 'glass'; me.receiveShadow = kind !== 'glass'; this.g.add(me);
    if (edges) { const l = new T.LineSegments(new T.EdgesGeometry(geo, 30), this.edge); l.raycast = () => {}; me.add(l); }
    return me;
  }
  box(kind, x, y, z, w, d, h, edges = true) { return this.add(new T.BoxGeometry(w, d, h), kind, x + w / 2, y + d / 2, z + h / 2, edges); }
  data(kind, id, edges = true) { const b = BOX[id] ?? extras.find(e => e.id === id); return this.box(kind, b.x, b.y, b.z, b.w, b.d, b.h, edges); }
  cyl(kind, cx, cy, z, r, h, edges = true, axis = 'z') { const g = new T.CylinderGeometry(r, r, h, 40); if (axis === 'z') g.rotateX(Math.PI / 2); if (axis === 'x') g.rotateZ(Math.PI / 2); return this.add(g, kind, cx, cy, axis === 'z' ? z + h / 2 : z, edges); }
  spot(cx, cy, z) { for (const [x, y, w, d] of [[-75, -54, 150, 6], [-75, 48, 150, 6], [-75, -48, 6, 96], [69, -48, 6, 96]]) this.box('accent', cx + x, cy + y, z, w, d, 4, false); this.box('metal', cx - 69, cy - 48, z, 138, 96, 3, false); }   // marks an empty plate spot
  setFade(f) {
    this.fade = f;
    for (const m of Object.values(this.m)) { m.opacity = m.userData.base * f; m.transparent = m.opacity < .995; m.depthWrite = m.opacity > .6; m.needsUpdate = true; }
    this.edge.opacity = COLORS[theme].edgeA * (f < 1 ? .55 : 1); this.edge.transparent = true;
  }
}
const extrude = (pts, h) => { const s = new T.Shape(); pts.forEach((p, i) => i ? s.lineTo(...p) : s.moveTo(...p)); return new T.ExtrudeGeometry(s, { depth: h, bevelEnabled: false }); };

/* room: each wall is drawn only from the inside, so the near walls disappear */
const roomGroup = new T.Group(); world.add(roomGroup);
{
  const { L, W, H } = room, floorM = material('floor', { roughness: .95 }), wallM = new T.MeshBasicMaterial({ transparent: true, opacity: .75, depthWrite: false });
  wallM.userData = { kind: 'wall', base: .75 }; mats.push(wallM);
  const quad = (a, b, c, d, m) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([...a, ...b, ...c, ...a, ...c, ...d], 3)); g.computeVertexNormals(); const q = new T.Mesh(g, m); q.receiveShadow = true; roomGroup.add(q); return q; };
  floorM.side = T.DoubleSide;
  quad([0, 0, 0], [L, 0, 0], [L, W, 0], [0, W, 0], floorM);
  quad([0, W, 0], [L, W, 0], [L, W, H], [0, W, H], wallM).receiveShadow = false;
  quad([L, 0, 0], [0, 0, 0], [0, 0, H], [L, 0, H], wallM).receiveShadow = false;
  quad([0, 0, 0], [0, W, 0], [0, W, H], [0, 0, H], wallM).receiveShadow = false;
  quad([L, W, 0], [L, 0, 0], [L, 0, H], [L, W, H], wallM).receiveShadow = false;
  const segs = (list, m) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(list.flat(2), 3)); const l = new T.LineSegments(g, m); roomGroup.add(l); return l; };
  const grid = []; for (let x = 500; x < L; x += 500) grid.push([x, 0, 1], [x, W, 1]); for (let y = 500; y < W; y += 500) grid.push([0, y, 1], [L, y, 1]);
  segs(grid, lineMaterial('grid'));
  const c = [[0, 0], [L, 0], [L, W], [0, W]], frame = [];
  c.forEach((p, i) => { const q = c[(i + 1) % 4]; frame.push([...p, 0], [...q, 0], [...p, H], [...q, H], [...p, 0], [...p, H]); });
  segs(frame, lineMaterial('line', .55));
  // door: the two leaves of a container door fill the right end wall
  const x = L - 2; segs([[x, 25, 10], [x, W / 2 - 8, 10], [x, W / 2 - 8, 10], [x, W / 2 - 8, H - 25], [x, W / 2 - 8, H - 25], [x, 25, H - 25], [x, 25, H - 25], [x, 25, 10],
    [x, W / 2 + 8, 10], [x, W - 25, 10], [x, W - 25, 10], [x, W - 25, H - 25], [x, W - 25, H - 25], [x, W / 2 + 8, H - 25], [x, W / 2 + 8, H - 25], [x, W / 2 + 8, 10],
    [x, W / 2 - 60, 900], [x, W / 2 - 60, 1200], [x, W / 2 + 60, 900], [x, W / 2 + 60, 1200]], lineMaterial('accent'));
}

/* things the arm carries: a plate, a tip box or a rack of 96 tubes with screw caps; the origin is the middle of the bottom */
const STOCK = {};
function item(p, kind) {
  const g = new T.Group(), put = (k, w, d, h, z = 0, e = true) => { const m = p.add(new T.BoxGeometry(w, d, h), k, 0, 0, z + h / 2, e); g.add(m); return m; };
  if (kind.endsWith('tubes')) {
    put('shell2', 127.76, 85.48, 24); const tube = new T.CylinderGeometry(3.3, 3.3, 16, 10), cap = new T.CylinderGeometry(4.1, 4.1, 11, 10); tube.rotateX(Math.PI / 2); cap.rotateX(Math.PI / 2);
    const caps = new T.InstancedMesh(cap, p.mat('cap'), 96), tubes = new T.InstancedMesh(tube, p.mat(kind === 'filled tubes' ? 'liquid' : 'tube'), 96), m = new T.Matrix4();
    for (let i = 0; i < 96; i++) { const x = (i % 12 - 5.5) * 9, y = (Math.floor(i / 12) - 3.5) * 9; caps.setMatrixAt(i, m.makeTranslation(x, y, 43.5)); tubes.setMatrixAt(i, m.makeTranslation(x, y, 31)); }
    caps.castShadow = true; g.add(tubes, caps); g.userData.caps = caps;
  } else if (kind === 'tips') { put('shell2', 127.76, 85.48, 42); put('tip', 122, 80, 18, 42); }
  else if (kind === 'plates') { put('shell', 127.76, 85.48, 41); put('shell2', 120, 78, 4, 41, false); }
  else if (kind === 'supply') { put('shell2', 127.76, 85.48, 45); put('cap', 60, 87, 14, 18, false); }
  else { put('plate', PLATE.l, PLATE.w, PLATE.h); }
  return g;
}

const stockBox = st => BOX[st.replace(/ (\d)$/, '_$1')] ?? BOX[st.replaceAll(' ', '_')];
function stock(p, kind, station) { const b = stockBox(station), it = item(p, kind); it.position.set(b.x + b.w / 2, b.y + b.d / 2, b.z); p.g.add(it); STOCK[station] = it; }

/* ---------- machines, built from simple shapes inside their boxes ---------- */
const FRONT = 'front', BACK = 'back', MID = 'mid';
{ // racks and stands
  let p = new Part('rackA', FRONT); boxes.filter(b => b.id.startsWith('rackA')).forEach(b => p.data('rack', b.id));
  p = new Part('rackB', FRONT); boxes.filter(b => b.id.startsWith('rackB')).forEach(b => p.data('rack', b.id)); p.data('rack', 'microspin_frame'); extras.filter(b => b.id.startsWith('spin_rail')).forEach(b => p.data('rack', b.id));
  p = new Part('cytoRack', FRONT); boxes.filter(b => b.id.startsWith('cyto_') || b.id === 'cytomat_skid' || b.id === 'cytomat_shelf').forEach(b => p.data('rack', b.id));
}
if (isMain) { // picture reader on its shelf, the tray comes out towards the arm
  const p = new Part('reader', BACK), b = BOX.cytation5, cx = BOX.cytation5_tray.x + 65;
  p.box('shell', b.x, b.y, b.z, b.w, b.d, 300); p.box('shell2', b.x + 14, b.y + 46, b.z + 300, b.w - 28, b.d - 60, b.h - 300);
  p.box('dark', cx - 90, b.y - 2, b.z + 90, 180, 5, 74, false); p.box('dark', b.x + 40, b.y - 2, b.z + 215, b.w - 80, 5, 46, false); p.data('metal', 'cytation5_tray');
} else { // picture reader on its table, the tray comes out on the right side
  const p = new Part('reader', BACK), b = BOX.cytation5, x1 = b.x + b.w; p.data('rack', 'reader_table'); boxes.filter(q => q.id.startsWith('reader_leg')).forEach(q => p.data('rack', q.id));
  p.box('shell', b.x, b.y, b.z, b.w, b.d, 300); p.box('shell2', b.x + 14, b.y + 14, b.z + 300, b.w - 60, b.d - 28, b.h - 300);
  p.box('dark', x1 - 3, b.y + 118, b.z + 98, 5, 180, 74, false); p.box('dark', x1 - 3, b.y + 40, b.z + 215, 5, b.d - 80, 46, false); p.data('metal', 'reader_tray');
}
{ // Tecan reader on its shelf, the tray comes out towards the arm
  const p = new Part('tecan', BACK), b = BOX.tecan; p.box('shell', b.x, b.y, b.z, b.w, b.d, 170); p.box('shell2', b.x + 12, b.y + 40, b.z + 170, b.w - 24, b.d - 52, b.h - 170);
  const cx = BOX.tecan_tray.x + BOX.tecan_tray.w / 2; p.box('dark', cx - 85, b.y - 2, b.z + 78, 170, 4, 62, false); p.box('accent', b.x + 24, b.y - 2, b.z + 24, 90, 4, 10, false); p.data('metal', 'tecan_tray');
}
let spinDoor;
{ // centrifuge: round body, the opening is cut out at the front, the door turns around the middle
  const p = new Part('spin', FRONT), b = BOX.microspin, cx = b.x + b.w / 2, cy = b.y + b.d / 2, R = b.w / 2, half = 85, inner = 52, seat = 240;
  p.cyl('shell', cx, cy, b.z, R, seat);
  const a0 = Math.asin(half / R), body = [[-half, inner], [half, inner]], N = 72;
  for (let i = 0; i <= N; i++) { const a = Math.PI / 2 - a0 - (2 * Math.PI - 2 * a0) * i / N; body.push([R * Math.cos(a), R * Math.sin(a)]); }
  p.add(extrude(body, b.h - seat), 'shell', cx, cy, b.z + seat);
  const r = R - 3, d0 = Math.asin((half - 3) / r), door = [[-(half - 3), inner + 3], [half - 3, inner + 3]];
  for (let i = 0; i <= 12; i++) { const a = Math.PI / 2 - d0 + 2 * d0 * i / 12; door.push([r * Math.cos(a), r * Math.sin(a)]); }
  spinDoor = p.add(extrude(door, b.h - seat - 6), 'shell2', cx, cy, b.z + seat + 1);
  p.box('metal', cx - 64, cy + 65, b.z + seat, 128, 86, 5, false); p.cyl('dark', cx, cy - 60, b.z + b.h, 70, 2, false); p.box('dark', cx - 45, cy + R - 9, b.z + 90, 90, 10, 50, false);
}
{ // tube capper
  const p = new Part('capper', FRONT), b = BOX.intellixcap, y1 = b.y + b.d;
  p.box('shell', b.x, b.y, b.z, b.w, b.d, 300); p.box('dark', b.x + 45, y1 - 3, b.z + 8, b.w - 90, 5, 110, false); p.box('dark', b.x + 78, y1 - 3, b.z + 175, 100, 5, 70, false);
  p.data('metal', 'intellixcap_tray'); p.cyl('stop', b.x + b.w - 48, y1 - 60, b.z + 300, 20, 40, false);
}
for (const [id, tray, kind] of [['cytomat_cold', 'cold_tray', 'cold'], ['cytomat_warm', 'warm_tray', 'warm']]) { // the two Cytomats: gate and shelf towards the arm
  const p = new Part(kind, FRONT), b = BOX[id], y1 = b.y + b.d, gx = 2019;
  p.data('shell', id); p.box(kind, b.x, y1 - 2, b.z + b.h - 70, b.w, 5, 26, false);
  p.box('shell2', gx - 95, y1 - 1, b.z + 175, 190, 7, 150); p.box('dark', gx - 72, y1 + 4, b.z + 205, 144, 4, 92, false);
  p.data('metal', tray); p.box('dark', b.x + 40, y1 - 2, b.z + 420, 120, 5, 260, false);
  for (let i = 0; i < 6; i++) p.box('shell2', b.x + 230, y1 - 2, b.z + 460 + i * 36, 280, 5, 12, false);
}
{ // freezer
  const p = new Part('freezer', FRONT), a = BOX.freezer_base, b = BOX.freezer, y1 = b.y + b.d;
  p.data('shell2', 'freezer_base'); p.data('shell', 'freezer'); p.box('cold', b.x, y1 - 2, b.z + b.h - 60, b.w, 5, 22, false);
  p.box('dark', 2625 - 72, y1 - 2, 990, 144, 5, 92, false); p.data('metal', 'freezer_tray');
  for (let i = 0; i < 6; i++) p.box('dark', a.x + 60, a.y + a.d - 2, 90 + i * 34, a.w - 120, 4, 10, false);
}
{ // pipetting robot: window, deck with carriers, pipetting head
  const p = new Part('starlet', BACK), b = BOX.starlet, x1 = b.x + b.w, y1 = b.y + b.d, deck = b.z + 178.5;
  p.data('rack', 'starlet_table'); boxes.filter(e => e.id.startsWith('starlet_leg')).forEach(e => p.data('rack', e.id));
  p.box('shell', b.x, b.y, b.z, b.w, b.d, 178.5); p.box('shell', b.x, b.y, 1560, b.w, b.d, b.z + b.h - 1560); p.box('shell2', b.x, y1 - 30, deck, b.w, 30, 1560 - deck);
  for (const x of [b.x, x1 - 24]) { p.box('shell', x, b.y, deck, 24, 40, 1560 - deck); if (x > b.x) p.box('glass', x + 10, b.y + 40, deck, 4, b.d - 70, 1560 - deck, false); }
  p.box('glass', b.x + 24, b.y + 4, deck, b.w - 48, 6, 1560 - deck); p.box('dark', b.x + 30, b.y + 40, deck, b.w - 60, b.d - 80, 6, false);
  ['tip', 'tip', 'shell', 'shell2', 'shell', 'metal'].forEach((k, i) => { const x = b.x + 70 + i * 168; p.box('metal', x, b.y + 70, deck + 6, 140, 560, 14, false); for (let n = 0; n < 5; n++) if (!(isMain && i === 2 && n === 1)) p.box(k, x + 6, b.y + 80 + n * 110, deck + 20, 128, 86, k === 'tip' ? 55 : 22, false); });
  p.box('shell2', b.x + 560, b.y + 60, 1420, 90, b.d - 110, 110); for (let n = 0; n < 8; n++) p.box('dark', b.x + 596, b.y + 200 + n * 26, 1235, 16, 14, 185, false);
  if (isMain) { p.spot(1316, 1692, 1021); for (const k of ['nest_in', 'nest_out']) p.data('metal', k); for (const k of ['spot_a_bracket', 'spot_b_bracket']) p.data('rack', k); }
  else { p.data('metal', 'starlet_nest'); p.data('rack', 'starlet_bracket'); }
}
const SWAP = {};
{ // the pipetting robot's own gripper: a hand that comes out of the open left side
  const p = new Part('swap', BACK); SWAP.hand = new T.Group(); p.g.add(SWAP.hand); const put = m => { SWAP.hand.add(m); return m; };
  put(p.box('arm', -20, -24, 90, 170, 48, 22)); put(p.box('shell2', -46, -60, 92, 92, 120, 18)); SWAP.post = put(p.box('metal', 118, -15, 0, 28, 30, 1));
  SWAP.jaws = [1, -1].map(k => [k, put(p.box('dark', -40, k > 0 ? 0 : -8, 4, 80, 8, 90, false))]);
}
{ // plate sealer, faces right
  const p = new Part('sealer', FRONT), b = BOX.sealer, x1 = b.x + b.w; p.box('shell', b.x, b.y, b.z, b.w, b.d, 215); p.box('shell2', b.x + 20, b.y + 12, b.z + 215, b.w - 150, b.d - 24, 20);
  p.cyl('tip', b.x + 177, b.y + b.d / 2, b.z + 202, 74, 78, true, 'y'); p.box('dark', x1 - 2, b.y + 28, b.z + 52, 4, b.d - 56, 62, false); p.box('dark', x1 - 2, b.y + 60, b.z + 140, 4, 110, 55, false); p.data('metal', 'sealer_tray');
}
if (isMain) {
  let p = new Part('readerRack', BACK); boxes.filter(b => b.id.startsWith('rackC')).forEach(b => p.data('rack', b.id));
  p = new Part('lowshelf', BACK); p.data('rack', 'under_shelf_low'); for (const k of ['tips', 'empty tubes']) for (const i of [1, 2, 3]) stock(p, k, `${k} ${i}`);
  p = new Part('supply', BACK); boxes.filter(b => b.id.startsWith('rackD')).forEach(b => p.data('rack', b.id)); extras.filter(b => b.id.startsWith('supply')).forEach(b => p.data('shell2', b.id));
  for (const n of ['loading spot 1', 'loading spot 2', 'filled tubes']) { const s = stations.find(q => q.station === n); p.spot(...s.plate_centre, s.seat_height); }
  p = new Part('corner', BACK); boxes.filter(b => b.id.startsWith('rackE')).forEach(b => p.data('rack', b.id));
  for (const id of ['computer0', 'computer1']) { const b = p.data('dark', id), q = extras.find(e => e.id === id); p.box('accent', q.x + 30, q.y - 2, q.z + q.h - 50, 40, 4, 8, false); }
  { const q = extras.find(e => e.id === 'controls'); p.data('shell2', 'controls'); for (let i = 0; i < 6; i++) p.box(i % 2 ? 'accent' : 'dark', q.x + 40 + i * 60, q.y - 2, q.z + 55, 30, 4, 18, false); }
} else {
  let p = new Part('shelves', BACK); boxes.filter(b => b.id.startsWith('rackC')).forEach(b => p.data('rack', b.id));
  for (const k of ['empty tubes', 'tips', 'plates', 'filled tubes']) for (const i of [1, 2, 3]) stock(p, k, `${k} ${i}`);
  p = new Part('supply', BACK); boxes.filter(b => b.id.startsWith('rackD')).forEach(b => p.data('rack', b.id)); extras.filter(b => b.id.startsWith('supply')).forEach(b => p.data('shell2', b.id));   // a person loads it, the boxes are examples
}
{ // buffer shelf and the three turning places
  let p = new Part('buffer', BACK); p.data('rack', 'under_shelf'); for (const i of [1, 2]) stock(p, 'plates', `buffer ${i}`);
  for (const [id, side, at] of [['turnL', FRONT, 'left'], ['turnM', BACK, 'middle'], ['turnR', BACK, 'right']]) { p = new Part(id, side); if (id === 'turnR') { p.data('metal', 'turning_nest_right'); p.data('rack', 'turning_bar'); } const s = stations.find(q => q.station === `turning place, ${at}`); p.spot(...s.plate_centre, s.seat_height); }
}
{ // waste bin, open at the top
  const p = new Part('bin', FRONT), b = BOX.waste_bin, t = 8; p.box('dark', b.x, b.y, b.z, b.w, b.d, t);
  p.box('shell2', b.x, b.y, b.z, t, b.d, b.h); p.box('shell2', b.x + b.w - t, b.y, b.z, t, b.d, b.h); p.box('shell2', b.x, b.y, b.z, b.w, t, b.h); p.box('shell2', b.x, b.y + b.d - t, b.z, b.w, t, b.h);
}
{ // plate stacker with four stacks
  const p = new Part('benchcel', MID), b = BOX.benchcel; p.data('rack', 'benchcel_table'); extras.filter(e => e.id.startsWith('benchcel_leg')).forEach(e => p.data('rack', e.id));
  p.box('shell', b.x, b.y, b.z, b.w, b.d, 130); p.box('dark', b.x + 20, b.y + 30, b.z + 130, b.w - 40, b.d - 60, 50); p.box('shell2', b.x, b.y, b.z + 180, b.w, b.d, 24);
  const w = b.w / 4, z0 = b.z + 204, top = b.z + b.h;
  for (let i = 0; i < 4; i++) {
    const x = b.x + i * w + (w - 150) / 2, y = b.y + (b.d - 110) / 2;
    for (const [px, py] of [[x, y], [x + 138, y], [x, y + 98], [x + 138, y + 98]]) p.box('metal', px, py, z0, 12, 12, top - z0 - 12, false);
    p.box('metal', x, y, top - 12, 150, 110, 12); const n = [26, 18, 30, 9][i]; for (let k = 0; k < n; k++) p.box(k % 2 ? 'shell' : 'shell2', x + 11, y + 12, z0 + k * 22, 128, 86, 19, false);
  }
  p.data('metal', 'benchcel_nest'); p.data('rack', 'benchcel_bracket');
}
{ let p = new Part('rescue', FRONT); p.spot(700, 620, 300);
  p = new Part('chiller', FRONT); const c = BOX.chiller, cy = c.y + c.d - 2; p.data('rack', 'chiller_base'); p.data('shell2', 'chiller'); for (let i = 0; i < 7; i++) p.box('dark', c.x + 30, cy, c.z + 90 + i * 34, c.w - 60, 4, 12, false); p.box('cold', c.x, cy, c.z + c.h - 60, c.w, 4, 18, false);
  p = new Part('cabinet', BACK); const k = BOX.power_cabinet; p.data('shell2', 'power_cabinet'); p.box('dark', k.x + 330, k.y - 4, 950, 16, 6, 160, false); p.box('dark', k.x + 60, k.y - 3, 1500, 180, 5, 120, false);
}

/* arm on its rail */
const RIG = {};
{
  const p = new Part('arm', MID), G = DATA.outline; p.data('metal', 'rail'); p.box('dark', rail.x0 + 40, rail.y - 30, 105, 2300, 60, 3, false);
  const node = (parent, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); parent.add(g); return g; };
  const put = (parent, me) => { parent.add(me); return me; };
  RIG.car = node(p.g);
  put(RIG.car, p.box('dark', -101 - 117, -117, 108, 234, 234, 18)); put(RIG.car, p.box('metal', -201, -117.5, 126, 201, 235, 10));
  put(RIG.car, p.add(extrude(G.col, 1429 - 12), 'column', 0, 0, 136)); put(RIG.car, p.add(extrude(G.col, 12), 'arm', 0, 0, 1553));
  put(RIG.car, p.box('accent', -68, -7, 200, 2, 14, 1280, false));
  RIG.lift = node(RIG.car); put(RIG.lift, p.box('shell2', -80, -49, 146, 60, 98, 60)); put(RIG.lift, p.cyl('arm', 0, 0, 142, 58, 70)); put(RIG.lift, p.cyl('accent', 0, 0, 200, 58.6, 6, false));
  const capsule = (len, r1, r2) => { const a = []; for (let i = 0; i <= 16; i++) { const t = Math.PI / 2 + Math.PI * i / 16; a.push([r1 * Math.cos(t), r1 * Math.sin(t)]); } for (let i = 0; i <= 16; i++) { const t = -Math.PI / 2 + Math.PI * i / 16; a.push([len + r2 * Math.cos(t), r2 * Math.sin(t)]); } return a; };
  RIG.j2 = node(RIG.lift); put(RIG.j2, p.add(extrude(capsule(arm.L1, 57, 57), 56), 'arm', 0, 0, 86));
  RIG.j3 = node(RIG.j2, arm.L1); put(RIG.j3, p.add(extrude(G.link2, 38), 'shell2', 0, 0, 46.5));
  RIG.j4 = node(RIG.j3, arm.L2); put(RIG.j4, p.add(extrude(G.body, 56), 'arm', 0, 0, -11)); put(RIG.j4, p.cyl('dark', 0, 0, 45, 26, 2, false));
  RIG.jaws = [1, -1].map(s => { const j = node(RIG.j4); put(j, p.box('metal', 57, s > 0 ? -32 : 0, -8, 22, 32, 30, false)); put(j, p.box('dark', 59, s > 0 ? 0 : -11, -14, 120, 11, 27)); return [s, j]; });
  RIG.tcp = node(RIG.j4, arm.tool);
}
const CARRY = new Part('carry', MID), plateMesh = new T.Group(), LOAD = {}; plateMesh.visible = false;   // what the arm carries now, always in the strong plate colour
for (const k of ['plate', 'tips', 'plates', 'empty tubes', 'filled tubes', 'supply']) { LOAD[k] = item(CARRY, k); if (k !== 'plate') LOAD[k].children[0].material = CARRY.mat('plate'); plateMesh.add(LOAD[k]); }
world.add(plateMesh);

/* the live mode (live.js) puts its own functions here; in the tour this stays empty */
const hooks = {};
const sim = { steps: [], i: 0, t: 0, playing: false, speed: 1, done: false, job: [], turns: [], hold: 0 };
/* current state of the arm and the plate */
const HOMEZ = 1000 + GRIP_ABOVE_SEAT;
const pose = { s: 2400, z: HOMEZ, ...HOME, jaw: 95, door: 0, held: false, plate: null, drop: 0, load: 'plate', caps: true, sw: null };
const SWAP_REST = { x: 330, y: 1658, z: 1300, jaw: 1, hold: false }; pose.sw = { ...SWAP_REST };
function applyPose() {
  RIG.car.position.set(pose.s, rail.y, 0); RIG.lift.position.z = pose.z; RIG.j2.rotation.z = pose.j2; RIG.j3.rotation.z = pose.j3; RIG.j4.rotation.z = pose.yaw - pose.j2 - pose.j3;
  for (const [s, j] of RIG.jaws) j.position.y = s * pose.jaw / 2;
  spinDoor.rotation.z = pose.door * 62 * RAD;
  const up = -GRIP_ABOVE_SEAT; for (const k in LOAD) LOAD[k].visible = k === pose.load; for (const k of ['empty tubes', 'filled tubes']) LOAD[k].userData.caps.visible = pose.caps;
  { const w = pose.sw; SWAP.hand.position.set(SWAP_X + w.x, w.y, w.z); SWAP.post.scale.z = 1510 - w.z - 100; SWAP.post.position.z = 100 + SWAP.post.scale.z / 2; for (const [k, j] of SWAP.jaws) j.position.y = k * (PLATE.w / 2 + 4 + w.jaw * 9); }
  for (const k in STOCK) STOCK[k].visible = !sim.job.includes(k);
  if (pose.plate) {
    plateMesh.visible = true;
    if (pose.sw.hold) { plateMesh.position.set(SWAP_X + pose.sw.x, pose.sw.y, pose.sw.z); plateMesh.rotation.z = Math.PI; }
    else if (pose.held) { const c = fk(pose); plateMesh.position.set(c[0], c[1], c[2] + up); plateMesh.rotation.z = pose.yaw + (pose.plate.grip === 'short sides' ? Math.PI / 2 : 0); }
    else { const o = pose.plate.at; plateMesh.position.set(...o.station.plate_centre, o.z + up - pose.drop); plateMesh.rotation.z = plateYaw(o); }
  } else plateMesh.visible = false;
  invalidate();
}

/* selection box, size box, reach, ruler */
const helper = new T.Group(); world.add(helper);
const segLine = (pts, m) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pts.flat(), 3)); const l = new T.LineSegments(g, m); l.raycast = () => {}; return l; };
const selM = lineMaterial('accent'), selFill = new T.MeshBasicMaterial({ transparent: true, opacity: .13, depthWrite: false }), reachLine = lineMaterial('accent', .75, { depthTest: false }), reachFill = new T.MeshBasicMaterial({ transparent: true, opacity: .14, depthWrite: false, side: T.DoubleSide });
const partBox = id => { const b = new T.Box3(), inv = world.matrixWorld.clone().invert(), t = new T.Box3(); world.updateMatrixWorld(true); PARTS[id].g.traverse(o => { if (o.isMesh) { o.geometry.computeBoundingBox(); t.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld).applyMatrix4(inv); b.union(t); } }); return b; };
/* the box that carries the published size, without table, tray or stand */
const rackIds = k => boxes.filter(b => b.id.startsWith(k)).map(b => b.id), LOOSE = ['carry', 'swap'];      // loose parts: never see-through, never selected
const BODY = { reader: ['cytation5'], tecan: ['tecan'], spin: ['microspin'], capper: ['intellixcap'], cold: ['cytomat_cold'], warm: ['cytomat_warm'], freezer: ['freezer_base', 'freezer'], starlet: ['starlet'], sealer: ['sealer'], benchcel: ['benchcel'], turnR: ['turning_nest_right'], buffer: ['under_shelf'], chiller: ['chiller'], cabinet: ['power_cabinet'], arm: ['rail'],
  bin: ['waste_bin'], shelves: rackIds('rackC'), readerRack: rackIds('rackC'), lowshelf: ['under_shelf_low'], corner: rackIds('rackE'), supply: [...rackIds('rackD'), 'rackC_post1'], rackA: rackIds('rackA'), rackB: [...rackIds('rackB'), 'rackA_post1'], cytoRack: ['cyto_post0', 'cyto_post1', 'cyto_post2', 'cyto_post3', 'cytomat_shelf'] };
function bodyBox(id) {
  if (!BODY[id]) return partBox(id);
  const b = new T.Box3(); for (const k of BODY[id]) { const q = BOX[k]; b.expandByPoint(new T.Vector3(q.x, q.y, q.z)); b.expandByPoint(new T.Vector3(q.x + q.w, q.y + q.d, q.z + q.h)); } return b;
}
const FULL = {}; for (const id of Object.keys(PARTS)) if (!LOOSE.includes(id)) FULL[id] = id === 'arm' ? null : partBox(id);
const SOLIDBOX = {}; for (const id in FULL) if (id !== 'arm') SOLIDBOX[id] = bodyBox(id);
const boxNow = id => FULL[id] ?? partBox(id);
function boxLines(b, m, grow = 6) {
  const a = b.min.clone().subScalar(grow), c = b.max.clone().addScalar(grow), p = [[a.x, a.y], [c.x, a.y], [c.x, c.y], [a.x, c.y]], o = [];
  p.forEach((q, i) => { const r = p[(i + 1) % 4]; o.push([...q, a.z], [...r, a.z], [...q, c.z], [...r, c.z], [...q, a.z], [...q, c.z]); }); return segLine(o, m);
}
let selected = null, hovered = null;
const on = { labels: true, reach: false, ruler: false, xray: false, measure: false };
const selGroup = new T.Group(), hovGroup = new T.Group(), reachGroup = new T.Group(), rulerGroup = new T.Group(); helper.add(selGroup, hovGroup, reachGroup, rulerGroup);
const clear = g => { for (const c of [...g.children]) { if (c.isLine) c.geometry.dispose(); g.remove(c); } };
function drawSelection() {
  clear(selGroup); if (!selected) return;
  const b = selected === 'arm' ? bodyBox('arm') : boxNow(selected); selGroup.add(boxLines(b, selM, 8));
  const s = b.getSize(new T.Vector3()).addScalar(14), c = b.getCenter(new T.Vector3()), f = new T.Mesh(new T.BoxGeometry(s.x, s.y, s.z), selFill); f.position.copy(c); f.raycast = () => {}; selGroup.add(f);
}
function drawHover() { clear(hovGroup); const id = on.measure ? (hovered ?? selected) : null; if (id) hovGroup.add(boxLines(bodyBox(id), selM, 2)); }
{ // reach: the farthest plate centre is 734 mm from the shoulder (published); behind the shoulder the arm turns 93 degrees at most
  const R = 734, r = R - arm.L1, [a, b] = rail.shoulder_x, ex = a + arm.L1 * Math.cos(93 * RAD), ey = arm.L1 * Math.sin(93 * RAD), pts = [], end = Math.PI - Math.asin(-ey / r) ;
  for (let i = 0; i <= 40; i++) { const t = -Math.PI / 2 + Math.PI * i / 40; pts.push([b + R * Math.cos(t), rail.y + R * Math.sin(t)]); }
  const back = Math.PI + Math.asin(ey / r);                              // where the two rear curves meet on the rail line
  for (let i = 0; i <= 24; i++) { const t = 93 * RAD + (back - 93 * RAD) * i / 24; pts.push([ex + r * Math.cos(t), rail.y + ey + r * Math.sin(t)]); }
  for (let i = 24; i >= 0; i--) { const t = 93 * RAD + (back - 93 * RAD) * i / 24; pts.push([ex + r * Math.cos(t), rail.y - ey - r * Math.sin(t)]); }
  const s = new T.Shape(); pts.forEach((p, i) => i ? s.lineTo(...p) : s.moveTo(...p));
  const f = new T.Mesh(new T.ShapeGeometry(s), reachFill); f.position.z = 6; f.raycast = () => {}; reachGroup.add(f);
  for (const z of [8, 155, 1315]) { const o = []; pts.forEach((p, i) => o.push([...p, z], [...pts[(i + 1) % pts.length], z])); reachGroup.add(segLine(o, reachLine)); }
  const o = []; [0, 20, 40, 65].forEach(i => o.push([...pts[i], 155], [...pts[i], 1315])); reachGroup.add(segLine(o, reachLine)); reachGroup.visible = false;
}
const RULER = { x: -90, y: -40, step: 250, top: 2250 };
const rulerLine = lineMaterial('line'); rulerGroup.visible = false;
function drawRuler() {                              // it stands next to the selected machine, or at the corner of the room
  clear(rulerGroup); if (selected) { const b = selected === 'arm' ? bodyBox('arm') : boxNow(selected), side = PARTS[selected].side; RULER.x = selected === 'arm' ? rail.x0 - 60 : side === FRONT ? b.max.x + 40 : b.min.x - 40; RULER.y = side === FRONT ? b.max.y + 20 : b.min.y - 20; } else { RULER.x = -90; RULER.y = -40; }
  const d = selected && PARTS[selected].side === FRONT ? -1 : 1, o = [[RULER.x, RULER.y, 0], [RULER.x, RULER.y, RULER.top]]; for (let z = 0; z <= RULER.top; z += 50) o.push([RULER.x, RULER.y, z], [RULER.x + d * (z % 250 ? 22 : 50), RULER.y, z]); rulerGroup.add(segLine(o, rulerLine), levelGroup); drawLevels();
}
const levelGroup = new T.Group();
const heightsOf = m => m?.seat ? [m.seat] : m ? [...new Set(m.stations.map(s => stations.find(q => q.station === s)).map(s => s.seat_height))].sort((a, b) => a - b) : [];
function drawLevels() {
  clear(levelGroup); if (!on.ruler || !selected) return;
  const m = machine(selected); for (const n of m.seat ? [READER] : m.stations) { const s = m.seat ? OWN[READER].station : stations.find(q => q.station === n), [x, y] = s.plate_centre, z = s.seat_height; levelGroup.add(segLine([[RULER.x, RULER.y, z], [x, RULER.y, z], [x, RULER.y, z], [x, y, z]], selM)); }
}

/* ---------- camera ---------- */
const controls = renderer ? new T.OrbitControls(camera, canvas) : null;
if (controls) { controls.enableDamping = false; controls.maxPolarAngle = Math.PI / 2 - .02; controls.minDistance = .6; controls.maxDistance = 22; controls.zoomToCursor = true; controls.addEventListener('change', () => invalidate()); controls.addEventListener('start', () => { fly = null; pressView(null); }); }
let fly = null, hiddenSide = null;
const roomBox = () => new T.Box3(new T.Vector3(0, 0, 0), new T.Vector3(room.L, room.W, 2050));
function fit(box, az, el, pad = 1.08, target) {     // az, el: direction from the target to the camera, in degrees
  const dir = new T.Vector3(Math.sin(az * RAD) * Math.cos(el * RAD), Math.sin(el * RAD), Math.cos(az * RAD) * Math.cos(el * RAD)), c = target ?? box.getCenter(new T.Vector3()), t = toView(c.x, c.y, c.z);
  const f = dir.clone().negate(), r = new T.Vector3().crossVectors(f, new T.Vector3(0, 1, 0)); if (r.lengthSq() < 1e-6) r.set(1, 0, 0); r.normalize(); const u = new T.Vector3().crossVectors(r, f);
  const tv = Math.tan(camera.fov * RAD / 2) / pad, th = tv * camera.aspect; let d = 0;
  // two passes: centre the picture, then find the distance
  let sr = 0, su = 0; for (let pass = 0; pass < 4; pass++) {
    let L = -1e9, Rr = -1e9, U = -1e9, Dn = -1e9; const o = t.clone().addScaledVector(r, sr).addScaledVector(u, su);
    for (let i = 0; i < 8; i++) { const v = toView(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).sub(o), a = v.dot(r), b = v.dot(u), k = v.dot(f); L = Math.max(L, -a / th - k); Rr = Math.max(Rr, a / th - k); U = Math.max(U, b / tv - k); Dn = Math.max(Dn, -b / tv - k); }
    d = Math.max(L, Rr, U, Dn); sr += (Rr - L) * th / 2; su += (U - Dn) * tv / 2;
  }
  const o = t.addScaledVector(r, sr).addScaledVector(u, su); return { target: o, pos: o.clone().addScaledVector(dir, d) };
}
function goTo(v, slow = true) {
  if (!controls) return;
  if (!slow || reduced.matches) { camera.position.copy(v.pos); controls.target.copy(v.target); controls.update(); fly = null; invalidate(); return; }
  fly = { t: 0, a: camera.position.clone(), b: v.pos, c: controls.target.clone(), d: v.target }; invalidate();
}
const VIEWS = { reset: () => fit(roomBox(), 20, 46), top: () => fit(roomBox(), 0, 89.9, 1.12), front: () => fit(new T.Box3(new T.Vector3(100, 0, 0), new T.Vector3(3080, 870, 2050)), 180, 10, 1.1), back: () => fit(new T.Box3(new T.Vector3(0, 1318, 0), new T.Vector3(room.L - 60, room.W, 2050)), 0, 10, 1.1) };
VIEWS.run = () => fit(new T.Box3(new T.Vector3(150, 60, 0), new T.Vector3(3560, 2200, 1500)), 14, 58, 1.02);      // closer, from higher up, while the arm works
let view = 'reset';
function pressView(v) { view = v; $$('[data-view]').forEach(b => b.setAttribute('aria-pressed', b.dataset.view === v)); }
function hideSide(side) { hiddenSide = side; for (const p of Object.values(PARTS)) p.g.visible = !(side && (p.side === side || (side === FRONT && p.id === 'benchcel' && false))); $('#hidden-note').hidden = !side; if (side) $('#hidden-note').textContent = side === FRONT ? 'Front wall machines are hidden in this view.' : 'Back wall machines are hidden in this view.'; }
function setView(v, slow = true) { hideSide(v === 'front' ? BACK : v === 'back' ? FRONT : null); goTo(VIEWS[v](), slow); pressView(v); }
function viewMachine(id) {
  const b = boxNow(id).clone(); if (id === 'arm') { b.min.set(rail.x0, 900, 0); b.max.set(2800, 1300, 1565); }
  const c = b.getCenter(new T.Vector3()), side = PARTS[id].side, az = side === FRONT ? 160 : side === BACK ? (c.x > 2500 ? -28 : 22) : 24;
  b.expandByVector(new T.Vector3(180, 180, 120)); return fit(b, az, 30, id === 'arm' ? 1.1 : 1.35);
}

/* ---------- labels ---------- */
const labelBox = $('#labels'), leader = $('#leaders'), LABELS = [];
function makeLabel(id, text, at, cls = '') { const e = document.createElement('div'); e.className = 'label ' + cls; e.textContent = text; labelBox.append(e); const ln = document.createElementNS('http://www.w3.org/2000/svg', 'line'), dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); dot.setAttribute('r', 2.5); leader.append(ln, dot); const l = { id, e, ln, dot, at, w: 0, h: 0, off: null, machine: !!machine(id) }; if (l.machine) listen(e, 'click', () => select(id, true)); LABELS.push(l); return l; }
for (const m of MACHINES) {
  const side = PARTS[m.id].side;
  makeLabel(m.id, m.name, () => { if (m.id === 'arm') return new T.Vector3(pose.s - 130, rail.y, 1565); const b = FULL[m.id], c = b.getCenter(new T.Vector3()); if (['cold', 'spin', 'capper', 'bin', 'chiller', 'warm', 'buffer', 'lowshelf'].includes(m.id)) return new T.Vector3(c.x, side === FRONT ? b.max.y - 150 : b.min.y, bodyBox(m.id).max.z - 40); return new T.Vector3(c.x, c.y, b.max.z); });
}
makeLabel('door', 'Door', () => new T.Vector3(room.L, room.W / 2, 1050), 'plain');
const rulerLabels = []; for (let z = 0; z <= 2000; z += 500) rulerLabels.push([z, makeLabel('r' + z, z ? z + ' mm' : '0', () => new T.Vector3(RULER.x, RULER.y, z), 'tick')]);
const levelLabel = [0, 1, 2, 3].map(i => makeLabel('lv' + i, '', () => new T.Vector3(RULER.x, RULER.y, heightsOf(machine(selected))[i] ?? 0), 'tick level'));
function measureLabels() { for (const l of LABELS) { const d = l.e.style.display; l.e.style.display = ''; l.w = l.e.offsetWidth; l.h = l.e.offsetHeight; l.e.style.display = d; } }
const OFFSETS = []; for (const r of [24, 44, 66, 90, 116, 144, 176, 210]) for (const a of [90, 65, 115, 40, 140, 15, 165, -90, -60, -120, -20, 200]) OFFSETS.push([Math.cos(a * RAD) * r * 1.35, -Math.sin(a * RAD) * r, r]);
const v3 = new T.Vector3(), SOLID = ['warm', 'cold', 'freezer', 'starlet', 'cabinet', 'reader', 'tecan', 'capper', 'spin', 'sealer'], cam3 = new T.Vector3(), seeRay = new T.Ray(), seeHit = new T.Vector3();
/* true when a solid machine hides the whole thing: then its label would point at the wrong machine */
function covered(id) {
  if (!FULL[id]) return false; const b = FULL[id], c = b.getCenter(new T.Vector3()), s = b.getSize(new T.Vector3()).multiplyScalar(.36);
  for (let i = machine(id)?.group === 'Machines' || ['shelves', 'supply', 'corner'].includes(id) ? 0 : 8; i < 9; i++) {      // a small place counts as hidden when its middle is hidden
    const g = i < 8 ? new T.Vector3(c.x + (i & 1 ? s.x : -s.x), c.y + (i & 2 ? s.y : -s.y), c.z + (i & 4 ? s.z : -s.z)) : c, d = g.distanceTo(cam3); seeRay.origin.copy(cam3); seeRay.direction.copy(g).sub(cam3).normalize();
    if (!SOLID.some(k => k !== id && PARTS[k].fade > .5 && PARTS[k].g.visible && !SOLIDBOX[k].containsPoint(cam3) && seeRay.intersectBox(SOLIDBOX[k], seeHit) && seeHit.distanceTo(cam3) < d - 5)) return false;
  } return true;
}
function layoutLabels() {
  const W = stage.clientWidth, H = stage.clientHeight, placed = [], small = W < 700, sel = selected;
  const note = $('#hidden-note'); if (!note.hidden) placed.push([note.offsetLeft - 4, note.offsetTop - 4, note.offsetWidth + 8, note.offsetHeight + 8]);
  const active = sim.steps.length ? [...sim.job.map(s => PLACES.find(p => p[0] === s)[2]), 'arm', ...sim.turns] : [];
  const show = l => {
    if (l.show) return l.show();
    if (l.id[0] === 'r' && l.e.classList.contains('tick')) return on.ruler && !(sel && heightsOf(machine(sel)).some(h => Math.abs(h - l.id.slice(1)) < 90));
    if (l.id.startsWith('lv')) return on.ruler && selected && heightsOf(machine(selected))[+l.id[2]] !== undefined;
    if (l.id === sel || active.includes(l.id)) return PARTS[l.id].g.visible;
    if (!on.labels || (sim.steps.length && !sim.done && !sel)) return false; if (l.id === 'door') return !small && hiddenSide === null;
    if (hiddenSide && !PARTS[l.id].g.visible) return false; if (small && !sel && hooks.quiet?.(l.id)) return false; if (small && !sel && ['rescue', 'bin', 'chiller', 'cabinet', 'turnL', 'turnM', 'turnR', 'buffer', 'supply', 'shelves', 'lowshelf', 'corner'].includes(l.id)) return false; return !(sel && !on.xray && PARTS[l.id].aim < .5) && !covered(l.id);
  };
  cam3.copy(camera.position).applyMatrix4(world.matrixWorld.clone().invert());
  const list = LABELS.map(l => { const o = { l, ok: show(l) }; if (o.ok) { const p = l.at(); toViewIn(p); v3.project(camera); o.x = (v3.x + 1) / 2 * W; o.y = (1 - v3.y) / 2 * H; o.d = v3.z; o.ok = v3.z < 1 && o.x > -20 && o.x < W + 20 && o.y > -20 && o.y < H + 20; } return o; });
  const rank = o => o.l.id === sel ? 0 : active.includes(o.l.id) ? 1 : o.l.id.startsWith('lv') ? 2 : o.l.e.classList.contains('tick') ? 3 : 4 + o.d;
  const free = (x, y, w, h) => x >= 4 && y >= 4 && x + w <= W - 4 && y + h <= H - 4 && !placed.some(p => x < p[0] + p[2] + 4 && p[0] < x + w + 4 && y < p[1] + p[3] + 3 && p[1] < y + h + 3);
  for (const o of list.filter(o => o.ok).sort((a, b) => rank(a) - rank(b))) {
    const { l } = o, tick = l.e.classList.contains('tick'); let best = null;
    if (tick) { const x = o.x - l.w - 8, y = o.y - l.h / 2; if (free(x, y, l.w, l.h)) best = [x, y]; else if (free(o.x + 10, y, l.w, l.h)) best = [o.x + 10, y]; }
    else {
      const tryOff = q => { const x = o.x + q[0] - l.w / 2, y = o.y + q[1] - l.h / 2; if (o.x > x - 3 && o.x < x + l.w + 3 && o.y > y - 3 && o.y < y + l.h + 3) return null; return free(x, y, l.w, l.h) ? [x, y] : null; };
      if (l.off) best = tryOff(l.off); if (!best) for (const q of OFFSETS) { if (small && q[2] > 150 && l.id !== sel) break; best = tryOff(q); if (best) { l.off = q; break; } }
      if (!best && l.id === sel) best = [Math.min(Math.max(4, o.x - l.w / 2), W - l.w - 4), Math.min(Math.max(4, o.y - 40), H - l.h - 4)];
    }
    if (!best) { o.ok = false; l.off = null; continue; }
    placed.push([best[0], best[1], l.w, l.h]); l.e.style.transform = `translate(${best[0].toFixed(1)}px,${best[1].toFixed(1)}px)`;
    if (!tick) { const cx = Math.min(Math.max(o.x, best[0] + 6), best[0] + l.w - 6), cy = o.y > best[1] + l.h ? best[1] + l.h : o.y < best[1] ? best[1] : best[1] + l.h / 2; for (const [k, v] of [['x1', cx], ['y1', cy], ['x2', o.x], ['y2', o.y]]) l.ln.setAttribute(k, v.toFixed(1)); l.dot.setAttribute('cx', o.x.toFixed(1)); l.dot.setAttribute('cy', o.y.toFixed(1)); }
  }
  for (const o of list) { const s = o.ok ? '' : 'none', tick = o.l.e.classList.contains('tick'); if (o.l.e.style.display !== s) o.l.e.style.display = s; o.l.ln.style.display = o.l.dot.style.display = o.ok && !tick ? '' : 'none'; o.l.e.classList.toggle('sel', o.l.id === sel); }
}
function toViewIn(p) { v3.copy(p).applyMatrix4(world.matrixWorld); }

/* ---------- see-through machines when they stand in front of the interesting one ---------- */
const armBoxes = () => { const v = (x, y, z) => new T.Vector3(x, y, z), s = pose.s; return [new T.Box3(v(s - 197, rail.y - 96, 126), v(s - 62, rail.y + 96, 1565)), new T.Box3(v(s - 80, rail.y - 240, pose.z - 20), v(s + 330, rail.y + 90, pose.z + 214))]; };   // column and folded arm
function updateFade() {
  const cam = camera.position.clone().applyMatrix4(world.matrixWorld.clone().invert()), goals = [], keep = new Set();
  if (selected) { const c = boxNow(selected).getCenter(new T.Vector3()), s = boxNow(selected).getSize(new T.Vector3()).multiplyScalar(.46); goals.push(c); for (let i = 0; i < 8; i++) goals.push(new T.Vector3(c.x + (i & 1 ? s.x : -s.x), c.y + (i & 2 ? s.y : -s.y), c.z + (i & 4 ? s.z : -s.z))); keep.add(selected); }
  if ((sim.steps.length && !sim.done) || hooks.working?.()) { const c = fk(pose); goals.length = 0; keep.clear(); if (sim.steps[sim.i]?.swap) goals.push(new T.Vector3(SWAP_X + pose.sw.x, pose.sw.y, pose.sw.z + 20)); else goals.push(new T.Vector3(...c), new T.Vector3(pose.s, rail.y, pose.z + 120)); }
  const B = SOLIDBOX, ray = new T.Ray(), hit = new T.Vector3(); let busy = false;
  for (const p of Object.values(PARTS)) {
    if (LOOSE.includes(p.id)) continue; let aim = on.xray && p.id !== 'arm' ? .16 : 1;
    if (p.id !== 'arm' && !keep.has(p.id) && B[p.id].distanceToPoint(cam) < 350) aim = Math.min(aim, .14); else if (p.id === 'arm' && selected && selected !== 'arm' && !(sim.steps.length && !sim.done)) { for (const g of goals) for (const b of armBoxes()) { ray.origin.copy(cam); ray.direction.copy(g).sub(cam).normalize(); if (ray.intersectBox(b, hit) && hit.distanceTo(cam) < g.distanceTo(cam) - 5) aim = .14; } } else if (p.id !== 'arm' && !keep.has(p.id)) for (const g of goals) { ray.origin.copy(cam); ray.direction.copy(g).sub(cam).normalize(); if (!B[p.id].containsPoint(g) && ray.intersectBox(B[p.id], hit) && hit.distanceTo(cam) < g.distanceTo(cam) - 5) { aim = Math.min(aim, .14); break; } }
    if (p.id === 'starlet' && sim.steps[sim.i]?.swap && !sim.done) aim = .14;      // look inside while its own gripper works
    if (p.aim !== aim) p.aim = aim;
    if (Math.abs(p.fade - aim) > .001) { const n = reduced.matches ? aim : p.fade + Math.sign(aim - p.fade) * Math.min(.09, Math.abs(aim - p.fade)); p.setFade(n); busy = true; }
  }
  return busy;
}

/* ---------- moving a plate ---------- */
const JAW = { 'long sides': [96, 85.48], 'short sides': [134, 127.76] };
const NOUN = { plate: 'plate', plates: 'plate', tips: 'tip box', 'empty tubes': 'tube rack', 'filled tubes': 'tube rack', supply: 'supply box' };
const loadOf = st => st.startsWith('buffer') ? 'plates' : st.startsWith('loading') ? 'supply' : ['plates', 'tips', 'empty tubes', 'filled tubes'].find(k => st === k || st.startsWith(k + ' ')) ?? 'plate';
const the = st => place(st)[3] ?? 'the ' + lower(placeName(st));
const travelTime = (a, b) => Math.abs(a.path.s - b.path.s) / 520 + Math.abs(a.z - b.z) / 380;
/* adds the plate spots of the pipetting robot. Main version: into the robot over spot A, out of it over spot B.
   Second version: every trip to or from the picture reader passes the one plate spot */
const SPOTS = [SPOT_A, SPOT_B], HOUSE = isMain ? DECK : NEST;
function withSpots(stops) {
  const out = []; stops.forEach(st => {
    const p = out.at(-1);
    if (isMain) { if (st === DECK && p && !SPOTS.includes(p)) out.push(SPOT_A); if (p === DECK && !SPOTS.includes(st)) out.push(SPOT_B); if (SPOTS.includes(st) && SPOTS.includes(p)) out.push(DECK); }
    else { if (st === READER && p && p !== NEST) out.push(NEST); if (p === READER && st !== NEST) out.push(NEST); }
    out.push(st);
  }); return out;
}
const TURNS = OPTIONS.filter(o => o.name.startsWith('turning'));
function legs(stops) {
  const all = withSpots(stops), out = []; let at = null; for (let i = 0; i < all.length - 1; i++) {
    const [a, b] = [all[i], all[i + 1]]; if (OWN[a] && OWN[b]) { out.push({ a, b, swap: true }); continue; }
    let best = null; const keep = (time, leg) => { if (!best || time < best.time - 1e-9) best = { time, a, b, ...leg }; }, B = optionsFor(b), put = out.at(-1)?.to;
    for (const from of optionsFor(a).filter(o => !put || Math.abs(Math.sin(plateYaw(o) - plateYaw(put))) < .01)) {   // a plate lies as it was put down
      // the shortest trip over all checked rail positions, and over the three turning places
      const t0 = at === null ? 0 : Math.abs(at - from.path.s) / 520;
      for (const to of B) if (to.grip === from.grip) keep(t0 + travelTime(from, to), { from, to });
      for (const o1 of TURNS) if (o1.grip === from.grip) { const t1 = t0 + .01 + travelTime(from, o1); for (const o2 of TURNS) if (o2.name === o1.name && o2.grip !== o1.grip) { const t2 = t1 + travelTime(o1, o2); for (const to of B) if (to.grip === o2.grip && !B.some(q => q.grip === from.grip)) keep(t2 + travelTime(o2, to), { from, to, turn: { o1, o2 } }); } }
    } out.push(best); at = best.to.path.s;
  } return out;
}
function plan(stops) {
  const thing = NOUN[loadOf(stops[0])]; let load = loadOf(stops[0]), caps = true;
  const steps = []; let at = { s: pose.s, z: pose.z, jaw: pose.jaw };
  const add = (text, dur, run, end) => steps.push({ text, dur, run, end });
  const lerp = (a, b, t) => a + (b - a) * t;
  function visit(o, take) {
    if (!OPTIONS.includes(o) || !o.station.full_path_at_shoulder_x.includes(o.path.s)) throw new Error('No checked path');
    const n = the(o.name), [px, py] = o.station.plate_centre, [dx, dy] = o.dir, way = o.path.way.map(w => w.map(v => v * RAD)), last = way[way.length - 1], s = o.path.s, z = o.z, [open, shut] = JAW[o.grip];
    const len = [0]; for (let i = 1; i < way.length; i++) len.push(len[i - 1] + Math.max(...way[i].map((v, k) => Math.abs(v - way[i - 1][k]))));
    const turn = t => { const d = t * len[len.length - 1]; let i = 1; while (i < way.length - 1 && d > len[i]) i++; const f = (d - len[i - 1]) / (len[i] - len[i - 1]); [pose.j2, pose.j3, pose.yaw] = way[i].map((v, k) => lerp(way[i - 1][k], v, f)); };
    const straight = off => { const q = ik(px - (arm.tool + off) * dx - s, py - (arm.tool + off) * dy - rail.y, o.path.side); if (!q) throw new Error('Out of reach'); [pose.j2, pose.j3] = q; pose.yaw = last[2]; };
    const s0 = at.s, z0 = at.z, j0 = at.jaw, turnTime = Math.max(.9, len[len.length - 1] / RAD / 75);
    if (Math.abs(s - s0) > 1) add(`The folded arm rides along the rail to ${n}`, Math.max(.7, Math.abs(s - s0) / 520), t => { pose.s = lerp(s0, s, t); });
    if (Math.abs(z - z0) > 1) add(`${z > z0 ? 'Lifts' : 'Lowers'} the ${take ? 'gripper' : thing} to ${o.station.seat_height} mm, the hand-over height of ${n}`, Math.max(.6, Math.abs(z - z0) / 380), t => { pose.z = lerp(z0, z, t); });
    if (o.name === 'MicroSpin') add('The centrifuge opens its door', .7, t => { pose.door = t; });
    add(`Turns to ${n}`, turnTime, t => { turn(t); if (take) pose.jaw = lerp(j0, open, Math.min(1, t * 2)); });
    add(take ? `Goes straight in, ${OUT} mm` : o.name === BIN ? `Holds the ${thing} above the bin, ${OUT} mm straight in` : `Brings the ${thing} straight in, ${OUT} mm`, 1.5, t => straight(OUT * (1 - t)), { option: o, in: true });
    if (take) add(`Grips the ${thing} by its ${o.grip}`, .6, t => { pose.jaw = lerp(open, shut, t); if (t >= 1) { pose.held = true; pose.plate = { grip: o.grip, at: o }; } }, { option: o, grip: true });
    else add(o.name === BIN ? `Opens the gripper. The ${thing} falls into the bin` : `Puts the ${thing} down and opens the gripper`, .6, t => { if (t > 0 && pose.held) { pose.held = false; pose.plate = { grip: o.grip, at: o }; } pose.jaw = lerp(shut, open, t); if (o.name === BIN) pose.drop = (o.station.seat_height - 12) * t * t; }, { option: o, place: true });
    add(take ? `Moves straight out with the ${thing}` : 'Moves straight out, empty', 1.3, t => straight(OUT * t));
    add('Folds the arm', turnTime, t => turn(1 - t));
    if (o.name === 'MicroSpin') add('The centrifuge closes its door', .7, t => { pose.door = 1 - t; });
    at = { s, z, jaw: take ? shut : open };
  }
  /* the pipetting robot's own gripper carries the plate between two of its places */
  function swap(a, b) {
    const A = OWN[a], B = OWN[b], [xa, ya] = A.station.plate_centre, [xb, yb] = B.station.plate_centre, za = A.station.seat_height, zb = B.station.seat_height, up = SWAP_REST.z, out = SWAP_REST.x, y0 = SWAP_REST.y;
    const keys = [[0, out, y0, up, 1], [.06, out, ya, up, 1], [.15, xa - SWAP_X, ya, up, 1], [.26, xa - SWAP_X, ya, za, 1], [.31, xa - SWAP_X, ya, za, 0], [.44, xa - SWAP_X, ya, up, 0], [.62, xb - SWAP_X, yb, up, 0], [.75, xb - SWAP_X, yb, zb, 0], [.8, xb - SWAP_X, yb, zb, 1], [.89, xb - SWAP_X, yb, up, 1], [.95, out, yb, up, 1], [1, out, y0, up, 1]];
    const spot = k => k === SPOT_A ? 'spot A' : 'spot B', own = 'with its own gripper';
    const text = isMain ? (b === DECK ? `The pipetting robot takes the ${thing} from ${spot(a)} to its deck ${own}` : `The pipetting robot puts the ${thing} from its deck on ${spot(b)} ${own}`) : b === READER ? `The pipetting robot puts the ${thing} into the picture reader ${own}` : `The pipetting robot takes the ${thing} out of the picture reader ${own}`;
    steps.push({ text, dur: 6, linear: true, swap: true, run: t => {
      let i = 1; while (i < keys.length - 1 && t > keys[i][0]) i++; const p = keys[i - 1], q = keys[i], f = ease((t - p[0]) / (q[0] - p[0])), [, x, y, z, jaw] = p.map((v, k) => lerp(v, q[k], f));
      const hold = t >= .31 && t < .8; pose.sw = { x, y, z, jaw, hold }; pose.held = false; pose.plate = { grip: 'short sides', at: t < .5 ? A : B };
    } });
  }
  const all = legs(stops); all.forEach((l, i) => {
    if (i > 0 && l.a === 'MicroSpin') add('The centrifuge spins. We skip the waiting time here', 1.6, () => {});
    if (i > 0 && l.a === CAPPER && load.endsWith('tubes')) { const to = !caps; caps = to; add(to ? 'The capper screws the 96 caps on again. We skip the waiting time here' : 'The capper takes off the 96 caps. We skip the waiting time here', 1.6, t => { pose.caps = t > .5 ? to : !to; }); }
    if (i > 0 && l.a === HOUSE && load === 'empty tubes' && !caps) { load = 'filled tubes'; add('The pipetting robot fills the tubes. We skip the waiting time here', 1.6, t => { pose.load = t > .5 ? 'filled tubes' : 'empty tubes'; }); }
    else if (isMain && i > 0 && l.a === DECK) add(`The pipetting robot works with the ${thing}. We skip the waiting time here`, 1.6, () => {});
    if (i > 0 && (l.a === READER || l.a === TECAN)) add('The reader measures the plate. We skip the waiting time here', 1.6, () => {});
    if (l.swap) swap(l.a, l.b);
    else { visit(l.from, true); if (l.turn) { visit(l.turn.o1, false); visit(l.turn.o2, true); } visit(l.to, false); }
  });
  return steps;
}
function gripLine(stops) {
  const a = stops[0], b = stops[1]; if (stops.length === 2 && a === b) return 'Choose two different places.';
  const all = legs(stops), th = NOUN[loadOf(a)], turns = all.filter(l => l.turn), o = [];
  if (turns.length) { const l = turns[0], names = [...new Set(turns.map(t => the(t.turn.o1.name)))]; o.push(`The ${th} goes through ${names.join(' and ')}: ${l.from.grip} at ${the(l.a)}, ${l.to.grip} at ${the(l.b)}.`); }
  else if (all.some(l => !l.swap)) o.push(`All places take the ${th} by its ${all.find(l => !l.swap).from.grip}. No turning is needed.`);
  if (all.some(l => l.swap)) o.push(`${isMain ? `The pipetting robot moves the ${th} between its plate spots and its deck with its own gripper.` : `The robot arm does not reach the picture reader, so the pipetting robot moves the ${th} with its own gripper.`} For that gripper we checked only the published reach, not a path.`);
  const high = stockBox(a)?.h, to = stops.find((q, i) => i && HIGHEST[q] < high);      // stored things have a known height
  if (to) o.push(`This ${th} is ${high} mm high. The ${lower(placeName(to))} takes ${HIGHEST[to]} mm at most, so in the real lab it does not fit.`);
  return o.join(' ');
}
const foldAll = () => Object.assign(pose, HOME, { door: 0, held: false, plate: null, jaw: 95, drop: 0, load: 'plate', caps: true, sw: { ...SWAP_REST } });
function start(stops) {
  foldAll();
  { const l = legs(stops); sim.job = withSpots(stops); sim.turns = [...new Set(l.filter(q => q.turn).map(q => PLACES.find(p => p[0] === q.turn.o1.name)[2]))]; pose.load = loadOf(stops[0]); const at = l[0].from ?? OWN[l[0].a]; pose.plate = { grip: at.grip, at }; }
  sim.steps = plan(stops); Object.assign(sim, { i: 0, t: 0, playing: true, done: false, hold: 0 }); applyPose(); showSim(); setView('run'); $('#side').scrollTop = 0;
}
function stop() { sim.steps = []; sim.playing = false; sim.done = false; sim.job = []; sim.turns = []; foldAll(); applyPose(); showSim('Stopped. The arm is folded again. Nothing is in the gripper.'); }
const ease = t => t * t * (3 - 2 * t);
function tick(dt) {
  if (!sim.playing || !sim.steps.length || sim.done) return;
  dt *= sim.speed;
  if (reduced.matches) { sim.hold += dt; if (sim.hold < 1.3) return; dt = 1e6; sim.hold = 0; }          // reduced motion: one picture per step
  while (dt > 0 && !sim.done) {
    const st = sim.steps[sim.i], left = st.dur * (1 - sim.t);
    if (dt < left) { sim.t += dt / st.dur; dt = 0; st.run(st.linear ? sim.t : ease(sim.t)); }
    else { st.run(1); dt = reduced.matches ? 0 : dt - left; sim.onStep?.(st); if (sim.i === sim.steps.length - 1) { sim.done = true; sim.playing = false; } else { sim.i++; sim.t = 0; } showSim(); }
  }
  applyPose(); $('#bar').style.transform = `scaleX(${sim.done ? 1 : (sim.i + sim.t) / sim.steps.length})`;
}

/* ---------- panels ---------- */
const icon = id => `<svg class="i" aria-hidden="true"><use href="#i-${id}"/></svg>`;
function showSim(text) {
  const n = sim.steps.length, run = n && !sim.done;
  $('#step').textContent = text ?? (!n ? 'Choose two places and press Go, or use a ready route.' : sim.done ? `Done. The ${NOUN[pose.load]} is ${sim.job.at(-1) === BIN ? 'in' : isMain && OWN[sim.job.at(-1)] ? 'on' : 'at'} ${the(sim.job.at(-1))}.` : sim.steps[sim.i].text + '.');
  $('#count').textContent = n && !sim.done ? `Step ${sim.i + 1} of ${n}` : ''; $('#bar').style.transform = `scaleX(${sim.done ? 1 : n ? sim.i / n : 0})`;
  const b = $('#play'), label = sim.playing ? 'Pause' : 'Play'; if (b.dataset.l !== label) { b.innerHTML = icon(sim.playing ? 'pause' : 'play') + `<span>${label}</span>`; b.dataset.l = label; } b.disabled = !run; $('#stop').disabled = !n; invalidate();
}
const fmt = n => String(n).replace('.', '.');
const KIND = { silent: 'Silent', error: 'Error', none: 'No answer', gap: 'Open point' };
const BASIS = { published: 'published by the maker', proposal: 'our proposal', assumption: 'our assumption', estimate: 'our estimate', 'room plan': 'from our room plan' };
function showPanel() {
  const p = $('#info'), m = selected && machine(selected);
  if (!m) { p.innerHTML = `<h2>Look around</h2><p>Click a machine in the picture or in the list. You see what it does, how the program talks to it, and what can go wrong.</p>
    <dl><div><dt>Room, inside</dt><dd>${room.L} × ${room.W} × ${room.H} mm</dd></div><div><dt>Rail of the arm</dt><dd>${rail.travel} mm of travel</dd></div><div><dt>Floor grid</dt><dd>one square is 500 mm</dd></div></dl>
    <h3>Move the picture</h3><ul class="keys"><li>Turn: drag, or the arrow keys</li><li>Zoom: wheel, two fingers, or + and -</li><li>Move sideways: right mouse button, two fingers, or Shift and the arrow keys</li></ul>`; return; }
  const h = heightsOf(m), row = (a, b) => `<div><dt>${a}</dt><dd>${b}</dd></div>`;
  p.innerHTML = `<div class="head"><div><h2>${m.name}</h2><p class="model">${m.model}</p></div><button class="btn quiet" id="close">Close</button></div><p>${m.does}</p><dl>
    ${m.size ? row(m.sizeName ? m.sizeName + ', width × depth × height' : 'Width × depth × height', m.size.map(fmt).join(' × ') + ' mm') : ''}
    ${m.reach ? row('Farthest reach', '734 mm from the shoulder') + row('Working heights', '155 to 1315 mm above the floor') : ''}
    ${h.length ? row('Hand-over height', h.join(', ') + ' mm above the floor') : ''}
    ${row('Link to the program', m.talk)}</dl>
    ${m.shelves ? `<h3>What is on each shelf</h3><dl class="basis">${m.shelves.map(([a, b]) => row(a, b)).join('')}</dl>` : ''}
    ${m.faults.length ? `<h3>What can go wrong</h3><ul class="faults">${m.faults.map(([k, t]) => `<li><span class="tag ${k}">${KIND[k]}</span><span>${t}</span></li>`).join('')}</ul>${m.faults.some(f => f[0] === 'silent') ? '<p class="small">Silent: no error is reported.</p>' : ''}` : ''}
    <h3>Published or our proposal</h3><dl class="basis">${m.basis.map(([a, b]) => row(a, BASIS[b])).join('')}</dl>${m.note ? `<p class="note">${m.note}</p>` : ''}`;
  p.innerHTML = p.innerHTML.replace(/(\d) (mm|kg|bar|°C)/g, '$1\u00a0$2');
  hooks.panel?.(m);
  listen($('#close'), 'click', () => { const id = selected; select(null); $(`[data-m="${id}"]`)?.focus(); });
}
function select(id, fromScene) {
  if (id && !machine(id)) return;
  if (id && !PARTS[id].g.visible) hideSide(null);
  selected = id; $('#app').dataset.sel = id ?? ''; if (id) { goTo(viewMachine(id)); pressView(null); }
  $$('[data-m]').forEach(b => b.setAttribute('aria-pressed', b.dataset.m === id)); drawSelection(); drawHover(); drawRuler(); levelLabel.forEach((l, i) => { const h = heightsOf(machine(id))[i]; l.e.textContent = h ? h + ' mm' : ''; }); measureLabels(); showPanel(); $('#info').scrollTop = 0;
  if (id && phone.matches) { if (fromScene) tab('machines'); $('#side').scrollTop = 0; } invalidate();
}

/* ---------- theme ---------- */
function setTheme() {
  theme = document.documentElement.dataset.theme; const c = COLORS[theme];
  scene.background = new T.Color(c.bg); hemi.intensity = c.hemi; sun.intensity = c.sun; mats.forEach(m => m.color.setHex(c[m.userData.kind])); lineMats.forEach(m => { m.color.setHex(c[m.userData.kind]); }); selFill.color.setHex(c.accent); reachFill.color.setHex(c.accent); Object.values(PARTS).forEach(p => p.setFade(p.fade));
  invalidate();
}

/* ---------- draw only when something changes ---------- */
let queued = false, lastT = 0;
function invalidate() { if (!queued && alive) { queued = true; requestAnimationFrame(frame); } }
function frame(now) {
  queued = false; if (!alive) return; const dt = Math.min(.05, (now - lastT) / 1000 || .016); lastT = now; let more = false;
  if (sim.playing) { tick(dt); more = true; }
  if (hooks.frame?.(now)) more = true;
  if (fly) { fly.t = Math.min(1, fly.t + dt / .75); const e = ease(fly.t); camera.position.lerpVectors(fly.a, fly.b, e); controls.target.lerpVectors(fly.c, fly.d, e); camera.lookAt(controls.target); if (fly.t >= 1) { fly = null; controls.update(); LABELS.forEach(l => { l.off = null; }); } more = true; }
  if (updateFade()) more = true;
  if (renderer) { camera.updateMatrixWorld(); renderer.render(scene, camera); layoutLabels(); }
  if (more) invalidate();
}
function resize() { const w = stage.clientWidth, h = stage.clientHeight; if (!w || !h || !renderer) return; const old = camera.aspect; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); leader.setAttribute('viewBox', `0 0 ${w} ${h}`); measureLabels(); if (Math.abs(old - camera.aspect) > .01) { if (view) goTo(VIEWS[view](), false); else if (selected) goTo(viewMachine(selected), false); } invalidate(); }

/* ---------- input ---------- */
const ray = new T.Raycaster(), tip = $('#tip');
function pick(e) {
  const r = canvas.getBoundingClientRect(); ray.setFromCamera(new T.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
  const hits = ray.intersectObjects(Object.values(PARTS).filter(p => p.g.visible && !LOOSE.includes(p.id)).map(p => p.g), true); let ghost = null;
  for (const h of hits) { let o = h.object; while (o && !o.userData.part) o = o.parent; if (!o) continue; const p = o.userData.part; if (p.fade > .5 || on.xray) return p.id; ghost ??= p.id; } return ghost;
}
let down = null;
listen(canvas, 'pointerdown', e => { down = [e.clientX, e.clientY]; });
listen(canvas, 'pointerup', e => { if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 6 && e.button === 0) { const id = pick(e); if (id && machine(id)) select(id, true); else if (id && on.measure) hover(id, e); } down = null; });
const RACK = { readerRack: 'Rack for the two readers', rackA: 'Shelf rack', rackB: 'Shelf rack', cytoRack: 'Stand for the Cytomats' };
function hover(id, e) {
  if (id !== hovered) { hovered = id; canvas.style.cursor = id && machine(id) ? 'pointer' : ''; drawHover(); invalidate(); }
  if (!on.measure || !id) { tip.hidden = true; return; }
  const m = machine(id), s = m?.size ?? bodyBox(id).getSize(new T.Vector3()).toArray().map(Math.round); tip.innerHTML = `<b>${m?.name ?? RACK[id]}</b><br>${id === 'rescue' ? 'Seat 600 mm above the floor' : (m?.sizeName ? m.sizeName + ': ' : '') + s.join(' × ') + ' mm'}`; tip.hidden = false;
  const r = stage.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; tip.style.transform = `translate(${Math.min(x + 14, r.width - tip.offsetWidth - 6)}px,${Math.max(6, Math.min(y + 16, r.height - tip.offsetHeight - 6))}px)`;
}
listen(canvas, 'pointermove', e => { if (e.pointerType === 'mouse' && !e.buttons) hover(pick(e), e); });
listen(canvas, 'pointerleave', e => { if (e.pointerType === 'mouse') hover(null, e); });
listen(canvas, 'keydown', e => {
  const k = e.key, o = camera.position.clone().sub(controls.target), d = o.length(); let az = Math.atan2(o.x, o.z), el = Math.asin(o.y / d), nd = d;
  if (e.shiftKey && k.startsWith('Arrow')) { const r = new T.Vector3().setFromMatrixColumn(camera.matrix, 0), u = new T.Vector3().setFromMatrixColumn(camera.matrix, 1), v = new T.Vector3().addScaledVector(r, (k === 'ArrowRight') - (k === 'ArrowLeft')).addScaledVector(u, (k === 'ArrowUp') - (k === 'ArrowDown')).multiplyScalar(d * .06); camera.position.add(v); controls.target.add(v); }
  else if (k === 'ArrowLeft') az -= .12; else if (k === 'ArrowRight') az += .12; else if (k === 'ArrowUp') el = Math.min(1.55, el + .1); else if (k === 'ArrowDown') el = Math.max(.03, el - .1); else if (k === '+' || k === '=') nd = Math.max(.6, d * .88); else if (k === '-') nd = Math.min(22, d * 1.13); else return;
  e.preventDefault(); fly = null; pressView(null); if (!e.shiftKey || !k.startsWith('Arrow')) camera.position.copy(controls.target).add(new T.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(nd)); controls.update(); invalidate();
});
listen(document, 'keydown', e => { if (e.key === 'Escape' && selected && !$('#compare').open) select(null); });
$$('[data-view]').forEach(b => listen(b, 'click', () => { if (selected) { selected = null; select(null); } setView(b.dataset.view); }));
$$('[data-on]').forEach(b => listen(b, 'click', () => { const k = b.dataset.on; on[k] = !on[k]; b.setAttribute('aria-pressed', on[k]); reachGroup.visible = on.reach; rulerGroup.visible = on.ruler; $('#reach-note').hidden = !on.reach; drawHover(); drawRuler(); if (!on.measure) tip.hidden = true; if (k === 'ruler' && on.ruler && view) goTo(fit(new T.Box3(new T.Vector3(-260, 0, 0), new T.Vector3(room.L, room.W, 2250)), 16, 34)); invalidate(); }));
{ // lists and forms
  for (const g of ['Machines', 'Places', 'Supply']) { const h = document.createElement('h3'); h.textContent = g; const u = document.createElement('ul'); for (const m of MACHINES.filter(m => m.group === g)) { const li = document.createElement('li'); li.innerHTML = `<button data-m="${m.id}" aria-pressed="false"><span>${m.name}</span>${g === 'Machines' ? `<small>${m.model}</small>` : ''}</button>`; listen(li.firstChild, 'click', () => select(selected === m.id ? null : m.id)); u.append(li); } $('#list').append(h, u); }
  const f = $('#from'), t = $('#to'); for (const [s, bin] of [[f, false], [t, true]]) { const a = document.createElement('optgroup'), b = document.createElement('optgroup'); a.label = 'Machines and places'; b.label = shelfGroup; for (const [k, n, g] of PLACES) if (!k.startsWith('turning') && (bin || k !== BIN)) (g === 'shelves' ? b : a).append(new Option(n, k)); s.append(a, b); } const same = (el, text, or) => { el.value = [...el.options].find(q => q.textContent === text)?.value ?? or; }; same(f, carried.from, ROUTES[0].stops[0]); same(t, carried.to, ROUTES[0].stops[1]);
  const check = () => { const ok = f.value !== t.value; $('#go').disabled = !ok; $('#grip').textContent = gripLine([f.value, t.value]); }; listen(f, 'change', check); listen(t, 'change', check); check();
  listen($('#go'), 'click', () => { if (selected) select(null); start([f.value, t.value]); });
  ROUTES.forEach((r, i) => { const b = document.createElement('button'); b.className = 'btn'; b.textContent = r.name; b.dataset.route = i; listen(b, 'click', () => { f.value = r.stops[0]; t.value = r.stops.at(-1) === r.stops[0] ? r.stops[1] : r.stops.at(-1); check(); if (selected) select(null); start(r.stops); $('#grip').textContent = gripLine(r.stops); }); $('#ready').append(b); });
  listen($('#play'), 'click', () => { sim.playing = !sim.playing; showSim(); }); listen($('#stop'), 'click', stop);
  $$('input[name=speed]').forEach(r => listen(r, 'change', () => { sim.speed = +r.value; }));
}
/* start, with what the other version handed over */
setTheme(); sim.speed = +$('input[name=speed]:checked').value; showPanel(); showSim(carried.stopped ? 'Stopped, because the version of the room changed.' : undefined); applyPose(); measureLabels();
Object.assign(on, carried.on); $$('[data-on]').forEach(b => b.setAttribute('aria-pressed', on[b.dataset.on])); reachGroup.visible = on.reach; rulerGroup.visible = on.ruler; $('#reach-note').hidden = !on.reach; drawRuler();
const watch = new ResizeObserver(resize); watch.observe(stage); resize();
if (carried.camera && controls && !VIEWS[carried.view]) { view = null; camera.position.copy(carried.camera[0]); controls.target.copy(carried.camera[1]); controls.update(); pressView(null); } else setView(carried.view && carried.view !== 'run' ? carried.view : 'reset', false);
if (carried.selected && machine(carried.selected)) select(carried.selected);
/* small door for tests: read the pose and the plan, run without waiting */
window.labView = { version, sim, pose, legs, withSpots, OWN, SWAP, SWAP_X, HOME, BIN, fk, plan, start, stop, tick, select, setView, stations, OPTIONS, PLACES, ROUTES, MACHINES, LABELS, PARTS, RIG, world, camera, plateMesh,
  hooks, on, Part, LOOSE, item, lineMaterial, plateYaw, applyPose, invalidate, makeLabel, measureLabels };   // the second line is for live.js
return {
  setTheme,
  state: () => ({ selected, view, on, stopped: sim.steps.length > 0 && !sim.done, camera: controls && [camera.position.clone(), controls.target.clone()], from: $('#from').selectedOptions[0].textContent, to: $('#to').selectedOptions[0].textContent }),
  unmount() {
    alive = false; stopper.abort(); watch.disconnect(); controls?.dispose();
    scene.traverse(o => { o.geometry?.dispose(); for (const m of [o.material].flat()) m?.dispose(); }); sun.shadow.map?.dispose(); renderer?.renderLists.dispose();
    for (const id of ['#labels', '#leaders', '#list', '#from', '#to']) $(id).replaceChildren(); $$('#ready .btn').forEach(b => b.remove()); for (const id of ['#hidden-note', '#reach-note', '#tip']) $(id).hidden = true; canvas.style.cursor = '';
  }
};
}
