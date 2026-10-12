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

時段們 = sorted(df["時段"].unique())

# reactive：值改變時，用到它的元件會自動重新執行。
門檻 = solara.reactive(0)
時段 = solara.reactive(時段們[0])
# 選單與資料篩選共用同一個 reactive 狀態。
行政區選項 = sorted(df["sarea"].unique())
行政區 = solara.reactive(行政區選項[0])


def 各區空站比例(資料, 門檻值):
    """計算各區的站數、空站數與空站比例（可借車 <= 門檻值 算空站）。"""
    資料 = 資料.assign(空站=資料["available_rent_bikes"] <= 門檻值)
    表 = 資料.groupby("sarea").agg(站數=("sno", "size"), 空站數=("空站", "sum"))
    表["空站比例"] = (表["空站數"] / 表["站數"]).round(3)
    return 表.sort_values("空站比例", ascending=False).reset_index()


@solara.component
def Page():
    solara.Title("YouBike 空站觀察")
    solara.Markdown("# 臺北 YouBike 各區回報車數觀察")
    solara.Markdown("本階段納入停用站；停用站回報的車數不代表可以實際借用。比例分母包含營運及停用站。")

    # 滑桿預設會撐滿整個頁寬，用 Column 限制最大寬度，比較好操作。
    with solara.Column(style={"max-width": "480px"}):
        solara.Select(label="選擇行政區", value=行政區, values=行政區選項)
        solara.SliderInt("空站門檻：可借車 ≤", value=門檻, min=0, max=5)
    solara.ToggleButtonsSingle(value=時段, values=時段們)

    當時 = df[(df["時段"] == 時段.value) & (df["sarea"] == 行政區.value)]
    表 = 各區空站比例(當時, 門檻.value)

    圖 = px.bar(
        表,
        x="空站比例",
        y="sarea",
        orientation="h",
        title=f"{行政區.value}｜{時段.value}，可借車 ≤ {門檻.value} 算空站（含停用站；依回報車數計算）",
        labels={"sarea": "", "空站比例": "空站比例"},
    )
    # 每區給 30 px 高度，行政區名稱才不會被 Plotly 自動隔行省略；換成區數更多的縣市也適用。
    圖.update_layout(
        yaxis={"categoryorder": "total ascending"},
        xaxis_tickformat=".0%",
        height=150 + 30 * len(表),
    )
    solara.FigurePlotly(圖)

    solara.DataFrame(表)

    solara.Markdown(
        "資料來源：臺北市 YouBike 2.0 即時資料（臺北市資料大平臺），"
        "依政府資料開放授權條款第 1 版使用。"
        f"來源發布時間（UTC+8）：{時段.value}。"
        "各快照跨日且取樣不均，不能代表固定通勤模式；臺大公館校區另列，不納入十二區比較。"
    )
