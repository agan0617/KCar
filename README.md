# KCar

抓進彎時機、控甩尾角度的卡丁車競速遊戲。網頁版：<https://agan0617.github.io/KCar/>（Android App 外殼在 [KCarApp](https://github.com/agan0617/KCarApp)）

十條賽道、四種模式：**競賽**（對 3 位電腦車手 Mochi、Azuki、Kinako）、**計時賽**、**自由練習**、**多人連線**（最多 4 人，空位電腦補；server 架在自己的電腦，見〈多人連線〉）。一圈 2.2 km 以下的賽道跑 3 圈，3 km 以上的長賽道跑 2 圈。

| 賽道 | 難度 | 一圈 | 主題 | 特色 |
|---|---|---|---|---|
| 椰林海灘 | ★ | 1.7 km | 熱帶海島 | 繞著小島跑一圈：海岸傾斜掃彎（衝出去就掉進海裡）、水上木棧道、繞燈塔的大甩尾、飛越小溪的跳台、穿過椰林的沙地捷徑 |
| 櫻花古都 | ★★ | 1.8 km | 春天和風 | 甩尾天堂：四個半徑不同的長甩彎、S 彎練換向甩；8 字路線先從城下河邊穿過、再從拱橋上跨回來；千本鳥居、五重塔、神社參道捷徑 |
| 斷崖海岸 | ★★★ | 3.1 km | 海岸懸崖（午後） | 8 字形：懸崖邊爬坡 S 彎與海蝕洞、海角燈塔 180° 大甩、三連下坡髮夾、從高處棧橋跨過起跑直線、飛越海灣的跳台、漁村直角巷 |
| 雪國山道 | ★★★ | 2.1 km | 雪山 | 之字爬坡兩個髮夾彎、山頂盲彎接大跳台、傾斜的下山掃彎、穿山冰隧道；橫越結冰湖的捷徑 |
| 楓紅峽谷 | ★★★ | 3.5 km | 秋天峽谷 | 溪邊高速掃彎、三連髮夾爬上斷崖、從 58 m 高的吊橋跨過溪邊路、瀑布下坡、岩洞、飛越溪流 |
| 霓虹夜城 | ★★★★ | 1.9 km | 夜晚城市 | 270° 圓環匝道爬上高架、8 字立體交叉、直角街區與直角 S 彎、下坡大直線接急彎、地下道；窄巷捷徑 |
| 天際高架 | ★★★★ | 3.7 km | 夜晚城市高架 | 720° 螺旋匝道、六處立體交叉、34 m 高架上的直角連續彎、大樓之間的跳台、360° 下坡螺旋、地下隧道 |
| 雪峰速降 | ★★★★ | 4.1 km | 雪山（晴天） | 從 110 m 山頂一路高速下坡：傾斜彎、兩個滑雪跳台、冰洞、冰湖；再沿 1.5 圈露天螺旋高架與之字髮夾爬回山頂 |
| 熔岩火山 | ★★★★★ | 2.2 km | 火山 | 路窄、路旁就是熔岩：兩個飛越熔岩的跳台、連續髮夾彎爬上火山口、岩石拱橋、熔岩湖上的窄石橋捷徑 |
| 雲海絕嶺 | ★★★★★ | 4.4 km | 高山（清晨雲海） | 最長：五連髮夾山道、隧道、稜線與盲坡爬上 140 m 的雲海觀景台，飛越峽谷，傾斜掃彎衝下山，石拱橋跨回湖畔 |

電腦車手用跟玩家同一套物理，也會甩尾、點煞、放氮氣、走捷徑（走線越準越常走；熔岩火山的窄石橋、斷崖海岸的燈塔草坡小徑與漁村巷弄這三條不走），小噴跟玩家一樣自動；賽道越難，牠們甩尾角度控制得越好、走線越準；極速則是每條賽道分開調，另有輕微追趕機制（落後玩家太多會稍微加速）。

## 玩法

| 技巧 | 鍵盤（預設） | 觸控 |
|---|---|---|
| 油門 | 自動（按住煞車時不給油） | 自動 |
| 煞車 | K | 「煞」 |
| 轉向 | A D | ◀ ▶（手指可以在兩鍵間滑） |
| **甩尾** | J＋方向；甩尾中用方向鍵把角度留在綠區 | 按住「甩尾」＋方向 |
| **小噴** | 自動：放開甩尾時依甩尾分噴出一～三段 | 同左 |
| **點煞** | 甩尾中短按 K | 甩尾中點「煞」 |
| **氮氣** | 空白鍵 | 「氮氣」 |
| 起步噴 | 倒數 GO 的瞬間按氮氣鍵（空白鍵） | GO 的瞬間按「氮氣」 |
| 回到賽道／暫停／調參 | R／Esc 或 P／T | 右上暫停鈕 → 設定 → 操控調參 |

**按鍵可以自己改**：首頁右上「設定」或暫停選單「設定（按鍵／調參）」，每個動作可設兩個鍵，存在這台裝置。
首頁右上「操作說明」與暫停選單「操作說明」會照目前的按鍵顯示說明（定義在 [js/controls.js](js/controls.js)）。

**重播**：比完（單機、多人都算）成績頁按「重播」，從開跑前 1.5 秒開始重播剛才那場。
控制列可以暫停（空白鍵）、0.25～4 倍速、拖時間軸（← → 跳 5 秒）、換跟拍的車（↑ ↓），Esc 回成績頁。
只留最後一場、放在記憶體（一場約 1MB，重新整理就沒了）；做法在 [js/replay.js](js/replay.js)：比賽中每 1/30 秒記下每台車畫面要用的狀態，播放時內插。

- 甩尾中畫面下方有甩尾表：車身角度留在綠區（甜蜜區間 14°～38°）、在路面上、沒貼牆的時間累積成甩尾分。不按方向或往彎內壓都在綠區；只往外拉，角度太小會掉出綠區。點煞的代價是掉速：點煞時同時往外拉，指針還在綠區；不按方向或往彎內壓再點煞，角度太大會掉出綠區。進彎時機抓得準，整個彎都不用修正
- 放開甩尾時依甩尾分自動小噴：0.6 秒一段、1.1 秒二段、1.8 秒三段（甩尾表上的刻度）；擦牆時甩尾分減半，重撞牆就沒有小噴
- 在綠區甩尾時集氣，車速越快集越快；集滿一條得到一顆氮氣（最多兩顆）
- 按甩尾鍵車子先小跳一下。甩尾中抓地力變低：方向鍵控制車頭轉多快，路線慢半拍跟上——往彎內壓＝車頭甩得更開、路線跟著收緊（轉得更急），往外拉＝車身偏角變小、走大圈（比不甩尾還緩，長彎能一路甩完）。車頭有轉動慣性，要提早一點進甩。還不夠急就點煞（短按煞車），車頭再往內甩一截、掉一點速度
- 車子有重量：懸吊會隨加速、煞車、過彎、落地晃動；上坡掉速、下坡加速，坡頂衝太快會飛起來；撞牆會把車頭彈開
- 放開甩尾後是車頭轉回前進方向（回正），路線不會往彎心切；同時按反方向回正更快
- 開放路肩外的草地、沙地、雪地會大幅減速；捷徑多半是土路（小幅減速），要搭配小噴、氮氣或捷徑上的加速帶才划算
- 加速帶（路面上往前流動的箭頭）一碰就加速；跳台要有速度才飛得過缺口
- 掉進海、熔岩或跳台缺口，會在最後通過的路面重生（缺口前就移到缺口後）；撞牆會掉速、車頭被彈開

## 多人連線

最多 4 人同場（座位 0～3 依序是紅、藍、綠、紫四台車），空位由電腦補滿；server 架在自己的電腦上，不用 npm install。

```
node server/server.mjs                 # 或雙擊 server\start.bat；預設埠 8787
```

server 啟動時會列出網址：

- **這台電腦**：直接開 GitHub Pages 版，首頁「多人連線」的 Server 欄填 `localhost:8787`（或留空）
- **同網路的其他電腦、手機、KCar App**：Server 欄填那台的 IP（例如 `192.168.1.5`），會自動改開 server 供應的 `http://<IP>:8787/` 網頁並連上（server 同時供應遊戲網頁，版本一定對得上）；也可以直接用瀏覽器開那個網址。App 在 server 網頁上按返回鍵回線上版
- 第一次啟動 Windows 防火牆會問要不要讓 Node.js 連網，要勾「私人網路」，其他裝置才連得進來
- GitHub Pages 是 https，瀏覽器不准它連別台電腦的 `ws://`（只有 localhost 例外），所以才要轉去 server 給的 http 網址

流程：連線 → 開新房間（房主選賽道）或輸入 4 位數房號加入 → 房主按「開始比賽」→ 大家載完賽道一起倒數。
比完回房間可以再開一場。連線比賽一律用預設操控參數（調參面板關閉），成績不列入個人紀錄。

### 同步做法

參考貪食蛇 server（partygo-server-snake）的權威 server 路線，程式在 [js/net/](js/net/)：

| 部分 | 做法 |
|---|---|
| 權威 server | [server/server.mjs](server/server.mjs) 以固定 120Hz 跑整場比賽，物理就是這個 repo 的 `kart.js`（直接 import，不用移植，兩邊天生一致）。一房一個單寫者迴圈，計時用實際經過時間追（Windows 計時器不準，晚到就一次多跑幾步） |
| 上行 | client 每一步送一筆輸入（序號、方向、油門、煞車、甩尾、「剛按下」位元），一幀打包一次；server 不信 client 報的位置，輸入值也夾回合法範圍 |
| 下行 | 30Hz 快照：每台車的完整物理狀態＋當下按著的鍵＋這位玩家的輸入處理到第幾號（ack）＋排隊長度。慢連線丟舊保新（寫不出去就跳過這張快照） |
| 自己的車 | 本地預測：按下去立刻動。快照來了就回到 server 的狀態、把還沒確認的輸入重放一次（回滾重放） |
| 對手 | 不落後畫：用快照狀態＋當下按著的鍵、以同一套物理前推到跟自己同一時刻（車與車的碰撞也照算） |
| 平滑 | 回滾造成的位置跳動交給「顯示誤差」吸收、約 0.1 秒歸零（畫面、鏡頭、特效都讀吸收後的那份） |
| 時間微調 | server 那邊每位玩家的輸入排隊目標 4 筆（約 33ms 緩衝）；client 依回報的排隊長度把模擬快慢微調 ±3% |
| 斷線／掛機 | 誰在開這台車只看「這個座位有沒有真人連著、3 秒內有沒有送輸入」：沒有就電腦代駕，回來自動接回；離開房間的座位由電腦開完 |
| 結束 | 真人都完賽（或第一位真人完賽後 30 秒）就結算，沒跑完的用平均速度估時間 |

改了 `Kart.step()` 用到的欄位，要補進 `kart.js` 的 `STATE_KEYS`，不然快照帶不到、預測會一直被校正。

測同步：server 可以模擬網路（單向延遲、抖動、快照丟包），再用無頭測試開幾個假玩家（自動駕駛開自己預測的車）跑完一場，看回滾修正量：

```
node server/server.mjs --port 8799 --lag 40 --jitter 20 --loss 0.05
node tools/nettest.mjs 4 volcano 8799      # 人數、賽道、埠；設 NETDEBUG=1 印逐段細節
```

本機實測（2 人、椰林海灘）：無網路模擬時預測幾乎零修正；單向 40ms＋抖動 20ms 下平均修正約 1cm，偶爾 33～100cm（排隊被抖動吃空、時間軸錯開 1～3 步，由顯示誤差平滑掉）。

協議（JSON 文字訊框，`ws://<host>:8787/ws`；`/version` 回目前版本、房數、人數）：

| 方向 | type | 內容 |
|---|---|---|
| C→S | `hello` | 名字、遊戲版本、協議版本（版本不同會被拒，請重新整理） |
| C→S | `list`／`create`／`join`／`leave`／`track`／`start` | 房間清單、開房（賽道）、加入（房號）、離開、房主換賽道、房主開賽 |
| C→S | `loaded` | 賽道載好了 |
| C→S | `in` | 這一幀的輸入：`[[序號, 方向, 油門, 煞車, 甩尾, 剛按下位元], …]` |
| C→S／S→C | `ping`／`pong` | 量延遲 |
| S→C | `welcome`／`rooms`／`room`／`error` | 連上、房間清單（在大廳才推）、房間狀態（每次變動整份重送）、錯誤 |
| S→C | `prep` | 開賽準備：賽道、圈數、四個座位（誰是真人） |
| S→C | `go` | 全員載好（或 15 秒），開始倒數；GO 在第 360 步 |
| S→C | `snap` | 快照（30Hz） |
| S→C | `result` | 結算：名次、時間、各圈 |

## 調操控手感

所有操控參數集中在 [js/tuning.js](js/tuning.js)。遊戲中按 **T**（或暫停選單「操控調參」）打開面板即時調，
存在這台裝置；調好按「複製參數」把有改動的值貼回來，再寫進 `tuning.js` 當預設值。

無頭模擬可以快速看參數合不合理：

```
node tools/sim.mjs tt                      # 每條賽道：每彎甩（顧／不顧甜蜜區間）vs 不甩尾的圈速與小噴段數
node tools/sim.mjs timing                  # 起甩提早／延後對總時間與小噴段數的影響
node tools/sim.mjs zigzag                  # 直線上左右連續短甩（蛇行）會不會比全油門快
node tools/sim.mjs race volcano 10         # 競賽：玩家自動駕駛（完美／普通）對電腦的名次分布、卡住重生、捷徑與跳台次數
node tools/sim.mjs race volcano 200 adj=1 # adj=1：玩家的極速也加上該賽道的極速調整值（不加是 1 倍）
node tools/sim.mjs tt sakura driftTurn=0.9 # 臨時改參數看效果
node tools/sim.mjs tt city sc=0           # sc=0／sc=1：自動駕駛不走／一定走捷徑
node tools/sim_walls.mjs summit race sc=1  # 完美自動駕駛在哪一段撞牆、重摔、掉落、卡住（race：跟電腦一起跑）
```

電腦強度在 [js/race.js](js/race.js) 的 `rivalSkill`（賽道難度 × 第幾位對手）；賽道難度用 [js/tracks.js](js/tracks.js) 的 `ai`（沒寫就是星等 `difficulty`，可以有小數），極速調整值用同一個檔的 `speedAdj`（沒寫就是 0，加在三位對手的極速倍率上）。電腦怎麼開在 [js/bot.js](js/bot.js)。

## 美術與建置

- 3D：three.js；2D 介面（首頁、HUD、觸控按鈕）：PixiJS，疊在 3D 畫布上
- **賽道**由 Blender 腳本 `tools/blender/build_track2.py` 依每條的 `tools/blender/<id>_layout.json` 產生（格式見 [TRACK_V2.md](tools/blender/TRACK_V2.md)、設計守則見 [TRACK_DESIGN.md](tools/blender/TRACK_DESIGN.md)）：逐點路寬與側傾、護牆可有可無、跳台缺口、加速帶、捷徑、立體交叉與高架（自動做橋與橋墩）、隧道、海與熔岩。同一份 layout 同時輸出模型 `assets/<id>.glb`、中心線 `assets/<id>_path.json`（圈數、名次、電腦走線、小地圖）、碰撞 `assets/<id>_col.json`（地面三角形＋護牆線段），三者永遠對得上
- **物理**用碰撞資料（[js/collision.js](js/collision.js)）：往下找車子高度以下最高的地面（橋上橋下分得開），地面種類決定減速、加速帶、重生；護牆是線段
- **場景物件庫**：`tools/blender/build_props.py` 把 CC0 素材（Kenney、Quaternius）整理成 `assets_src/props/<主題>.glb`（統一比例、修色、減面），日式物件（櫻花、鳥居、石燈籠、町家、神社）是程式畫的，五重塔是 AI 生成的（Flux 產參考圖、TRELLIS.2 轉 3D，原檔與提示詞放在素材目錄 `ai_gen\`）；產生器依主題撒（同一件物件共用 mesh），車開得到的範圍內的樹、石頭、房子會加碰撞。來源清單見 [assets_src/props/LICENSE.md](assets_src/props/LICENSE.md)
- **櫻花古都的場景**：蓬鬆的樹、町家、天守、看台、旗幟、大柴犬地標在 `tools/blender/sakura_kit.py`（明暗烘在頂點色），貼圖由 `tools/art/make_sakura_tex.py` 畫到 `assets_src/tex/`；整圈的路邊佈置與賽事字樣護牆寫在 `sakura_layout.json` 的 `dressing`（格式見 [TRACK_V2.md](tools/blender/TRACK_V2.md)）
- **椰林海灘的場景**：椰子樹、小攤、衝浪板、陽傘、花叢、大章魚地標在 `tools/blender/beach_kit.py`，共用的做法（烘明暗、招牌格子、看台、旗）沿用 `sakura_kit.py`（`use()` 換配色與貼圖）；貼圖由 `tools/art/make_beach_tex.py` 畫。起點到第一個彎的佈置寫在 `beach_layout.json` 的 `dressing`。原本就有的椰子樹、植物、陽傘只換造型，`beach.json` 記原本的尺寸，所以擺放與碰撞不變
- **斷崖海岸的場景**：雙燈塔起點門、大鯨魚、海鮮攤、漁網與木箱、漁村小屋與漁船在 `tools/blender/coast_kit.py`（物件庫 `assets_src/props/coast.glb`），外圍的懸崖與海在 `tools/blender/island_kit.py`，佈置寫在 `tools/tracks/coast.py` 的 `DRESSING`（改這支再重跑，不要手改 layout）
- **楓紅峽谷的場景**：抱橡果的大松鼠、原木起點門、楓樹與松樹、栗子攤、乾草堆在 `tools/blender/canyon_kit.py`（物件庫 `assets_src/props/canyon.glb`），一層一層的砂岩岩壁在 `tools/blender/canyon_rock.py`，佈置寫在 `tools/tracks/canyon.py` 的 `DRESSING`（改這支再重跑，不要手改 layout）
- **天空**是程式畫的卡通天空（`assets/sky/`，每個主題一張 4096×2048 的全景圖）：乾淨的漸層、圓潤成團有三階明暗的雲、地平線一圈遠雲，由 [make_sky.py](tools/art/make_sky.py) 產生（種子固定，重跑結果相同，不用任何照片），環境光照用同一張；**地面、路肩、崖壁、橋、木棧道**用 Poly Haven 照片材質處理成的細節紋路（`assets/tex/`）乘上 Blender 算的頂點色（大片深淺、坡度、磨損帶），兩個尺度混合避免看得出重複；路面是 canvas 畫的邊線與虛線疊在柏油照片上。細節紋路由 `tools/art/make_tex.py` 從原檔產生；各主題的天空、霧、燈光在 [js/themes.js](js/themes.js)
- 算繪：PBR 材質（車身烤漆是透明漆層），Neutral 色調映射，柔和陰影、車底接觸陰影；
  「高畫質」另有泛光（霓虹、熔岩、車燈）、調色與 4 倍 MSAA，「省電」直接畫。設定裡切換，手機跑不順（連續 4 秒低於 40fps）會自動切到省電
- 卡丁車與駕駛（戴耳機的柴犬 Komugi，對手是同一個模型換色）由 `tools/blender/build_kart.py` 產生：外殼與駕駛用距離場雕成一體的曲面（[sculpt.py](tools/blender/sculpt.py)），陰影（AO）烘在頂點色；材質與換色在 [js/kart_model.js](js/kart_model.js)；車身（輪子以外）有懸吊：加速抬頭、煞車點頭、過彎側傾、落地壓縮
- 速度感：低而近的鏡頭、視角隨車速放大、加速時鏡頭被甩開、高速細微震動（參數都在調參面板「鏡頭」）；
  接近極速出現速度線與從兩側刷過的風線；高畫質另有放射狀動態模糊（中間清楚、四周糊）；風切聲隨車速變大

改賽道形狀前先檢查長度、彎道半徑、坡度、總爬升、最長直線、立體交叉高差、跳台需要的速度、hazard 有沒有蓋到路面，並出一張俯視圖：

```
python tools/check_layout2.py <id>
```

重新產生模型（需要 Blender 4.2 以上）：

```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_assets.ps1 -V2                       # 全部賽道＋卡丁車
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_assets.ps1 -V2 -Track snow -NoKart   # 只重產一條
blender -b --factory-startup -P tools/blender/build_props.py -- [主題...]                          # 重產場景物件庫（素材原檔預設在 D:\GameResources\Art\KCar，別處用 --src 指定）
```

新增賽道：寫一支設計腳本 `tools/tracks/<id>.py`（用 [tools/layout_lib.py](tools/layout_lib.py) 以「直線、轉彎、段尾高度」描述一圈，產生 `<id>_layout.json`；做法與踩過的坑見 [TRACK_DESIGN.md](tools/blender/TRACK_DESIGN.md)），在 [js/tracks.js](js/tracks.js) 加一列，跑上面的指令，再用 `node tools/sim.mjs tt <id>`、`race <id>` 與 `node tools/sim_walls.mjs <id>` 驗收。
舊的五條是手寫 layout；3.0 的五條長賽道（coast、canyon、skyway、alpine、summit）都由 `tools/tracks/` 的腳本產生，改它們要改腳本、不要手改 layout。
長賽道可以用 layout 的 `look` 欄位沿用某個主題的物件、換一套天空與光線（[js/themes.js](js/themes.js) 的 coast、alpine、summit）。
遠山被霧染得跟天空同色時，在同一個檔的主題加 `mountainFog`（0～1，遠山吃霧的比例，不寫＝1；現在 sakura、snow、beach 用 0.35），霧色與霧距離不用動。遠山本身的顏色在 `tools/blender/build_track2.py`（一般主題是 THEMES 的 mountains，雪國是 MOUNTAIN_LOOK，櫻花與海灘是 RIDGES），改完要重產那條賽道。
`testbed_layout.json` 是用到所有功能的測試賽道（不在遊戲清單裡）。

重畫天空（要 `pip install numpy pillow`；改了地平線顏色或太陽方位，要一起改 [js/themes.js](js/themes.js) 的 `horizon`、`sunDir`，測試會檢查）。同時開幾個程序用 `--workers N` 設定，沒給時看環境變數 `KCAR_SKY_WORKERS`，都沒有就用預設 2 個，不超過 CPU 數；每個程序約用 0.8 GB 記憶體，記憶體夠再開多。完整測試也會重畫，要改就設環境變數：

```
python tools/art/make_sky.py [--workers N] [主題...]
python -X utf8 tools/art/make_sakura_tex.py                                                      # 櫻花場景的貼圖（字樣、旗幟、花瓣、屋瓦），改完要重產物件庫與賽道
python -X utf8 tools/art/make_beach_tex.py                                                       # 椰林海灘的護牆字樣、旗與招牌（assets_src/tex/beach_*.png）
python -X utf8 tools/art/make_coast_tex.py                                                       # 斷崖海岸的護牆字樣、旗與招牌（assets_src/tex/coast_*.png）
python -X utf8 tools/art/make_canyon_tex.py                                                      # 楓紅峽谷的護牆字樣、旗與招牌（assets_src/tex/canyon_*.png）
```

App 圖示：`blender -b --factory-startup -P tools\blender\render_icon.py -- .`（一次產 512 與 192 兩張；改了 `kart.glb` 就要重跑，測試會檢查）

**AI 生成模型與風格對照圖**（`tools/art/`，要 `pip install gradio_client`）：

```
python tools/art/gen_img.py <輸出目錄> <名稱> <seed> "<prompt>"     # 文字 → 參考圖（Flux）
python tools/art/gen_3d.py <參考圖> <輸出 glb> [面數=40000] [貼圖=1024]   # 參考圖 → 3D（TRELLIS.2，要 Hugging Face token：環境變數 HF_TOKEN）
node tools/art/sf_server.mjs                                         # 對照圖：http://localhost:8765/tools/art/styleframe.html，?ai=<物件>:<glb> 原地換物件拍前後對照，存到 tmp_styleframes/
```

## 測試

```
node --test --test-reporter=tap "test/*.test.mjs"        # 快速（幾秒，天空那支要 Python、Pillow）：每條賽道跑得完、電腦有在跑、同一個種子結果一樣、天空圖的接縫、霧色、太陽方位跟主題對得上
node --test --test-reporter=tap "test/full/*.test.mjs"   # 完整（約 2～3 分鐘，要 Python、numpy、Pillow）：每條賽道的 layout 檢查、重畫 13 張天空圖跟 assets/sky/ 比對、兩個假玩家連線跑完一場
```

測試名只能用英數字與底線、放在最外層（不包 describe），只跑一支用 `--test-name-pattern="^<名稱>$"`。手感與電腦強度的數字（圈速、名次分布）不寫死在測試裡，看 `tools/sim.mjs` 的輸出判斷。

沒有建置步驟，直接用任何靜態伺服器開 `index.html`（例如 `python -m http.server`）。版號在 [js/version.js](js/version.js)，首頁右下角顯示。

## 版權

Copyright © 2026 agan0617. All rights reserved. 保留所有權利，詳見 [LICENSE](LICENSE)。

使用的第三方素材（依各自授權）：

- **three.js** r187（`lib/three/`）：MIT，見 `lib/three/LICENSE`（https://threejs.org/）
- **PixiJS** 8.22（`lib/pixi/`）：MIT，見 `lib/pixi/LICENSE`（https://pixijs.com/）
- **Blender**：只用來產生模型的工具，沒有隨附（https://www.blender.org/）
- **Kenney** 素材包（https://kenney.nl/）：CC0，場景物件（逐件來源見 `assets_src/props/LICENSE.md`）
- **Quaternius** 素材包（https://quaternius.com/）：CC0，場景物件（同上）
- **TRELLIS.2**（https://github.com/microsoft/TRELLIS.2）：MIT，AI 生成場景物件用的模型（生成物無使用限制；同上）
- **Poly Haven**（https://polyhaven.com/）：CC0，地面材質（`assets/tex/`）

天空圖（`assets/sky/`）是本專案的腳本 `tools/art/make_sky.py` 畫的，沒有用第三方素材。

本作品是個人製作的非官方作品，與 QQ飛車（騰訊）、瑪利歐賽車 Mario Kart（任天堂）沒有關係；相關名稱與商標屬原權利人所有。
