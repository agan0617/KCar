// 各主題的天空、霧、燈光與地面／路面紋理顏色（模型本身的顏色在 Blender 腳本的 THEMES）。
// env：環境光照強度；exposure：曝光；bloom：[強度, 半徑, 門檻]（高畫質才有泛光）
// 天空圖：assets/sky/<主題 id>.jpg，卡通天空，全部由 tools/art/make_sky.py 用程式畫（不用照片）。兩邊要一起改：
//   horizon＝天空圖地平線的顏色（腳本 grad 的仰角 0；霧也用它，遠景才會融進天空）；skyTop＝天空圖中段的顏色（沒有天空圖時的漸層備用）；
//   sunDir＝陽光方向，方位跟天空圖的太陽一致（陰影才對得上；天空的太陽太低時燈光抬高到 25～30 度，免得地面整片變暗）；skyGain：天空亮度倍率
// mountainFog（選用）：遠山（材質名 Mountain 開頭）吃霧的比例；不寫＝1（跟其他東西一樣），0.35＝只吃 35%，山才留得住自己的顏色。霧色與霧距離不受影響
// ground.tex：地面照片細節圖（assets/tex/<名稱>.jpg，Poly Haven CC0；乘上 base 與 Blender 頂點色）；
//   tex2：頂點色不偏綠的地方（磨損帶、沙土）換用的第二張；沒寫 tex 就用程式畫的紋理（ground.dots）

export const THEMES = {
  // 天空：晴天，白雲
  hills: {
    env: 0.6, exposure: 1.0, bloom: [0.3, 0.4, 1.0],
    skyTop: '#60b6f4', horizon: '#c9ecfb', fog: [380, 1500],
    hemi: ['#e4f4ff', '#6f9f4a', 1.4], sun: ['#fff6e0', 2.8], sunDir: [-0.56, 0.74, 0.37],
    ground: { base: '#7ccf52', dots: ['rgba(90,170,60,0.55)', 'rgba(150,220,95,0.5)', 'rgba(70,140,50,0.6)'], blade: true, tex: 'grass', tex2: 'dirt' },
    road: { base: '#6a7080', speck: [90, 140], edge: '#f4f4f4', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：大晴天，鮮豔的藍，少量白雲
  beach: {
    env: 0.6, exposure: 1.0, bloom: [0.3, 0.4, 1.0],
    skyTop: '#41abf5', horizon: '#c4f0fb', fog: [480, 1900], mountainFog: 0.35,
    hemi: ['#e6f7ff', '#e2cf9a', 1.45], sun: ['#fff5dc', 2.9], sunDir: [0.55, 0.68, 0.48],
    ground: { base: '#f0d595', dots: ['rgba(255,240,200,0.6)', 'rgba(215,180,110,0.5)', 'rgba(250,225,160,0.5)'], tex: 'sand' },
    road: { base: '#757b88', speck: [100, 150], edge: '#ffffff', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：晴天，地平線是暖色的沙塵
  desert: {
    env: 0.6, exposure: 1.0, bloom: [0.3, 0.4, 1.0],
    skyTop: '#9acee8', horizon: '#fbe3b8', fog: [360, 1500],
    hemi: ['#fff0dc', '#c98a52', 1.35], sun: ['#fff0d0', 2.9], sunDir: [-0.69, 0.68, -0.23],
    ground: { base: '#e2a865', dots: ['rgba(240,190,120,0.6)', 'rgba(190,130,70,0.5)', 'rgba(255,215,160,0.45)'], tex: 'sand' },
    road: { base: '#7c7068', speck: [105, 150], edge: '#fff3e0', center: 'rgba(255,230,180,0.85)' },
  },
  // 天空：陰天＝下雪天：雲層厚、看不到太陽；天空光強，陰影淡
  snow: {
    env: 0.8, exposure: 1.12, bloom: [0.25, 0.4, 1.05],
    skyTop: '#c3d9f2', horizon: '#dfeaf6', fog: [260, 1200], mountainFog: 0.35,
    hemi: ['#f0f6ff', '#cfdcee', 1.7], sun: ['#f6f9ff', 1.9], sunDir: [0.3, 0.8, -0.5],
    ground: { base: '#f2f6fb', dots: ['rgba(210,225,245,0.7)', 'rgba(255,255,255,0.8)', 'rgba(190,210,235,0.5)'], tex: 'snow' },
    road: { base: '#5d6472', speck: [85, 130], edge: '#ffffff', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：深藍紫夜空＋星星，地平線紫紅色的城市光
  city: {
    env: 1.1, exposure: 1.12, bloom: [0.6, 0.4, 0.95],
    night: true,
    skyTop: '#49299d', horizon: '#a83aa4', fog: [220, 950],
    hemi: ['#8a86e0', '#2a2144', 1.15], sun: ['#c0b8ff', 1.15], sunDir: [0.3, 1, 0.6],
    ground: { base: '#3b404c', dots: ['rgba(70,76,92,0.7)', 'rgba(40,44,54,0.6)', 'rgba(90,96,110,0.4)'], tex: 'pavement' },
    road: { base: '#3f4350', speck: [55, 95], edge: '#f4f4f4', center: 'rgba(255,214,0,0.9)' },
  },
  // 天空：火燒雲：紅天，雲被熔岩映成橘紅
  volcano: {
    env: 0.75, exposure: 1.1, bloom: [0.65, 0.4, 0.92],
    skyTop: '#cd3539', horizon: '#ff8a3c', fog: [230, 1100],
    hemi: ['#ffb890', '#5a2c28', 1.5], sun: ['#ffc08a', 2.5], sunDir: [0.5, 0.8, 0.2],
    ground: { base: '#3d3436', dots: ['rgba(30,24,26,0.7)', 'rgba(80,66,68,0.5)', 'rgba(120,50,30,0.35)'], tex: 'ash' },
    road: { base: '#4a4446', speck: [60, 100], edge: '#ffccbc', center: 'rgba(255,140,60,0.9)' },
  },
  // 天空：傍晚：藍天往地平線轉暖，雲帶金色與粉色；陽光偏暖
  sakura: {
    env: 0.65, exposure: 1.0, bloom: [0.3, 0.4, 1.0],
    skyTop: '#bbbff0', horizon: '#ffd9b8', fog: [380, 1500], mountainFog: 0.35,
    hemi: ['#ffeef6', '#9cc874', 1.45], sun: ['#ffe0bc', 2.9], sunDir: [0.73, 0.5, 0.46],
    // 草地上散著粉紅、白色的落花（照片材質模式下沒有）
    ground: { base: '#9ccc65', dots: ['rgba(110,170,70,0.55)', 'rgba(255,170,205,0.8)', 'rgba(255,236,244,0.85)'], tex: 'grass', tex2: 'dirt' },
    road: { base: '#6e6a76', speck: [95, 140], edge: '#ffffff', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：秋天的藍天，地平線偏暖白
  autumn: {
    env: 0.6, exposure: 1.08, bloom: [0.3, 0.4, 1.0],
    skyTop: '#84c8ee', horizon: '#fbf0d8', fog: [340, 1400], mountainFog: 0.35,
    hemi: ['#fff2e0', '#a8854a', 1.5], sun: ['#ffe6bc', 3.1], sunDir: [-0.65, 0.62, 0.45],
    // 乾草地上的紅、橘落葉
    ground: { base: '#b39b4c', dots: ['rgba(205,85,40,0.6)', 'rgba(235,150,40,0.6)', 'rgba(140,110,50,0.5)'], tex: 'leaves' },
    road: { base: '#6a6560', speck: [95, 140], edge: '#fff3e0', center: 'rgba(255,235,200,0.85)' },
  },
  // ---- 3.0 長賽道的 look（layout 的 look 欄位）：沿用某個主題的物件，換這裡的天空與光線；天空圖檔名＝look id
  // 天空：斷崖海岸：午後，白雲比 beach 多
  coast: {
    env: 0.6, exposure: 1.0, bloom: [0.3, 0.4, 1.0],
    skyTop: '#5fafed', horizon: '#d3edf6', fog: [520, 2200], mountainFog: 0.35,
    hemi: ['#ecf7ff', '#cfc08e', 1.4], sun: ['#fff1dc', 2.8], sunDir: [0.62, 0.62, 0.48],
    ground: { base: '#d9c48a', dots: ['rgba(255,240,200,0.6)', 'rgba(200,170,110,0.5)', 'rgba(150,170,90,0.45)'], tex: 'sand' },
    road: { base: '#727884', speck: [100, 150], edge: '#ffffff', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：雪峰速降：高山的深藍天空
  alpine: {
    env: 0.75, exposure: 1.0, bloom: [0.25, 0.4, 1.05],
    skyTop: '#4193eb', horizon: '#cdeefd', fog: [520, 2200],
    hemi: ['#eef6ff', '#c3d2e6', 1.45], sun: ['#fffaf0', 2.6], sunDir: [-0.42, 0.82, 0.38],
    ground: { base: '#f2f6fb', dots: ['rgba(210,225,245,0.7)', 'rgba(255,255,255,0.8)', 'rgba(190,210,235,0.5)'], tex: 'snow' },
    road: { base: '#5d6472', speck: [85, 130], edge: '#ffffff', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：雲海絕嶺：清晨，太陽剛出來，地平線一圈雲海
  summit: {
    env: 0.65, exposure: 1.0, bloom: [0.4, 0.45, 0.92],
    skyTop: '#dcabd7', horizon: '#ffd2a0', fog: [480, 2100],
    hemi: ['#f0e6ff', '#86a45e', 1.5], sun: ['#ffd8a8', 2.8], sunDir: [0.72, 0.42, 0.3],
    ground: { base: '#86b85a', dots: ['rgba(100,150,70,0.55)', 'rgba(150,200,100,0.5)', 'rgba(120,110,90,0.5)'], blade: true, tex: 'grass', tex2: 'dirt' },
    road: { base: '#676d7a', speck: [90, 140], edge: '#f4f4f4', center: 'rgba(255,255,255,0.85)' },
  },
  // 天空：粉紫色的糖果天空
  candy: {
    env: 0.65, exposure: 1.0, bloom: [0.32, 0.4, 1.0],
    skyTop: '#d8b7f2', horizon: '#ffdcee', fog: [420, 1600],
    hemi: ['#fff0fa', '#f6b6d6', 1.4], sun: ['#fff8f0', 2.4], sunDir: [0.4, 0.74, 0.54],
    // 粉紅糖霜上撒彩色糖粒（沒有合適的照片材質，維持程式畫的）
    ground: { base: '#ffdff0', dots: ['rgba(255,160,205,0.55)', 'rgba(140,230,200,0.65)', 'rgba(140,190,255,0.7)'] },
    road: { base: '#7a5f78', speck: [110, 160], edge: '#ffffff', center: 'rgba(255,220,240,0.9)' },
  },
  // 天空：深藍夜空＋月亮與星星
  harbor: {
    env: 1.1, exposure: 1.12, bloom: [0.6, 0.4, 0.95],
    night: true,
    skyTop: '#27489f', horizon: '#4f7cb4', fog: [240, 1100],
    hemi: ['#86a0e0', '#1c2740', 1.15], sun: ['#d0dcff', 1.2], sunDir: [-0.46, 0.68, 0.57],
    ground: { base: '#454a55', dots: ['rgba(70,76,90,0.7)', 'rgba(38,42,52,0.6)', 'rgba(95,100,112,0.4)'], tex: 'pavement' },
    road: { base: '#3c404c', speck: [55, 95], edge: '#f4f4f4', center: 'rgba(255,214,0,0.9)' },
  },
};
