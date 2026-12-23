// 卡丁車模型的材質：Blender 匯出的材質 → 遊戲用材質，以及對手換色。
// 陰影（AO）由 tools/blender/build_kart.py 烘在頂點色（COLOR_0），材質要開 vertexColors 才會乘上去；
// 換色只改材質的 color，頂點色照樣乘，所以換色後陰影還在。這支不碰 DOM，測試直接在 Node 載入。
import * as THREE from 'three';

// 換色用：卡丁車材質名稱 → 對手設定的欄位、明暗倍率（同一個顏色的深色區用）
export const RECOLOR = {
  KartRed: ['kart', 1], Hoodie: ['hoodie', 1], ShibaFur: ['fur', 1], ShibaFurDark: ['fur', 0.55], ShibaCream: ['cream', 1],
};

// 車身烤漆：亮面＋透明漆層
export const PAINT = new Set(['KartRed', 'KartWhite', 'KartYellow', 'HeadphoneAccent']);

// three 的陰影邊緣每個像素用不同角度取樣（interleavedGradientNoise），落在平滑的烤漆上近看是一片細點紋；
// 車子的材質改成固定角度，影子邊緣一樣柔、沒有雜點。Material.clone() 不會帶 onBeforeCompile，複製後要再套一次
const PHI = 'interleavedGradientNoise( gl_FragCoord.xy ) * PI2';
const steadyShadow = (sh) => {
  sh.fragmentShader = sh.fragmentShader.replace('#include <shadowmap_pars_fragment>', THREE.ShaderChunk.shadowmap_pars_fragment.replaceAll(PHI, '0.0'));
};
export function smoothShadow(m) {
  m.onBeforeCompile = steadyShadow;
  return m;
}

export function paintMaterial(m) {
  const out = new THREE.MeshPhysicalMaterial({
    color: m.color, roughness: 0.32, metalness: 0.05, clearcoat: 1, clearcoatRoughness: 0.08, vertexColors: m.vertexColors,
  });
  out.name = m.name;
  return out;
}

const eachMaterial = (model, fn) => model.traverse((o) => {
  if (o.isMesh) o.material = Array.isArray(o.material) ? o.material.map(fn) : fn(o.material);
});

/** 剛載入的模型換成遊戲用材質（同一個材質只換一次，共用） */
export function prepareKart(model) {
  const done = new Map();
  eachMaterial(model, (m) => {
    if (!done.has(m)) done.set(m, smoothShadow(PAINT.has(m.name) ? paintMaterial(m) : m));
    return done.get(m);
  });
  model.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return model;
}

/** colors：對手設定（kart/hoodie/fur/cream）；沒給的部分維持 Komugi 原色 */
export function recolorKart(model, colors) {
  const own = new Map();
  eachMaterial(model, (m) => {
    const [key, k] = RECOLOR[m.name] || [];
    if (!key || !colors[key]) return m;
    if (!own.has(m)) { const c = smoothShadow(m.clone()); c.color.set(colors[key]).multiplyScalar(k); own.set(m, c); }
    return own.get(m);
  });
  return model;
}
