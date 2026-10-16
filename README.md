# 臺北 YouBike 站點地圖｜W5

選擇行政區與快照時間，同步查看站點地圖、四級車數分布與站點清單；點擊地圖站點可看站名、回報車數與營運狀態。本頁是歷史快照分析，不提供當下即時借車資訊。

[開啟 Render 網站](https://gisprog-app-hw4.onrender.com)

## App 用途與統計定義

- 主地圖、分級長條圖及站點表格：共用選定行政區與時間的資料，包含停用站。
- 分級：0、1–2、3–9、10 輛以上，依序使用灰、橙、淺藍、深藍；圖例附數字，停用站另以黑色虛線外框及文字標示。配色未做正式色覺障礙使用者測試。
- 摘要：站數、營運及停用站數、回報車數與停用站回報車數。
- 補充區保留 W4 的四個快照回報總數比較，明確標示跨時段，與單一快照主圖區分。
- 零車站：回報可借車數＝0；比例分母是同區同快照全部站，包括停用站。
- 停用站回報車數不代表可實際借用。營運站回報數也只是來源快照的紀錄，不保證到站仍有車。
- 僅比較十二行政區；臺大公館校區保留於CSV，但不併入行政區。
- 長條按來源發布時間排序，等距排列不代表取樣間隔相同。跨日、少量快照不能證明固定通勤模式，總數差異也可能與站數不同有關。

## 資料、來源與授權

資料提供機關：臺北市政府交通局，2026年「YouBike2.0臺北市公共自行車即時資訊」。

- [官方資料集與欄位說明](https://data.taipei/dataset/detail?id=c6bc8aed-557d-41d5-bfb1-8da24f78f2fb)
- [官方即時API](https://tcgbusfs.blob.core.windows.net/dotapp/youbike/v2/youbike_immediate.json)
- [政府資料開放授權條款－第1版](https://data.gov.tw/license)

此開放資料依政府資料開放授權條款進行公眾釋出，使用者遵守條款及顯名要求後得利用。此repo內的CSV是HW3個人快照合併清理的衍生資料，並非官方背書的統計。原始欄位來源如上；另新增snapshot_time、act_original與分析標記，act已轉成True／False。本App採用含停用站範圍，重新由act及sarea篩選，不沿用HW3只算營運站的in_main_analysis標記。

資料檔：`data/03_youbike_clean_long.csv`，UTF-8 BOM，3,114,548 bytes（約3.11 MB），7,227筆；十二區6,967筆，其中營運6,853筆、停用114筆，校區260筆不進主圖。CSV大小適合本次課程直接入庫，保留來源與授權。範例`data/youbike_sample.csv`仍保留，但App不讀取它。

### 快照時間（UTC+8）

| 來源發布時間 | 星期 | 實際取得時間 | 原始站數 |
|---|---|---|---:|
| 2026-09-24 10:51:52 | 四 | 無metadata，無法確認 | 1803 |
| 2026-09-30 14:22:52 | 三 | 2026-09-30 14:23:55.548195 | 1808 |
| 2026-09-30 14:51:52 | 三 | 2026-09-30 14:52:27.343735 | 1808 |
| 2026-10-01 11:51:52 | 四 | 2026-10-01 11:53:00.511247 | 1808 |

圖表使用snapshot_time，來自srcUpdateTime（來源系統發布時間）。取得時間由課程原始快照metadata查核，不在本repo CSV中；9/24不能憑檔名猜實際取得時間。來源無時區字尾的時間在HW3按臺灣UTC+8解讀。四份時間涵蓋上午接近中午、中午與下午，沒有早高峰或深夜；兩份9/30快照只隔29分鐘。

## 欄位與讀檔方式

必要欄位：sno、sarea、act、available_rent_bikes、snapshot_time、sna、latitude、longitude。sno及act指定字串，act只接受True／False，不用bool("False")或act == "1"。缺值、非法車數、重複快照站號會報錯，不默默刪除或補零。

pd.read_csv放在元件外；切換Select只篩選記憶體資料。檔案變更或伺服器重新載入仍可能重讀，並非永久快取。solara.reactive 保存行政區與時間，地圖、表格與分級圖共用篩選資料。GeoJSON 座標為 [經度, 緯度]。

地圖使用 leafmap.leafmap（ipyleaflet），以 use_memo 每個頁面建立一張地圖，use_effect 在區域或時間改變時替換同一層 GeoJSON 的資料；頁面卸載時清理地圖。停用未使用的控制項，以 ipyleaflet.Map.add 避免 leafmap 0.63.1 額外建立隱藏圖層面板；初始範圍直接計算，避免 fit_bounds 的背景等待。關閉時移除點擊回呼並關閉附屬 widgets。這不等於對所有長期使用情況保證無記憶體洩漏。

## Render 公開網站

[開啟 YouBike App](https://gisprog-app-hw4.onrender.com)

W5 依老師更新版範本使用 Render（Docker、Free）。推送 main 後需核對 Render 的部署 commit，舊版 Live 不代表新版本已上線。

設定核對：GitHub repo為jay-hash382/gisprog-app-hw4、分支main、Language為Docker、環境變數PORT設為7860；Dockerfile以非root的user執行，監聽0.0.0.0:7860。Region依作業要求選Singapore。2026/10/16 使用者已確認 PORT=7860、Singapore 與僅授權此 repo。

GitHub授權只選本作業repo。金鑰使用Render Environment Variables，不放入程式、CSV或Git歷史。自動部署是否啟用需在Render確認；推送後查看部署commit及Logs，不以舊的Live狀態代替新版本驗證。

## 執行

### GitHub Codespaces

1. 先將本機commit推送到自己的repo，再從Code → Codespaces建立或開啟Codespace；若已有工作修改，先檢查git status再同步。
2. 範本使用Python 3.12，建立時安裝requirements.txt。
3. 執行`solara run app.py --no-open`，從連接埠分頁開啟8765。
4. 選擇行政區與時間，確認地圖、分級圖、站點表一致，再點擊站點。手機直式應上下排列且不需整頁左右捲動。本次自動化驗證使用本機 Edge；Codespaces 與本人實體手機操作須另外確認。

### 本機Windows PowerShell

在repo資料夾首次建立環境：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -X utf8 -m pip install -r requirements.txt
```

啟動（既有環境不必重建）：

```powershell
.\.venv\Scripts\solara.exe run app.py
```

開啟終端機提供的本機網址。UTF-8模式用來避免pip以CP950誤讀中文註解。

## 套件與驗證

Python 3.12；固定直接依賴：Solara 1.62.1、pandas 2.3.3、Plotly 5.24.1、leafmap 0.63.1、ipyleaflet 0.20.0、ipywidgets 8.1.9。傳遞依賴未完全鎖定。Playwright 僅裝在獨立測試環境，不進部署 requirements。

- 元件驗證覆蓋十二區 × 四時段，共 48 組，檢查站號、車數與座標，以及分級邊界 0/1/2/3/9/10。
- 重複切換大安→中正→大安→北投共 12 次，站點數為 217→138→217→133，每次一個站點 GeoJSON 圖層；CSV 讀取一次。
- 12 次切換只建立 1 張地圖；頁面關閉後以弱參照檢查地圖存活數為 0。無伺服器元件測試須移除 Solara 已關閉 DummyComm 的除錯紀錄，避免測試本身強引用物件；此結果不能代替瀏覽器與 Render 長時間記憶體監測。
- 手機樣式使用 ColumnsResponsive、400px 地圖、容器寬度限制與 chart_width.vue 的 ResizeObserver 回報實際寬度，讓 Plotly 重繪全部四級而非裁切；popup 最小寬度 200px，長站名可換行，點擊資訊可換行。本機 production 模式實測 360px、390px 與 1280px，頁面未超出螢幕；切換資料同步，3 個不同站點的資訊與 CSV 相符，未記錄前端錯誤。結果及截圖整理於課程 W5 附件；尚不能取代本人實體手機與 Codespaces 驗證。
- 本機沒有 Docker，容器參數做靜態檢查，真正建置結果以 Render 部署記錄為準。

底圖：© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。TDX 註冊供 W6 使用，本 App 讀取既有 CSV，不使用或公開 TDX 金鑰。

程式碼沿用 [MIT License](LICENSE)；資料依上述政府資料開放授權條款使用。提交由使用者授權 AI 執行，採逐檔 git add，並保留 .env、.env.*、secrets 與虛擬環境的排除規則。
