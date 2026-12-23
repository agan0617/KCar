// 特效：甩尾火花、輪胎痕、煙塵、排氣管噴火。

import * as THREE from 'three';
import { jetTier } from './kart.js';

function softDot() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(255,255,255,1)');
  gr.addColorStop(0.35, 'rgba(255,255,255,0.8)');
  gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c);
  return t;
}

class Particles {
  constructor(scene, max, { size, additive, tex, opacity = 1 }) {
    this.max = max;
    this.pos = new Float32Array(max * 3);
    this.col = new Float32Array(max * 3);
    this.vel = new Float32Array(max * 3);
    this.life = new Float32Array(max);
    this.maxLife = new Float32Array(max);
    this.base = new Float32Array(max * 3);
    this.next = 0;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo = g;
    const m = new THREE.PointsMaterial({
      size, map: tex, vertexColors: true, transparent: true, opacity,
      depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
    });
    this.points = new THREE.Points(g, m);
    this.points.frustumCulled = false;
    scene.add(this.points);
    this.gravity = 0;
    this.drag = 0;
    for (let i = 0; i < max; i++) this.pos[i * 3 + 1] = -9999;
  }

  emit(x, y, z, vx, vy, vz, color, life) {
    const i = this.next;
    this.next = (this.next + 1) % this.max;
    this.pos.set([x, y, z], i * 3);
    this.vel.set([vx, vy, vz], i * 3);
    this.base.set([color.r, color.g, color.b], i * 3);
    this.life[i] = this.maxLife[i] = life;
  }

  update(dt) {
    const k = Math.exp(-this.drag * dt);
    for (let i = 0; i < this.max; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt;
      const j = i * 3;
      if (this.life[i] <= 0) { this.pos[j + 1] = -9999; continue; }
      this.vel[j] *= k; this.vel[j + 1] = this.vel[j + 1] * k - this.gravity * dt; this.vel[j + 2] *= k;
      this.pos[j] += this.vel[j] * dt;
      this.pos[j + 1] += this.vel[j + 1] * dt;
      this.pos[j + 2] += this.vel[j + 2] * dt;
      const f = this.life[i] / this.maxLife[i];
      this.col[j] = this.base[j] * f;
      this.col[j + 1] = this.base[j + 1] * f;
      this.col[j + 2] = this.base[j + 2] * f;
    }
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
  }
}

class Skid {
  constructor(scene, max = 700) {
    this.max = max;
    this.pos = new Float32Array(max * 4 * 3);
    const idx = [];
    for (let i = 0; i < max; i++) { const b = i * 4; idx.push(b, b + 1, b + 2, b, b + 2, b + 3); }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setIndex(idx);
    this.geo = g;
    const m = new THREE.MeshBasicMaterial({ color: '#1a1a1a', transparent: true, opacity: 0.32, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    this.mesh = new THREE.Mesh(g, m);
    this.mesh.frustumCulled = false;
    scene.add(this.mesh);
    this.next = 0;
    this.last = [null, null];
  }

  /** wheel: 0/1；p: 世界座標；rx,rz: 車的右手邊；active=false 會斷開線段 */
  add(wheel, p, rx, rz, active) {
    const prev = this.last[wheel];
    if (!active) { this.last[wheel] = null; return; }
    const w = 0.16;
    const cur = { x: p.x, y: p.y + 0.03, z: p.z, rx, rz };
    if (prev && (prev.x - cur.x) ** 2 + (prev.z - cur.z) ** 2 > 0.25) {
      const i = this.next;
      this.next = (this.next + 1) % this.max;
      this.pos.set([
        prev.x - prev.rx * w, prev.y, prev.z - prev.rz * w,
        prev.x + prev.rx * w, prev.y, prev.z + prev.rz * w,
        cur.x + rx * w, cur.y, cur.z + rz * w,
        cur.x - rx * w, cur.y, cur.z - rz * w,
      ], i * 12);
      this.geo.attributes.position.needsUpdate = true;
      this.last[wheel] = cur;
    } else if (!prev) this.last[wheel] = cur;
  }

  clear() {
    this.pos.fill(0);
    this.geo.attributes.position.needsUpdate = true;
    this.last = [null, null];
  }
}

/**
 * 風線：一根根短白線散在車子前方的空中，車開過去時從旁邊刷過（給速度感）。
 * 線是靜止在世界裡的，所以越快刷得越快；長度也跟車速成正比。只給玩家的車用。
 */
export class Wind {
  constructor(scene, n = 80) {
    this.n = n;
    this.pos = new Float32Array(n * 6);
    this.col = new Float32Array(n * 6);
    this.items = Array.from({ length: n }, () => ({ x: 0, y: -999, z: 0, b: 0 }));
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo = g;
    this.lines = new THREE.LineSegments(g, new THREE.LineBasicMaterial({
      vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false,
    }));
    this.lines.frustumCulled = false;
    scene.add(this.lines);
  }

  hide() { this.lines.visible = false; }

  update(dt, k, intensity) {
    const fx = Math.sin(k.phi), fz = Math.cos(k.phi);
    const rx = -fz, rz = fx;
    const L = 0.6 + Math.abs(k.spd) * 0.13;
    for (let i = 0; i < this.n; i++) {
      const it = this.items[i];
      const ox = it.x - k.x, oz = it.z - k.z;
      const ahead = ox * fx + oz * fz, side = ox * rx + oz * rz;
      if (it.y < -900 || ahead < -4 || ahead > 80 || Math.abs(side) > 16) {
        // 重生在前方：左右兩側、不擋正前方視線
        const a = 15 + Math.random() * 55;
        const s = (Math.random() < 0.5 ? -1 : 1) * (2.5 + Math.random() * 10);
        it.x = k.x + fx * a + rx * s;
        it.z = k.z + fz * a + rz * s;
        it.y = k.y + 0.3 + Math.random() * 3.5;
        it.b = 0.4 + Math.random() * 0.6;
      }
      const c = Math.max(0, intensity) * it.b * 0.55;
      const j = i * 6;
      this.pos[j] = it.x; this.pos[j + 1] = it.y; this.pos[j + 2] = it.z;
      this.pos[j + 3] = it.x - fx * L; this.pos[j + 4] = it.y; this.pos[j + 5] = it.z - fz * L;
      this.col[j] = this.col[j + 1] = this.col[j + 2] = c;
      this.col[j + 3] = this.col[j + 4] = this.col[j + 5] = 0;
    }
    this.lines.visible = intensity > 0.01;
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
  }
}

// 甩尾火花顏色＝目前小噴段數：未達一段白、一段黃、二段橘、三段藍（跟 HUD 甩尾表同色）
const C_TIER = ['#ffffff', '#ffd23f', '#ff9f1c', '#5fb8ff'].map((c) => new THREE.Color(c));
const C_SMOKE = new THREE.Color('#e9ecef');
const C_DUST = new THREE.Color('#b8a27a');
const C_NITRO = new THREE.Color('#5fb8ff');
const C_JET = new THREE.Color('#ff8a2a');

export class Fx {
  constructor(scene, kart, parts) {
    const tex = softDot();
    this.sparks = new Particles(scene, 500, { size: 0.32, additive: true, tex });
    this.sparks.gravity = 9;
    this.sparks.drag = 1.5;
    this.smoke = new Particles(scene, 300, { size: 1.6, additive: false, tex, opacity: 0.55 });
    this.smoke.gravity = -0.6;
    this.smoke.drag = 2.2;
    this.skid = new Skid(scene);
    this.kart = kart;
    this.parts = parts;
    this.acc = 0;
    // 排氣管噴火：外焰＋白芯
    this.flames = parts.exhaust.map((ex) => {
      const g = new THREE.Group();
      const outer = new THREE.Mesh(new THREE.ConeGeometry(0.16, 1, 10, 1, true),
        new THREE.MeshBasicMaterial({ color: C_JET, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false }));
      const inner = new THREE.Mesh(new THREE.ConeGeometry(0.08, 0.6, 8, 1, true),
        new THREE.MeshBasicMaterial({ color: '#fff6d8', transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }));
      for (const m of [outer, inner]) { m.rotation.x = -Math.PI / 2; m.position.z = -0.5; }
      inner.position.z = -0.3;
      g.add(outer, inner);
      g.visible = false;
      (ex || parts.model).add(g);
      return { g, outer, inner };
    });
    this.tmp = new THREE.Vector3();
  }

  wheelWorld(i, out) {
    const w = this.parts.wheels[i];
    w.getWorldPosition(out);
    out.y -= w.position.y - 0.02;
    return out;
  }

  update(dt, k, t) {
    const sin = Math.sin(k.h), cos = Math.cos(k.h);
    const rx = -cos, rz = sin; // 右手邊
    const fwdx = sin, fwdz = cos;
    const sparkCol = C_TIER[k.drift ? jetTier(k.driftScore || 0) : 0];
    const sparkRate = k.driftEff ? 70 : 18; // 有效甩尾火花旺，掉出甜蜜區間（或貼牆）火花稀疏
    this.acc += dt;
    const p = this.tmp;
    // 甩尾火花＋白煙＋胎痕
    for (let wi = 0; wi < 2; wi++) {
      this.wheelWorld(2 + wi, p);
      const slipping = k.drift || (Math.abs(k.slip) > 0.12 && k.spd > 8);
      this.skid.add(wi, p, rx, rz, slipping && !k.onGrass);
      if (k.drift && !k.onGrass) {
        const n = Math.random() < dt * sparkRate ? 2 : 0;
        for (let s = 0; s < n; s++) {
          const side = wi === 0 ? 1 : -1;
          this.sparks.emit(p.x, p.y + 0.1, p.z,
            -fwdx * (2 + Math.random() * 3) + rx * side * (Math.random() * 2) + (Math.random() - 0.5),
            2 + Math.random() * 3,
            -fwdz * (2 + Math.random() * 3) + rz * side * (Math.random() * 2) + (Math.random() - 0.5),
            sparkCol, 0.25 + Math.random() * 0.2);
        }
        if (Math.random() < dt * 14) this.smoke.emit(p.x, p.y + 0.3, p.z, -fwdx * 2, 0.8, -fwdz * 2, C_SMOKE, 0.9);
      }
      if (k.onGrass && Math.abs(k.spd) > 4 && Math.random() < dt * 18) {
        this.smoke.emit(p.x, p.y + 0.3, p.z, -fwdx * 3 + (Math.random() - 0.5) * 2, 1.2, -fwdz * 3 + (Math.random() - 0.5) * 2, C_DUST, 0.8);
      }
    }
    this.sparks.update(dt);
    this.smoke.update(dt);

    // 噴火
    const nitro = k.nitroT > 0;
    const boost = k.boostT > 0;
    const on = nitro || boost;
    // 小噴火焰長度依段數 1.0／1.15／1.3；加速帶、起步噴 1.0；氮氣 1.6
    const jt = /^jet[1-3]$/.test(k.boostKind) ? +k.boostKind[3] : 1;
    const strength = nitro ? 1.6 : boost ? [1, 1, 1.15, 1.3][jt] : 0;
    for (const f of this.flames) {
      f.g.visible = on;
      if (!on) continue;
      const flick = 0.8 + Math.random() * 0.4;
      f.g.scale.set(1, 1, strength * flick);
      f.outer.material.color.copy(nitro ? C_NITRO : C_JET);
    }
  }

  reset() { this.skid.clear(); }
}
