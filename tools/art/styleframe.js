// 風格對照圖：同一條賽道、同一個鏡頭，套不同美術方向拍照（只給 Ken 挑方向用，不進遊戲）
// ?style=cur|A|B|C&track=sakura；拍照：window.shot(s公尺, '檔名.png') → POST 給 sf_server.mjs 存檔
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { createWorld } from '../../js/world.js';
import { THEMES } from '../../js/themes.js';
import { Track } from '../../js/track.js';
import { P } from '../../js/tuning.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const q = new URLSearchParams(location.search);
const STYLE = q.get('style') || 'cur';
const TRACK = q.get('track') || 'sakura';
const W = +(q.get('w') || 1600), H = +(q.get('h') || 900);

// ---------------------------------------------------------------- 三種方向
// sky：zenith/mid/horizon 漸層，cloud 亮面/暗面、cov 雲量（越小越多）、scale 雲大小、stretch 橫向拉長（黃昏的條狀雲）
// ridge：遠景剪影山兩層 [近, 遠] 顏色；mtn：模型裡的山（Mountain0/1/2）改色
const STYLES = {
  A: {
    name: '清新粉彩',
    theme: { env: 0.85, exposure: 1.06, bloom: [0.35, 0.5, 0.9], skyTop: '#8ec5f0', horizon: '#f3e4ee', fog: [260, 1300],
      hemi: ['#ffffff', '#b9d99c', 1.65], sun: ['#fff3ea', 2.3], sunDir: [0.62, 0.66, 0.42], ground: { base: '#a9d97c', tex: 'grass', tex2: 'dirt' } },
    sky: { zenith: '#86bfee', mid: '#bfe0f7', horizon: '#f6e3ee', cloud: '#ffffff', shade: '#dcd6ee', cov: 0.58, scale: 0.7, stretch: 1.0, sun: '#fff6ec' },
    ridge: ['#c3c9e8', '#dde0f2'], mtn: ['#b4c4dc', '#c7d0e6', '#a9bccf'], modelClouds: false,
    grade: { sat: 0.94, contrast: 0.04, lift: [0.035, 0.025, 0.05], gain: [1.0, 0.99, 1.0], vignette: 0.1 },
  },
  B: {
    name: '濃郁動畫風',
    theme: { env: 0.6, exposure: 1.0, bloom: [0.3, 0.45, 0.95], skyTop: '#2a78d8', horizon: '#bfe4fb', fog: [320, 1600],
      hemi: ['#d6ebff', '#4d8a39', 1.25], sun: ['#fff2d4', 3.3], sunDir: [0.55, 0.62, 0.55], ground: { base: '#6fc44c', tex: 'grass', tex2: 'dirt' } },
    sky: { zenith: '#1c62cc', mid: '#4a9eee', horizon: '#c4e7fc', cloud: '#ffffff', shade: '#9fb6dc', cov: 0.54, scale: 0.55, stretch: 1.0, sun: '#fff3d0' },
    ridge: ['#4f8ea6', '#8dbde0'], mtn: ['#3d7a86', '#4f8f98', '#356d78'], modelClouds: false,
    grade: { sat: 1.25, contrast: 0.2, lift: [0.0, 0.01, 0.035], gain: [1.02, 1.0, 0.98], vignette: 0.18 },
  },
  C: {
    name: '黃昏暖調',
    theme: { env: 0.55, exposure: 1.0, bloom: [0.6, 0.5, 0.85], skyTop: '#3d3f8c', horizon: '#ffb070', fog: [200, 1200],
      hemi: ['#ffb894', '#5b405e', 1.0], sun: ['#ffb066', 3.0], sunDir: [0.85, 0.2, 0.35], ground: { base: '#93ad57', tex: 'grass', tex2: 'dirt' } },
    sky: { zenith: '#34397f', mid: '#c46a8e', horizon: '#ffb36a', cloud: '#ffcf98', shade: '#87507c', cov: 0.6, scale: 0.8, stretch: 2.0, sun: '#ffd9a0' },
    ridge: ['#6b4d7c', '#a8728d'], mtn: ['#5e466e', '#6f5079', '#543e63'], modelClouds: false, lantern: 2.2,
    grade: { sat: 1.1, contrast: 0.16, lift: [0.045, 0.0, 0.07], gain: [1.05, 0.97, 0.9], vignette: 0.28 },
  },
};
const S = STYLES[STYLE] || null;

// ---------------------------------------------------------------- 換主題：把這條賽道的 theme 改成 sf（沒有照片天空 → 用漸層天空球，下面再換成手繪天空）
if (S) {
  const base = THEMES[TRACK] || THEMES.sakura;
  THEMES.sf = { ...base, ...S.theme, road: base.road, ground: { ...base.ground, ...S.theme.ground } };
  const f0 = window.fetch;
  window.fetch = async (u, ...a) => {
    const r = await f0(u, ...a);
    if (String(u).endsWith(`${TRACK}_path.json`)) {
      const j = await r.json();
      j.theme = 'sf';
      return new Response(JSON.stringify(j), { headers: { 'Content-Type': 'application/json' } });
    }
    return r;
  };
}

const GradeShader = {
  uniforms: { tDiffuse: { value: null }, sat: { value: 1.05 }, contrast: { value: 0.12 }, vignette: { value: 0.22 },
    lift: { value: new THREE.Vector3() }, gain: { value: new THREE.Vector3(1, 1, 1) } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float sat; uniform float contrast; uniform float vignette; uniform vec3 lift; uniform vec3 gain; varying vec2 vUv;
    void main(){
      vec4 c = texture2D(tDiffuse, vUv);
      c.rgb = c.rgb * gain + lift * (1.0 - c.rgb);
      float l = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
      c.rgb = max(mix(vec3(l), c.rgb, sat), 0.0);
      vec3 s = c.rgb * c.rgb * (3.0 - 2.0 * c.rgb);
      c.rgb = mix(c.rgb, s, contrast);
      vec2 q = vUv - 0.5;
      c.rgb *= 1.0 - vignette * smoothstep(0.12, 0.5, dot(q, q));
      gl_FragColor = c;
    }`,
};

// 手繪感天空：三段漸層＋卡通雲（fbm 雜訊切硬邊、兩階明暗）＋太陽光暈
const SKY_FRAG = `uniform vec3 zenith; uniform vec3 mid; uniform vec3 horizon; uniform vec3 cloud; uniform vec3 shade; uniform vec3 sunCol;
  uniform vec3 sunDir; uniform float cov; uniform float scale; uniform float stretch; varying vec3 vP;
  float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
    return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
  float fbm(vec2 p){ float v = 0.0, a = 0.5; for (int i = 0; i < 4; i++){ v += a*n2(p); p = p*2.03 + 7.1; a *= 0.45; } return v / 0.85; }
  void main(){
    vec3 d = normalize(vP);
    float t = clamp(d.y, 0.0, 1.0);
    vec3 c = mix(horizon, mid, smoothstep(0.0, 0.22, t));
    c = mix(c, zenith, smoothstep(0.18, 0.75, t));
    float s = max(dot(d, normalize(sunDir)), 0.0);
    c += sunCol * (pow(s, 6.0) * 0.25 + pow(s, 60.0) * 0.5);
    if (d.y > 0.0) {
      vec2 uv = d.xz / (d.y + 0.12) * 1.6 * scale;
      // 條狀雲：沿視線的左右方向拉長（以地平線方位角為準，不管世界座標軸）
      float az = atan(d.z, d.x);
      float el = d.y / (d.y + 0.12);
      if (stretch > 1.0) uv = vec2(az * 3.0 * scale, el * 6.0 * scale * stretch);
      uv += vec2(fbm(uv * 0.5 + 3.0), fbm(uv * 0.5 + 9.0)) * 0.6;   // 扭一下，雲團比較圓、比較大塊
      float n = fbm(uv);
      float band = smoothstep(0.35, 0.02, d.y);           // 地平線附近雲比較多（積雲帶）
      float th = cov - band * 0.12;
      float m = smoothstep(th, th + 0.03, n) * smoothstep(0.0, 0.05, d.y);
      vec2 so = normalize(sunDir.xz + 1e-4) * 0.18;
      float lit = n - fbm(uv - so);                          // 朝太陽那側較亮
      float k = step(-0.01, lit) * 0.7 + step(0.04, lit) * 0.3;
      vec3 cc = mix(shade, cloud, k);
      cc = mix(cc, horizon, smoothstep(0.12, 0.0, d.y) * 0.6);  // 遠處的雲融進地平線
      c = mix(c, cc, m);
    }
    c += sunCol * pow(s, 900.0) * 3.0;
    gl_FragColor = vec4(c, 1.0);
  }`;

const msg = document.getElementById('msg');
const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('game'), antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
const camera = new THREE.PerspectiveCamera(P.fov, W / H, 0.3, 5000);

const world = await createWorld(renderer);
world.setQuality('high');
const path = await world.loadTrack(TRACK);
const track = new Track(path);
const scene = world.scene;

const rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const th = world.theme;
const bloom = new UnrealBloomPass(new THREE.Vector2(W / 2, H / 2), ...(th.bloom || [0.25, 0.4, 0.9]));
composer.addPass(bloom);
composer.addPass(new OutputPass());
const grade = new ShaderPass(GradeShader);
composer.addPass(grade);
composer.setSize(W, H);
renderer.toneMappingExposure = th.exposure ?? 1;
grade.uniforms.vignette.value = th.night ? 0.3 : 0.22;

if (S) applyStyle(S);
if (q.get('swap') === 'trees') swapTrees();
for (const s of (q.get('ai') || '').split(',').filter(Boolean)) {
  // ai=pagoda_a:pagoda_s1 → 把 S_sakura_pagoda_a 換成 /res/ai_gen/pagoda_s1.glb（高度、底部中心、朝向照原物件）
  const [node, file, rot] = s.split(':');
  await swapNode(`S_${TRACK}_${node}`, `/res/ai_gen/${file}.glb`, +(rot || 0));
}

async function swapNode(name, url, rot) {
  const { GLTFLoader: L } = await import('three/addons/loaders/GLTFLoader.js');
  const g = await new L().loadAsync(url);
  const targets = [];
  scene.traverse((o) => { if (o.name === name) targets.push(o); });
  for (const t of targets) {
    t.updateWorldMatrix(true, true);
    const box = new THREE.Box3().setFromObject(t);
    const obj = g.scene.clone(true);
    obj.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
    const holder = new THREE.Group(); holder.add(obj);
    const q0 = new THREE.Quaternion(); t.getWorldQuaternion(q0);
    holder.quaternion.copy(q0).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), rot * Math.PI / 180));
    let b = new THREE.Box3().setFromObject(holder);
    const k = (box.max.y - box.min.y) / (b.max.y - b.min.y);
    holder.scale.setScalar(k);
    b = new THREE.Box3().setFromObject(holder);
    const c0 = box.getCenter(new THREE.Vector3()), c1 = b.getCenter(new THREE.Vector3());
    holder.position.set(c0.x - c1.x, box.min.y - b.min.y, c0.z - c1.z);
    scene.add(holder);
    t.visible = false;
  }
  return targets.length;
}

// 自製櫻花（sakura_a/b/c）換成 Quaternius 那棵（sakura_d）：沿用原本每一棵的位置、方向，高度照原樹
function swapTrees() {
  const ims = (name) => { const n = scene.getObjectByName(name); const out = []; n?.traverse((o) => { if (o.isInstancedMesh) out.push(o); }); return out; };
  const hOf = (list) => { const b = new THREE.Box3(); for (const m of list) { m.geometry.computeBoundingBox(); b.union(m.geometry.boundingBox); } return b; };
  const tpl = ims('S_sakura_sakura_d');
  if (!tpl.length) return;
  const tb = hOf(tpl), th = tb.max.y - tb.min.y;
  const M = new THREE.Matrix4(), S2 = new THREE.Matrix4();
  for (const nm of ['S_sakura_sakura_a', 'S_sakura_sakura_b', 'S_sakura_sakura_c']) {
    const src = ims(nm);
    if (!src.length) continue;
    const sb = hOf(src), k = (sb.max.y - sb.min.y) / th * 1.05;
    S2.makeScale(k, k, k);
    const ref = src[0], n = ref.count;
    for (const t of tpl) {
      const im = new THREE.InstancedMesh(t.geometry, t.material, n);
      for (let i = 0; i < n; i++) { ref.getMatrixAt(i, M); im.setMatrixAt(i, M.clone().multiply(S2)); }
      im.castShadow = true; im.receiveShadow = true;
      ref.parent.add(im);
      im.position.copy(ref.position); im.quaternion.copy(ref.quaternion); im.scale.copy(ref.scale);
    }
    for (const m of src) m.visible = false;
  }
}

function applyStyle(st) {
  // 天空球換成手繪天空
  scene.traverse((o) => {
    if (o.isMesh && o.material.isShaderMaterial && o.material.uniforms.top && o.geometry.parameters?.radius === 2400) {
      const u = {
        zenith: { value: new THREE.Color(st.sky.zenith) }, mid: { value: new THREE.Color(st.sky.mid) }, horizon: { value: new THREE.Color(st.sky.horizon) },
        cloud: { value: new THREE.Color(st.sky.cloud) }, shade: { value: new THREE.Color(st.sky.shade) }, sunCol: { value: new THREE.Color(st.sky.sun) },
        sunDir: { value: new THREE.Vector3(...st.theme.sunDir) }, cov: { value: st.sky.cov }, scale: { value: st.sky.scale }, stretch: { value: st.sky.stretch },
      };
      o.material = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: u,
        vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
        fragmentShader: SKY_FRAG });
    }
  });
  scene.fog.color.set(st.sky.horizon);
  // 模型裡的山、雲、燈籠
  scene.traverse((o) => {
    if (!o.isMesh) return;
    const nm = o.material.name || '';
    // 模型裡的角錐山拿掉，改用下面的剪影山
    if (/^Mountain/.test(nm)) o.visible = false;
    if (nm === 'Cloud') o.visible = st.modelClouds;
    if (nm === 'P_JpLanternGlow' && st.lantern) o.material.emissiveIntensity = st.lantern;
  });
  // 遠景剪影山：兩圈，近的高、遠的矮，底部融進地平線色
  let minX = 1e9, maxX = -1e9, minZ = 1e9, maxZ = -1e9;
  for (let i = 0; i < track.n; i++) { minX = Math.min(minX, track.x[i]); maxX = Math.max(maxX, track.x[i]); minZ = Math.min(minZ, track.z[i]); maxZ = Math.max(maxZ, track.z[i]); }
  const cx = (minX + maxX) / 2, cz = (minZ + maxZ) / 2, rad = Math.hypot(maxX - minX, maxZ - minZ) / 2;
  // 一維脊狀雜訊（山脊尖、山谷圓）
  const rng = (seed) => { let x = seed * 9301 + 49297; return () => ((x = (x * 9301 + 49297) % 233280) / 233280); };
  function ridge1(seed) {
    const r = rng(seed), oct = [8, 19, 41].map((f) => ({ f, v: Array.from({ length: f }, r) }));
    return (u) => {
      let s = 0, a = 1, tot = 0;
      for (const o of oct) {
        const x = u * o.f, i = Math.floor(x), t = x - i, k = t * t * (3 - 2 * t);
        const n = o.v[i % o.f] * (1 - k) + o.v[(i + 1) % o.f] * k;
        s += a * (1 - Math.abs(n * 2 - 1)); tot += a; a *= 0.45;
      }
      return s / tot;
    };
  }
  const layers = [
    { r: rad + 600, hgt: 380, col: st.ridge[0], seed: 3 },
    { r: rad + 1100, hgt: 560, col: st.ridge[1], seed: 11 },
  ];
  const hz = new THREE.Color(st.sky.horizon);
  for (const L of layers) {
    const N = 720, pos = [], col = [], idx = [];
    const top = new THREE.Color(L.col), bot = top.clone().lerp(hz, 0.7);
    const f = ridge1(L.seed);
    for (let i = 0; i <= N; i++) {
      const a = (i / N) * Math.PI * 2;
      const n = f(i / N);
      const y = 20 + L.hgt * Math.pow(n, 1.8);
      const x = cx + Math.cos(a) * L.r, z = cz + Math.sin(a) * L.r;
      pos.push(x, -60, z, x, y, z);
      col.push(bot.r, bot.g, bot.b, top.r, top.g, top.b);
      if (i < N) { const k = i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.setIndex(idx);
    const m = new THREE.MeshBasicMaterial({ vertexColors: true, fog: false, side: THREE.DoubleSide });
    const mesh = new THREE.Mesh(g, m);
    mesh.renderOrder = -0.5;
    scene.add(mesh);
  }
  const gr = st.grade;
  grade.uniforms.sat.value = gr.sat; grade.uniforms.contrast.value = gr.contrast; grade.uniforms.vignette.value = gr.vignette;
  grade.uniforms.lift.value.set(...gr.lift); grade.uniforms.gain.value.set(...gr.gain);
}

// ---------------------------------------------------------------- 車與鏡頭
const kart = world.makeKart();
function place(s, side = 0) {
  const L = track.length;
  const i = Math.round((((s % L) + L) % L) / track.step) % track.n;
  const tx = track.tx[i], tz = track.tz[i];
  const h = Math.atan2(tx, tz);
  const x = track.x[i] + tz * side, z = track.z[i] - tx * side, y = track.y[i];
  kart.group.position.set(x, y, z);
  kart.group.rotation.set(0, h, 0);
  const fx = Math.sin(h), fz = Math.cos(h);
  camera.position.set(x - fx * P.camDist, y + P.camHeight, z - fz * P.camDist);
  camera.lookAt(x + fx * P.camLookAhead, y + P.camLookHeight, z + fz * P.camLookAhead);
  camera.fov = P.fov + 3;
  camera.updateProjectionMatrix();
  for (let k = 0; k < 4; k++) world.update(1 / 60, 10, kart.group.position);
}

window.shot = async (s, name, side = 0) => {
  place(s, side);
  composer.render();
  const url = renderer.domElement.toDataURL('image/png');
  if (name) await fetch(`/save/${name}`, { method: 'POST', body: url });
  return name || 'rendered';
};
window.trackLength = track.length;
window.startS = track.startS;
msg.textContent = `${S ? S.name : '現況'}｜賽道長 ${track.length.toFixed(0)} m`;
window.ready = true;
await window.shot(track.startS + 30);

// ---------------------------------------------------------------- 模型比較（showroom）：同一套光、同一個角度，每個模型各拍一張
const gl = new GLTFLoader();
const glCache = new Map();
const loadG = (u) => { if (!glCache.has(u)) glCache.set(u, gl.loadAsync(u)); return glCache.get(u); };
// 綠葉貼圖改成櫻花粉：保留明暗與透明度，只換色相
function pinkify(mat, tint) {
  const m = mat.clone();
  const img = m.map && m.map.image;
  if (img) {
    const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
    const g = c.getContext('2d'); g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height), p = d.data, t = new THREE.Color(tint);
    let mx = 0.01; for (let i = 0; i < p.length; i += 4) if (p[i + 3] > 128) mx = Math.max(mx, (0.3 * p[i] + 0.59 * p[i + 1] + 0.11 * p[i + 2]) / 255);
    for (let i = 0; i < p.length; i += 4) {
      const L = (0.3 * p[i] + 0.59 * p[i + 1] + 0.11 * p[i + 2]) / 255 / mx, k = 0.62 + L * 0.45;
      p[i] = Math.min(255, t.r * 255 * k); p[i + 1] = Math.min(255, t.g * 255 * k); p[i + 2] = Math.min(255, t.b * 255 * k);
    }
    g.putImageData(d, 0, 0);
    const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.flipY = m.map.flipY; tex.wrapS = m.map.wrapS; tex.wrapT = m.map.wrapT;
    m.map = tex; m.color.set('#ffffff'); m.emissive = new THREE.Color('#ffffff'); m.emissiveMap = tex; m.emissiveIntensity = 0.45; m.side = THREE.DoubleSide;
  } else m.color.set(tint);
  return m;
}
let stage = null, ground = null, showItem = null;
window.showroom = async (item, name) => {
  if (!stage) {
    scene.traverse((o) => { if (o.isMesh && o.parent && o !== ground && !kart.group.getObjectById(o.id) && o.geometry.parameters?.radius !== 2400 && !o.material.vertexColors) o.visible = false; });
    kart.group.visible = false;
    const i = Math.round(565 / track.step);
    stage = new THREE.Vector3(track.x[i], track.y[i], track.z[i]);
    ground = new THREE.Mesh(new THREE.CircleGeometry(80, 48).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: (S ? S.theme.ground.base : '#7ccf52'), roughness: 1 }));
    ground.position.copy(stage); ground.receiveShadow = true; scene.add(ground);
  }
  if (showItem) scene.remove(showItem);
  const g = await loadG(item.url);
  let src = g.scene;
  if (item.node) src = g.scene.getObjectByName(item.node);
  const obj = src.clone(true);
  obj.position.set(0, 0, 0); obj.rotation.set(0, item.rot || 0, 0); obj.scale.set(1, 1, 1);
  obj.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    if (item.pink) o.material = (Array.isArray(o.material) ? o.material : [o.material]).map((m) => (item.pink.test(m.name) ? pinkify(m, item.tint || '#ffb7d0') : m))[0];
    const ms = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of ms) if (m.isMeshStandardMaterial && m.metalness > 0.5) m.metalness = 0;
  });
  const holder = new THREE.Group(); holder.add(obj);
  let box = new THREE.Box3().setFromObject(holder);
  const s = item.h / (box.max.y - box.min.y);
  holder.scale.setScalar(s);
  box = new THREE.Box3().setFromObject(holder);
  const c = box.getCenter(new THREE.Vector3());
  holder.position.set(stage.x - c.x, stage.y - box.min.y, stage.z - c.z);
  scene.add(holder); showItem = holder;
  const sz = box.getSize(new THREE.Vector3()), R = Math.max(sz.x, sz.y, sz.z);
  const az = 0.75, el = 0.28, dist = R * 1.55;
  camera.fov = 45; camera.updateProjectionMatrix();
  camera.position.set(stage.x + Math.sin(az) * Math.cos(el) * dist, stage.y + sz.y * 0.45 + Math.sin(el) * dist, stage.z + Math.cos(az) * Math.cos(el) * dist);
  camera.lookAt(stage.x, stage.y + sz.y * 0.45, stage.z);
  for (let k = 0; k < 4; k++) world.update(1 / 60, 10, stage);
  composer.render();
  const url = renderer.domElement.toDataURL('image/png');
  if (name) await fetch(`/save/${name}`, { method: 'POST', body: url });
  return name;
};