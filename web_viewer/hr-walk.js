import * as THREE from 'three';

// Floor-space controller. +Z is the front of the studio and of the HR model.
const BODY_RADIUS = 0.28;
const STRIDE = 1.42; // metres per full left/right cycle
const SPEED = 1.68;
const clamp = (x, min, max) => Math.max(min, Math.min(max, x));

// Rounded obstacles are rectangles with zero half-extents and a radius.
function obstacle(x, z, halfWidth, halfDepth, yaw = 0, radius = 0) {
  return { x, z, halfWidth, halfDepth, cos: Math.cos(yaw), sin: Math.sin(yaw), radius };
}

function round(x, z, radius) {
  return obstacle(x, z, 0, 0, 0, radius);
}

function slide(position, box) {
  // Resolve only the inward component in the object's local frame. The 50ms
  // frame cap keeps each step smaller than BODY_RADIUS, even at low FPS.
  const { cos, sin, halfWidth, halfDepth } = box;
  const dx = position.x - box.x, dz = position.z - box.z;
  const x = cos * dx - sin * dz, z = sin * dx + cos * dz;
  const nx = x - clamp(x, -halfWidth, halfWidth);
  const nz = z - clamp(z, -halfDepth, halfDepth);
  const distance = Math.hypot(nx, nz);
  const clearance = BODY_RADIUS + box.radius;
  if (distance >= clearance || !distance) return;
  const correction = (clearance - distance) / distance;
  position.x += (cos * nx + sin * nz) * correction;
  position.z += (cos * nz - sin * nx) * correction;
}

export function createWalker(root, workstations) {
  root.position.set(1.35, 0, 1.35);
  root.rotation.y = -0.18;
  const position = root.position;
  const chairs = [];
  // Same placements as blender/scripts/office_props.py, converted to Y-up.
  const obstacles = [
    obstacle(-3.82, -3.88, 0.39, 0.38), obstacle(3.9, -4.16, 0.64, 0.22),
    round(-5.02, -3.85, 0.44), round(4.86, -3.74, 0.38), round(5.12, 0.15, 0.27),
    round(-4.95, 1.85, 0.27), round(4.95, 1.65, 0.27),
  ];
  for (const [id, { pos, yaw, agentLocalOffset }] of Object.entries(workstations)) {
    const desk = obstacle(pos.x, pos.z, 0.9, 0.4, yaw);
    const chair = round(pos.x + desk.sin * agentLocalOffset.z, pos.z + desk.cos * agentLocalOffset.z, 0.38);
    obstacles.push(desk, chair);
    chairs.push({ id, chair });
  }

  function nearbyAgent() {
    let nearest = null, range = 1.6;
    for (const { id, chair } of chairs) {
      const distance = Math.hypot(position.x - chair.x, position.z - chair.z);
      if (distance < range) {
        nearest = id;
        range = distance;
      }
    }
    return nearest;
  }

  let rig, restY, phase = 0, weight = 0;
  const faceParts = [];
  let blinkTime = -1.6;
  const actions = new Map();
  let mixer, action;
  function attach(model, clips) {
    const pivots = ['Torso', 'Head', 'Arm_L', 'Arm_R', 'Leg_L', 'Leg_R', 'Shin_L', 'Shin_R'];
    rig = Object.fromEntries(pivots.map(name => [name, model.getObjectByName(name)]));
    restY = rig.Torso.position.y;
    // GLTFLoader may split a multi-material face into several primitives.
    model.getObjectByName('Face')?.traverse(part => {
      const { Blink: blink, Smile: smile } = part.morphTargetDictionary || {};
      if (blink == null || smile == null) return;
      const values = part.morphTargetInfluences;
      faceParts.push({ values, blink, smile, rest: values.slice() });
    });
    mixer = new THREE.AnimationMixer(model);
    for (const clip of clips) {
      actions.set(clip.name, mixer.clipAction(clip).setLoop(THREE.LoopOnce, 1));
    }
    root.add(model);
  }

  function stopAction() {
    // Deactivation restores all bound properties, including the hidden mug.
    action?.stop();
    action = null;
  }

  function playAction(name) {
    const next = actions.get(name);
    if (!next) return;
    stopAction();
    // Capture neutral transforms and weights, never a mid-stride pose or blink.
    weight = 0;
    animate(0);
    blinkTime = -1.6;
    for (const { values, blink, smile, rest } of faceParts) {
      values[blink] = rest[blink];
      values[smile] = rest[smile];
    }
    action = next.reset().play();
  }

  function animateFace(dt, t) {
    // Close quickly, pause briefly and reopen more slowly at irregular intervals.
    blinkTime += dt;
    if (blinkTime > 0.22) blinkTime = -(2.2 + Math.random() * 3.4);
    const closed = THREE.MathUtils.smoothstep(blinkTime, 0, 0.07)
      * (1 - THREE.MathUtils.smoothstep(blinkTime, 0.095, 0.22));
    const lift = 0.1 + 0.065 * Math.sin(t * 0.95 + 0.4 * Math.sin(t * 0.38)) + 0.03 * weight;
    for (const { values, blink, smile, rest } of faceParts) {
      values[blink] = THREE.MathUtils.lerp(rest[blink], 1, closed);
      values[smile] = THREE.MathUtils.damp(values[smile], Math.min(1, rest[smile] + lift), 4, dt);
    }
  }

  function animate(t) {
    const { Torso, Head, Arm_L, Arm_R, Leg_L, Leg_R, Shin_L, Shin_R } = rig;
    const breathe = Math.sin(t * 2.3);
    const swing = Math.sin(phase) * weight;
    const lift = Math.cos(phase) * weight;
    // Each knee flexes only while the foot travels forward. Pull the thigh
    // forward with the knee so the foot clears the floor under the hip.
    Shin_L.rotation.x = 0.69 * Math.max(0, lift);
    Shin_R.rotation.x = 0.69 * Math.max(0, -lift);
    Leg_L.rotation.x = -0.43 * swing - 0.48 * Shin_L.rotation.x;
    Leg_R.rotation.x = 0.43 * swing - 0.48 * Shin_R.rotation.x;
    Arm_L.rotation.x = 0.34 * swing + 0.022 * breathe;
    Arm_R.rotation.x = -Arm_L.rotation.x;
    root.position.y = -0.027 * swing * swing;
    Torso.position.y = restY + 0.007 * breathe;
    Torso.rotation.set(0.065 * weight + 0.009 * breathe, 0.1 * swing, 0.034 * lift);
    Head.rotation.set(-0.045 * weight + 0.015 * breathe, -0.07 * swing + 0.07 * Math.sin(t * 0.8), -0.02 * lift);
  }

  function update(dt, t, right, forward, azimuth) {
    if (right || forward) stopAction();
    if (action) {
      mixer.update(dt);
      if (!action.isRunning()) stopAction();
      return;
    }
    const x = position.x, z = position.z;
    if (right || forward) {
      const step = SPEED * dt / Math.hypot(right, forward);
      const cos = Math.cos(azimuth), sin = Math.sin(azimuth);
      position.x += (right * cos - forward * sin) * step;
      position.z -= (right * sin + forward * cos) * step;
      // A second pass settles contacts where two obstacles meet.
      for (let pass = 0; pass < 2; pass++) {
        for (const box of obstacles) slide(position, box);
        position.x = clamp(position.x, -5.3, 5.3);
        position.z = clamp(position.z, -3.95, 4.65);
      }
    }
    const distance = Math.hypot(position.x - x, position.z - z);
    if (distance > 0.0001) {
      const angle = Math.atan2(position.x - x, position.z - z) - root.rotation.y;
      root.rotation.y += Math.atan2(Math.sin(angle), Math.cos(angle)) * (1 - Math.exp(-16 * dt));
    }
    // Drive the gait from actual travel, including partial slides and stops.
    phase += distance * 2 * Math.PI / STRIDE;
    const speed = dt ? Math.min(1, distance / (dt * SPEED)) : 0;
    weight += (speed - weight) * (1 - Math.exp(-14 * dt));
    if (rig) {
      animate(t);
      animateFace(dt, t);
    }
  }

  return { attach, update, nearbyAgent, playAction, stopAction };
}
