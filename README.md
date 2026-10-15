---
title: YouBike 空站觀察
emoji: 🚲
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# 臺北 YouBike 各時段回報車數

選擇行政區，比較四份個人快照的回報可借車總數，並用表格查看營運與停用站的差異。本頁是歷史快照分析，不提供當下即時借車資訊。

## App 用途與統計定義

- 主圖：選定行政區在各快照的回報可借車總數，包含停用站。
- 表格：站數、營運站數、停用站數、回報可借車總數、營運站回報車數、停用站回報車數、零車站數與比例。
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

必要欄位：sno、sarea、act、available_rent_bikes、snapshot_time。sno及act指定字串，act只接受True／False，不用bool("False")或act == "1"。缺值、非法車數、重複快照站號會報錯，不默默刪除或補零。

pd.read_csv放在元件外；切換Select只篩選記憶體資料。檔案變更或伺服器重新載入仍可能重讀，並非永久快取。solara.reactive保存選到的行政區，表格與圖表共用同一份統計結果。

## Render 公開網站

[開啟 YouBike App](https://gisprog-app-hw4.onrender.com)

W5依老師更新版範本改用Render（Docker、Free）。使用者提供的後台截圖顯示服務Live，當時部署commit為799161c（W4功能）；尚未代表W5地圖與手機驗證完成。

設定核對：GitHub repo為jay-hash382/gisprog-app-hw4、分支main、Language為Docker、環境變數PORT設為7860；Dockerfile以非root的user執行，監聽0.0.0.0:7860。Region依作業要求選Singapore。截圖未顯示的設定仍需在Render後台確認。

GitHub授權只選本作業repo。金鑰使用Render Environment Variables，不放入程式、CSV或Git歷史。自動部署是否啟用需在Render確認；推送後查看部署commit及Logs，不以舊的Live狀態代替新版本驗證。

## 執行

### GitHub Codespaces

1. 先將本機commit推送到自己的repo，再從Code → Codespaces建立或開啟Codespace；若已有工作修改，先檢查git status再同步。
2. 範本使用Python 3.12，建立時安裝requirements.txt。
3. 執行`solara run app.py --no-open`，從連接埠分頁開啟8765。
4. 選擇行政區，確認四個快照的長條與表格，再保留實際執行截圖。此步仍需在Codespaces完成，不能以本機測試紀錄替代。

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

沿用範本固定版本：Solara 1.62.1、pandas 2.3.3、Plotly 5.24.1。沒有新增直接依賴；傳遞依賴未全部鎖定，因此不保證不同安裝日期完全相同。

本機以Solara實際元件切換12區，48組快照的表圖與原始車數核對通過。手造營運0、5輛、停用7輛：總數12＝營運5＋停用7，零車比例1/3。匯入及切換過程read_csv呼叫1次。這是本機元件測試，不是瀏覽器截圖或Codespaces執行證據。

## Git與授權

每階段檢查git status、git diff與git diff --check後提交。未追蹤新檔不會出现在一般git diff；暫存後使用git diff --cached。使用者已明確授權AI代為commit，紀錄不冒稱由學生親自提交。push與GitHub網頁查核另行執行。

.gitignore已排除.venv、Python快取、.env、secrets等；提交前仍須看status，不能假設所有敏感檔名都已被涵蓋。

程式碼沿用[MIT License](LICENSE)；資料依上述政府資料開放授權條款使用，不因README頂端的MIT設定而改成MIT。頂端保留的HuggingFace frontmatter不供Render讀取；本課程W5改用Render部署。
