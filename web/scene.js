// The day dial: 24 blocks for the hours, taller blocks for events, and PAXA in the middle.
// Midnight is at the front, 6 AM on the left, noon at the back, 6 PM on the right.
import * as T from './vendor/three.min.js';

const COLOR = { field: 0x2326b8, night: 0x3a3fd6, day: 0x8d92ff, past: 0x1c1f96, event: 0xffb938, done: 0x8a6bb5, coral: 0xff7a6b, mint: 0x7ce0c3, ink: 0x14154a, white: 0xffffff };
const angle = (hour) => (hour / 24) * Math.PI * 2;
const at = (hour, radius, y = 0) => new T.Vector3(-Math.sin(angle(hour)) * radius, y, Math.cos(angle(hour)) * radius);
const ease = (from, to, rate, dt) => T.MathUtils.damp(from, to, rate, dt);

function block(from, to, inner, outer, height) {
  const shape = new T.Shape();
  const steps = Math.max(2, Math.ceil((to - from) * 5));
  const point = (i, r) => { const a = angle(from + ((to - from) * i) / steps); return [-Math.sin(a) * r, -Math.cos(a) * r]; };
  shape.moveTo(...point(0, outer));
  for (let i = 1; i <= steps; i++) shape.lineTo(...point(i, outer));
  for (let i = steps; i >= 0; i--) shape.lineTo(...point(i, inner));
  const geometry = new T.ExtrudeGeometry(shape, { depth: height, bevelSize: 0.03, bevelThickness: 0.03, bevelSegments: 3 });
  return geometry.rotateX(-Math.PI / 2);
}

export function createScene(canvas, { onLabels, onPick, freeSpace }) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(30, 1, 0.1, 100);
  const world = new T.Group();
  scene.add(world, new T.HemisphereLight(0xdfe2ff, 0x2a2ec0, 2.1));
  const sun = new T.DirectionalLight(0xfff3df, 3);
  sun.position.set(-5, 9, 5);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.radius = 5;
  sun.shadow.normalBias = 0.03;
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 22 });
  scene.add(sun);

  const material = (color, roughness = 0.55) => new T.MeshStandardMaterial({ color, roughness });
  const solid = (geometry, mat, parent = world) => {
    const mesh = new T.Mesh(geometry, mat);
    mesh.castShadow = mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  };
  const floor = new T.Mesh(new T.CircleGeometry(12, 48).rotateX(-Math.PI / 2), new T.ShadowMaterial({ color: 0x0b0c4a, opacity: 0.45 }));
  floor.receiveShadow = true;
  scene.add(floor);

  const INNER = 2.35, OUTER = 3.35;
  const hours = Array.from({ length: 24 }, (_, h) => solid(block(h + 0.06, h + 0.94, INNER, OUTER, 0.22), material(COLOR.day)));
  const hand = solid(new T.SphereGeometry(0.13, 24, 16), material(COLOR.white, 0.3));

  // PAXA
  const paxa = new T.Group();
  world.add(paxa);
  const bodyGeometry = new T.SphereGeometry(1, 56, 40);
  const rest = bodyGeometry.attributes.position.array.slice();
  const body = solid(bodyGeometry, material(COLOR.coral, 0.42), paxa);
  const face = new T.Group();
  paxa.add(face);
  const eyes = [-0.3, 0.3].map((x) => {
    const eye = new T.Mesh(new T.SphereGeometry(0.105, 24, 16), material(COLOR.ink, 0.15));
    eye.position.set(x, 0.16, 0.965);
    face.add(eye);
    const glint = new T.Mesh(new T.SphereGeometry(0.03, 12, 8), new T.MeshBasicMaterial({ color: COLOR.white }));
    glint.position.set(0.035, 0.05, 0.09);
    eye.add(glint);
    return eye;
  });

  // The draft waiting for approval
  const letter = new T.Group();
  letter.visible = false;
  world.add(letter);
  solid(new T.BoxGeometry(1.15, 0.76, 0.07), material(COLOR.white, 0.7), letter);
  const flap = new T.Shape();
  flap.moveTo(-0.55, 0.36); flap.lineTo(0.55, 0.36); flap.lineTo(0, -0.08);
  solid(new T.ExtrudeGeometry(flap, { depth: 0.02, bevelEnabled: false }), material(COLOR.event), letter).position.z = 0.035;

  const events = new T.Group(), balls = new T.Group();
  world.add(events, balls);
  let state = { events: [], hour: 0 }, thinking = false, hop = 0, letterState = 'none', letterTime = 0;
  let yaw = 0, targetYaw = 0, drag = null, picked = null, width = 0, height = 0, energy = 0, frame = 0, clock = 0, last = 0;
  const look = new T.Vector2();

  const clear = (group) => { for (const mesh of [...group.children]) { group.remove(mesh); mesh.geometry.dispose(); mesh.material.dispose(); } };

  function setDay(next) {
    state = next;
    hours.forEach((mesh, h) => {
      const past = h + 1 <= state.hour;
      mesh.material.color.set(past ? COLOR.past : h < 6 || h >= 18 ? COLOR.night : COLOR.day);
      mesh.scale.y = past ? 0.55 : 1;
    });
    hand.position.copy(at(state.hour, INNER - 0.24, 0.13));
    const known = new Map(events.children.map((m) => [m.userData.key, m.scale.y]));
    clear(events);
    state.events.forEach((event, index) => {
      const to = Math.max(event.to, event.from + 0.3);
      const mesh = solid(block(event.from + 0.03, to - 0.03, INNER + 0.1, OUTER - 0.1, 0.75), material(event.to <= state.hour ? COLOR.done : COLOR.event), events);
      mesh.position.y = 0.2;
      const key = `${event.id}:${event.from}:${event.to}`;
      mesh.scale.y = still.matches ? 1 : known.get(key) ?? 0.02;
      mesh.userData = { key, index };
    });
    draw();
  }

  function setTasks(tasks) {
    clear(balls);
    tasks.slice(0, 12).forEach((task, i, all) => {
      const size = task.priority === 'High' ? 0.19 : 0.13;
      const ball = solid(new T.SphereGeometry(size, 24, 16), material(task.priority === 'High' ? COLOR.coral : COLOR.mint, 0.35), balls);
      ball.userData = { turn: (i / all.length) * Math.PI * 2, size };
    });
    draw();
  }

  function setPicked(index) { picked = index; draw(); }

  const middle = new T.Vector3();
  function step(dt) {
    clock += dt;
    energy = ease(energy, thinking ? 1 : 0, 5, dt);
    hop = Math.max(0, hop - dt * 1.6);
    yaw = ease(yaw, targetYaw, 6, dt);
    world.rotation.y = yaw;

    const wobble = 0.025 + energy * 0.075, speed = 1.3 + energy * 3.5;
    const position = bodyGeometry.attributes.position;
    for (let i = 0; i < position.count; i++) {
      const x = rest[i * 3], y = rest[i * 3 + 1], z = rest[i * 3 + 2];
      const front = Math.max(0, z) ** 3 * 0.85; // keep the face steady under the eyes
      const push = 1 + (1 - front) * wobble * (Math.sin(x * 3.1 + clock * speed) + Math.sin(y * 3.7 - clock * speed * 0.8) * 0.7 + Math.sin(z * 2.9 + clock * speed * 0.6) * 0.6);
      position.setXYZ(i, x * push, y * push, z * push);
    }
    position.needsUpdate = true;
    bodyGeometry.computeVertexNormals();

    const jump = Math.sin(hop * Math.PI), breathe = Math.sin(clock * 1.5) * 0.015;
    paxa.position.y = 1.02 + jump * 0.6;
    paxa.scale.set(1 - jump * 0.06, 1 + breathe + jump * 0.12, 1 - jump * 0.06);
    paxa.rotation.y = ease(paxa.rotation.y, look.x * 0.6 - yaw, 5, dt);
    face.rotation.x = ease(face.rotation.x, -0.36 + (energy > 0.4 ? -0.25 : look.y * 0.25), 5, dt);
    const blink = clock % 4.3 < 0.13 ? 0.1 : 1;
    eyes.forEach((eye) => { eye.scale.y = 1.45 * blink; });

    balls.children.forEach((ball, i) => {
      ball.userData.turn += dt * (0.12 + energy * 1.6);
      const { turn, size } = ball.userData;
      ball.position.set(Math.cos(turn) * 1.68, size + energy * (0.35 + Math.sin(clock * 5 + i) * 0.25), Math.sin(turn) * 1.68);
    });
    events.children.forEach((mesh) => {
      mesh.scale.y = ease(mesh.scale.y, mesh.userData.index === picked ? 1.5 : 1, 6, dt);
    });

    if (letterState !== 'none') {
      letterTime += dt;
      const rise = Math.min(1, letterTime / 0.6), out = 1 - (1 - rise) ** 3;
      if (letterState === 'waiting') {
        letter.position.set(-1.75 * out, 0.9 + 0.5 * out + Math.sin(clock * 2) * 0.05, 1.5 * out);
        letter.scale.setScalar(Math.max(0.01, out));
        letter.rotation.set(-0.35, -yaw + 0.3, 0.1);
      } else {
        const fly = letterTime ** 2;
        letter.position.y += fly * dt * 22;
        letter.position.x += fly * dt * 12;
        letter.rotation.z -= dt * 1.2;
        if (letterTime > 1.1) { letter.visible = false; letterState = 'none'; }
      }
    }
  }

  function placeLabels() {
    onLabels(state.events.map((event) => {
      const hour = (event.from + Math.max(event.to, event.from + 0.3)) / 2;
      const point = at(hour, OUTER - 0.05, 0.95).applyAxisAngle(new T.Vector3(0, 1, 0), yaw).project(camera);
      return { x: (point.x + 1) / 2 * width, y: (1 - point.y) / 2 * height };
    }), width);
  }

  function resize() {
    const box = canvas.getBoundingClientRect();
    if (!box.width || !box.height) return;
    width = box.width; height = box.height;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    // Fit the dial between the summary and the tasks, whatever their height.
    const { top, bottom } = freeSpace(), free = Math.max(160, bottom - top);
    const half = Math.tan((camera.fov * Math.PI) / 360);
    const distance = Math.max(3.95 / (half * camera.aspect), (2.75 * height) / (half * free));
    camera.position.set(0, distance * 0.62, distance * 0.79);
    camera.lookAt(middle.set(0, 0.3, 0));
    camera.setViewOffset(width, height, 0, height / 2 - (top + free / 2), width, height);
    camera.updateProjectionMatrix();
    draw();
  }

  function draw() {
    if (!width) return;
    if (still.matches) { yaw = targetYaw; step(0.4); }
    renderer.render(scene, camera);
    placeLabels();
  }
  function loop(time) {
    frame = requestAnimationFrame(loop);
    const dt = Math.min(0.05, (time - last) / 1000 || 0);
    last = time;
    step(dt);
    renderer.render(scene, camera);
    placeLabels();
  }
  function run() {
    cancelAnimationFrame(frame);
    if (!still.matches && !document.hidden) frame = requestAnimationFrame(loop);
    else draw();
  }

  canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, yaw: targetYaw, moved: false }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x;
    if (Math.abs(dx) > 5) drag.moved = true;
    targetYaw = drag.yaw + dx * 0.006;
    if (still.matches) draw();
  });
  canvas.addEventListener('pointerup', (e) => {
    if (drag && !drag.moved) {
      const box = canvas.getBoundingClientRect(), ray = new T.Raycaster();
      ray.setFromCamera(new T.Vector2(((e.clientX - box.left) / box.width) * 2 - 1, 1 - ((e.clientY - box.top) / box.height) * 2), camera);
      const hit = ray.intersectObjects([...events.children, body])[0];
      if (hit?.object === body) hop = 1;
      else onPick(hit ? hit.object.userData.index : null);
    }
    drag = null;
  });
  canvas.addEventListener('pointercancel', () => { drag = null; });
  addEventListener('pointermove', (e) => look.set((e.clientX / innerWidth) * 2 - 1, (e.clientY / innerHeight) * 2 - 1));
  document.addEventListener('visibilitychange', run);
  still.addEventListener('change', run);
  new ResizeObserver(resize).observe(canvas);
  resize();
  run();

  return {
    setDay, setTasks, setPicked, resize,
    setThinking(on) { thinking = on; draw(); },
    celebrate() { hop = 1; },
    showLetter() { letterState = 'waiting'; letterTime = 0; letter.visible = true; draw(); },
    sendLetter() { if (letterState === 'waiting') { if (still.matches) return this.dropLetter(); letterState = 'sent'; letterTime = 0; hop = 1; } },
    dropLetter() { letterState = 'none'; letter.visible = false; draw(); },
  };
}
