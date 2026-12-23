// 在 Node 跑真的 js/main.js（不開瀏覽器）：物理、鏡頭、HUD、風線、模糊都是遊戲自己的程式，
// 只把「真的要顯示卡或網頁」的部分換成假的：three 的 renderer 與後製、PixiJS、3D 場景（world.js）、DOM。
// 畫面好不好看這裡看不到；看得到的是「東西在螢幕哪裡、有沒有顯示、模糊開多強」。
import { registerHooks } from 'node:module';
import { fileURLToPath } from 'node:url';
import { readTrackData } from '../server/load_track.mjs';

const at = (p) => new URL(`../${p}`, import.meta.url).href;
const js = (source) => ({ format: 'module', source, shortCircuit: true });

const FAKES = {
  three: `export * from '${at('lib/three/three.module.js')}';
    export class WebGLRenderer { constructor() { this.shadowMap = {}; } setPixelRatio() {} getPixelRatio() { return 1; } setSize() {} render() {} }
    export class WebGLRenderTarget {}`,
  // 後製：只留各道的開關與參數
  post: `export class EffectComposer { constructor() { this.passes = globalThis.__kcar.passes = []; } addPass(p) { this.passes.push(p); } setPixelRatio() {} setSize() {} dispose() {} render() {} }
    export class ShaderPass { constructor(s) { this.enabled = true; this.uniforms = Object.fromEntries(Object.entries(s.uniforms).map(([k, v]) => [k, { value: v.value }])); } }
    export class RenderPass {} export class OutputPass {} export class UnrealBloomPass {}`,
  pixi: `class Pt { constructor(v) { this.x = this.y = v; } set(x, y = x) { this.x = x; this.y = y; } }
    export class Container {
      constructor() { this.children = []; this.position = new Pt(0); this.scale = new Pt(1); this.visible = true; this.alpha = 1; this.handlers = {}; }
      get x() { return this.position.x; } set x(v) { this.position.x = v; }
      get y() { return this.position.y; } set y(v) { this.position.y = v; }
      addChild(...c) { for (const o of c) { o.parent = this; this.children.push(o); } return c[0]; }
      removeChildren() { return this.children.splice(0); }
      destroy() { this.destroyed = true; if (this.parent) this.parent.children = this.parent.children.filter((o) => o !== this); }
      on(e, f) { this.handlers[e] = f; return this; }
    }
    export class Graphics extends Container {
      constructor() { super(); this.ops = 0; }
      clear() { this.ops = 0; return this; }
    }
    for (const m of ['rect', 'roundRect', 'circle', 'poly', 'moveTo', 'lineTo', 'closePath', 'fill', 'stroke']) Graphics.prototype[m] = function () { this.ops++; return this; };
    export class TextStyle { constructor(o) { Object.assign(this, o); } }
    export class Text extends Container {
      constructor({ text, style }) { super(); this.text = text; this.style = style; this.anchor = new Pt(0); }
      get width() { return [...this.text].reduce((w, c) => w + (c.charCodeAt(0) < 256 ? 0.6 : 1), 0) * this.style.fontSize * this.scale.x; }
      get height() { return this.style.fontSize * 1.4 * this.scale.y; }
    }
    export class Application {
      constructor() { this.stage = new Container(); this.screen = globalThis.__kcar.screen; this.canvas = document.createElement('canvas'); globalThis.__kcar.stage = this.stage; }
      async init() {} resize() {} render() {}
    }`,
  world: 'export const createWorld = async () => globalThis.__kcar.makeWorld();',
};

registerHooks({
  resolve(spec, ctx, next) {
    if (spec === 'three') return { url: 'fake:three', shortCircuit: true };
    if (spec === 'pixi.js') return { url: 'fake:pixi', shortCircuit: true };
    if (spec.startsWith('three/addons/postprocessing/')) return { url: 'fake:post', shortCircuit: true };
    if (spec === './world.js') return { url: 'fake:world', shortCircuit: true };
    return next(spec, ctx);
  },
  load(url, ctx, next) { return url.startsWith('fake:') ? js(FAKES[url.slice(5)]) : next(url, ctx); },
});

/** 什麼都接得住的假 DOM 物件：沒設過的屬性是另一個假物件，設過的照記 */
function fake() {
  const own = new Map([['then', undefined], [Symbol.toPrimitive, () => ''], [Symbol.iterator, function* () {}]]);
  return new Proxy(function () {}, {
    get(t, p) { if (!own.has(p)) own.set(p, fake()); return own.get(p); },
    set(t, p, v) { own.set(p, v); return true; },
    apply: () => fake(),
    construct: () => fake(),
  });
}

function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

/** 開遊戲（一個測試檔只能開一次，main.js 載入就會跑）；回傳操作遊戲用的函式 */
export async function openGame({ w = 1280, h = 720, track = 'sakura' } = {}) {
  const shared = (globalThis.__kcar = { screen: { width: w, height: h } });
  const listeners = {};
  let raf = null, now = 1000;
  const g = globalThis;
  Math.random = rng(1); // 起步噴、震動、風線的亂數固定下來
  Object.defineProperty(performance, 'now', { value: () => now, configurable: true });
  Object.assign(g, {
    window: g, innerWidth: w, innerHeight: h, devicePixelRatio: 1,
    location: { hash: '', pathname: '/', search: '', protocol: 'http:', host: 'localhost' },
    matchMedia: () => ({ matches: false }),
    addEventListener: (e, f) => (listeners[e] ||= []).push(f),
    removeEventListener: () => {},
    requestAnimationFrame: (f) => { raf = f; return 1; },
    document: fake(),
  });
  const kept = new Map([['kcar.track', JSON.stringify(track)]]);
  Object.defineProperty(g, 'localStorage', { value: { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v) }, configurable: true });
  const THREE = await import('three');
  shared.makeWorld = () => {
    const scene = new THREE.Scene();
    shared.scene = scene;
    return {
      scene, theme: {}, setQuality() {}, update() {},
      loadTrack: async (id) => readTrackData(fileURLToPath(new URL('..', import.meta.url)), id),
      makeKart() {
        const group = new THREE.Group(), model = new THREE.Group();
        group.rotation.order = 'YXZ';
        group.add(model);
        const part = (x, y, z) => { const o = new THREE.Object3D(); o.position.set(x, y, z); model.add(o); return o; };
        const wheels = [[0.7, 0.3, 0.9], [-0.7, 0.3, 0.9], [0.7, 0.3, -0.9], [-0.7, 0.3, -0.9]].map((p) => part(...p));
        scene.add(group);
        return { group, parts: { model, driver: part(0, 1, 0), wheels, exhaust: [part(0.235, 0.475, -1.49), part(-0.235, 0.475, -1.49)] }, roll: 0, lean: 0, spin: 0 };
      },
    };
  };
  // 鏡頭在 main() 裡，外面拿不到：記住最後一個建立的透視鏡頭
  const { Hud } = await import('../js/hud.js');
  const { AutoDriver } = await import('../js/bot.js');
  let hud = null;
  const create = Hud.create;
  Hud.create = async (...a) => (hud = await create.apply(Hud, a));
  const upm = THREE.PerspectiveCamera.prototype.updateProjectionMatrix;
  let camera = null;
  THREE.PerspectiveCamera.prototype.updateProjectionMatrix = function () { camera = this; return upm.call(this); };
  await import('../js/main.js');
  for (let i = 0; i < 1000 && !g.KR; i++) await new Promise((r) => setTimeout(r, 5));
  if (!g.KR) throw new Error('遊戲沒有載入完成');
  const KR = g.KR;

  const game = {
    KR, G: KR.G, hud, THREE,
    get camera() { return camera; },
    /** 走 n 幀（60fps），每幀後呼叫 each；each 回傳 true 就停 */
    frames(n, each = null) {
      for (let i = 0; i < n; i++) {
        now += 1000 / 60;
        const f = raf;
        raf = null;
        f(now);
        if (each && each()) return true;
      }
      return false;
    },
    key(code) {
      for (const type of ['keydown', 'keyup']) for (const f of listeners[type] || []) f({ code, preventDefault() {}, stopPropagation() {}, stopImmediatePropagation() {} });
    },
    /** 按畫面上寫著 label 的按鈕（首頁、暫停、成績） */
    tap(label) {
      const b = hud.overlay.children.find((c) => c.handlers.pointertap && c.children.some((t) => t.text === label));
      if (!b) throw new Error(`畫面上沒有「${label}」按鈕`);
      b.handlers.pointertap({ stopPropagation() {} });
    },
    /** 開一場，玩家交給自動駕駛 */
    start(mode = 'race') {
      KR.start(mode);
      const p = KR.G.race.player;
      p.driver = new AutoDriver(p.kart, {}, rng(7));
    },
    resize(W, H) {
      Object.assign(shared.screen, { width: W, height: H });
      g.innerWidth = W;
      g.innerHeight = H;
      for (const f of listeners.resize || []) f();
    },
    async selectTrack(id) { await KR.select(id); },
    zoomBlur: () => shared.passes.find((p) => p.uniforms && p.uniforms.strength),
    wind: () => shared.scene.children.find((o) => o.isLineSegments),
    /** 玩家車上的一點（車身座標）在螢幕上的位置 */
    project(x, y, z) {
      const body = shared.scene.children.filter((o) => o.isGroup)[0].children[0];
      body.updateWorldMatrix(true, false);
      camera.updateMatrixWorld();
      const v = new THREE.Vector3(x, y, z).applyMatrix4(body.matrixWorld).project(camera);
      return [(v.x + 1) / 2 * g.innerWidth, (1 - v.y) / 2 * g.innerHeight];
    },
  };
  return game;
}
