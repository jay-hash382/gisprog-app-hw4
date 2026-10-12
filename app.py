"""臺北 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import solara

DATA_PATH = Path(__file__).parent / "data" / "03_youbike_clean_long.csv"

# 讀檔放在元件外面：App 啟動時只讀一次，切換選項時不會重新讀檔。
# sno、act 指定為字串，避免被自動轉成整數（W3 的 read_json 陷阱，read_csv 也一樣）。
df = pd.read_csv(DATA_PATH, dtype={"sno": str, "act": str})
# HW3 清理長表的 act 是 True／False 文字，不是範例的 1／0。
必要欄位 = {"sno", "sarea", "act", "available_rent_bikes", "snapshot_time"}
if 必要欄位 - set(df.columns):
    raise ValueError(f"CSV 缺少欄位：{必要欄位 - set(df.columns)}")
if not df["act"].isin(["True", "False"]).all():
    raise ValueError("act 應為 True／False 文字，請先檢查資料")
if df[["sno", "sarea", "available_rent_bikes", "snapshot_time"]].isna().any().any():
    raise ValueError("分析必要欄位有缺值，不可直接當成零")
df["available_rent_bikes"] = pd.to_numeric(df["available_rent_bikes"], errors="raise")
車數 = df["available_rent_bikes"]
if not ((車數 >= 0) & (車數 % 1 == 0)).all():
    raise ValueError("可借車數必須是非負整數")
df["snapshot_time"] = pd.to_datetime(df["snapshot_time"], utc=True).dt.tz_convert("Asia/Taipei")
if df.duplicated(["snapshot_time", "sno"]).any():
    raise ValueError("同一快照站號重複，請先查明原因")
行政區們 = ["中山區", "中正區", "信義區", "內湖區", "北投區", "南港區", "士林區", "大同區", "大安區", "文山區", "松山區", "萬華區"]
原始筆數 = len(df)
df = df[df["sarea"].isin(行政區們)].copy()
df["營運中"] = df["act"].eq("True")
print(f"讀取 HW3 CSV：{原始筆數} 筆；十二行政區含停用：{len(df)} 筆")
if df.empty:
    raise ValueError("篩選後沒有行政區站點，請檢查 CSV")
星期 = ["一", "二", "三", "四", "五", "六", "日"]
df["時段"] = df["snapshot_time"].map(
    lambda t: f"{t:%Y-%m-%d %H:%M:%S}（{星期[t.weekday()]}）"
)

# 選單與表格、圖表共用同一個行政區狀態。
行政區選項 = sorted(df["sarea"].unique())
行政區 = solara.reactive(行政區選項[0])


def 各時段統計(資料):
    """以每個快照全部站為分母，保留停用站回報數並分開呈現。"""
    資料 = 資料.copy()
    資料["營運車數"] = 資料["available_rent_bikes"].where(資料["營運中"], 0)
    資料["停用車數"] = 資料["available_rent_bikes"].where(~資料["營運中"], 0)
    資料["零車"] = 資料["available_rent_bikes"].eq(0)
    表 = 資料.groupby(["snapshot_time", "時段"]).agg(
        站數=("sno", "size"),
        營運站數=("營運中", "sum"),
        回報可借車總數=("available_rent_bikes", "sum"),
        營運站回報車數=("營運車數", "sum"),
        停用站回報車數=("停用車數", "sum"),
        零車站數=("零車", "sum"),
    ).reset_index().sort_values("snapshot_time")
    表["停用站數"] = 表["站數"] - 表["營運站數"]
    表["零車站比例（含停用）"] = 表["零車站數"] / 表["站數"]
    return 表


@solara.component
def Page():
    solara.Title("YouBike 各時段回報車數")
    solara.Markdown("# 臺北 YouBike 各時段回報車數")
    solara.Markdown("納入停用站；回報可借車總數不代表所有車輛都可實際借用。零車站定義為回報可借＝0，比例分母包含營運及停用站。")
    with solara.Column(style={"max-width": "480px"}):
        solara.Select(label="選擇行政區", value=行政區, values=行政區選項)

    區資料 = df[df["sarea"] == 行政區.value]
    表 = 各時段統計(區資料)
    圖 = px.bar(
        表, x="時段", y="回報可借車總數",
        title=f"{行政區.value}｜各快照回報可借車總數（含停用站）",
        labels={"時段": "來源發布時間（UTC+8，含星期）", "回報可借車總數": "回報可借車總數（輛）"},
        hover_data=["站數", "營運站回報車數", "停用站回報車數"],
    )
    圖.update_layout(height=480, xaxis_type="category", yaxis_rangemode="tozero")
    solara.FigurePlotly(圖)
    顯示表 = 表.drop(columns="snapshot_time").copy()
    顯示表["零車站比例（含停用）"] = 顯示表["零車站比例（含停用）"].map(lambda x: f"{x:.2%}")
    solara.DataFrame(顯示表)
    solara.Markdown(
        "資料來源：臺北市 YouBike 2.0 即時資料（臺北市資料大平臺），"
        "依政府資料開放授權條款第 1 版使用。"
        "各快照日期、時間與星期見圖表；時間為來源發布時間（UTC+8），不是取得時間。"
        "快照跨日且取樣不均，不能代表固定通勤模式；臺大公館校區不納入十二區比較。"
        "長條間隔是類別排列，不代表相等的時間間隔；不同快照站數可能不同。"
    )
