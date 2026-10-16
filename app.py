"""臺北 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

from pathlib import Path
import math

import pandas as pd
import plotly.express as px
import solara
import leafmap.leafmap as leafmap
import ipyleaflet
import ipywidgets
from html import escape

DATA_PATH = Path(__file__).parent / "data" / "03_youbike_clean_long.csv"

# 讀檔放在元件外面：App 啟動時只讀一次，切換選項時不會重新讀檔。
# sno、act 指定為字串，避免被自動轉成整數（W3 的 read_json 陷阱，read_csv 也一樣）。
df = pd.read_csv(DATA_PATH, dtype={"sno": str, "act": str})
# HW3 清理長表的 act 是 True／False 文字，不是範例的 1／0。
必要欄位 = {"sno", "sarea", "act", "available_rent_bikes", "snapshot_time", "sna", "latitude", "longitude"}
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
for 欄位, 下限, 上限 in [("latitude", -90, 90), ("longitude", -180, 180)]:
    df[欄位] = pd.to_numeric(df[欄位], errors="raise")
    if not df[欄位].between(下限, 上限).all():
        raise ValueError(f"{欄位} 缺值或超出合法範圍，不默默排除站點")
if df["sna"].isna().any():
    raise ValueError("站名缺值")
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


時段選項 = sorted(df["時段"].unique())
時段 = solara.reactive(時段選項[-1])
分級名稱 = ["0 輛", "1–2 輛", "3–9 輛", "10 輛以上"]
分級顏色 = ["#777777", "#E69F00", "#56B4E9", "#0072B2"]


def 車數級別(車數):
    if 車數 == 0:
        return 0
    if 車數 <= 2:
        return 1
    if 車數 <= 9:
        return 2
    return 3


def 篩選站點(區, 時):
    return df[(df["sarea"] == 區) & (df["時段"] == 時)].copy()


def 站點GeoJSON(資料):
    features = []
    for row in 資料.to_dict("records"):
        features.append({"type": "Feature", "id": row["sno"],
            "geometry": {"type": "Point", "coordinates": [float(row["longitude"]), float(row["latitude"])]},
            "properties": {"站名": row["sna"], "回報可借": int(row["available_rent_bikes"]),
                "營運中": bool(row["營運中"]), "分級": 車數級別(row["available_rent_bikes"])}})
    return {"type": "FeatureCollection", "features": features}


def 站點樣式(feature):
    props = feature["properties"]
    return {"fillColor": 分級顏色[props["分級"]], "fillOpacity": 0.9,
            "color": "#111111" if not props["營運中"] else "#ffffff",
            "weight": 3 if not props["營運中"] else 1,
            "dashArray": "3 2" if not props["營運中"] else ""}


def 地圖範圍(資料):
    # 以最窄手機的可用尺寸計算初始範圍，不建立等待前端回報的 fit_bounds 背景工作。
    south, north = float(資料.latitude.min()), float(資料.latitude.max())
    west, east = float(資料.longitude.min()), float(資料.longitude.max())
    def 緯度投影(lat):
        return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / (2 * math.pi)
    x_span = max((east - west) / 360, 1e-8)
    y_span = max(緯度投影(north) - 緯度投影(south), 1e-8)
    zoom = max(1, min(16, math.floor(min(math.log2(280 / (256 * x_span)), math.log2(340 / (256 * y_span))))))
    return ((south + north) / 2, (west + east) / 2), zoom


def 建立地圖(資料):
    center, zoom = 地圖範圍(資料)
    m = leafmap.Map(center=center,
        zoom=zoom, height="400px", width="100%", draw_control=False,
        measure_control=False, fullscreen_control=False, toolbar_control=False,
        layers_control=False, attribution_control=False, scale_control=False)
    m.layout.min_width = "0"
    layer = ipyleaflet.GeoJSON(data=站點GeoJSON(資料), name="本次站點",
        point_style={"radius": 7, "fillOpacity": 0.9}, style_callback=站點樣式)
    info = ipywidgets.HTML(layout=ipywidgets.Layout(width="200px"))
    popup = ipyleaflet.Popup(child=info, close_button=True, auto_close=True, min_width=200, max_width=220)

    def 顯示站點(**event):
        feature = event.get("feature")
        if not feature:
            return
        props = feature["properties"]
        狀態 = "營運中" if props["營運中"] else "停用（回報數不表示可借）"
        info.value = f"<b>{escape(props['站名'])}</b><br>回報可借：{props['回報可借']} 輛<br>{狀態}"
        lon, lat = feature["geometry"]["coordinates"]
        popup.location = (lat, lon)
        if popup not in m.layers:
            ipyleaflet.Map.add(m, popup)
        else:
            popup.open_popup()

    layer.on_click(顯示站點)
    # 使用後端的 add，避免 leafmap 0.63.1 額外重建未使用的圖層管理面板。
    ipyleaflet.Map.add(m, layer)
    ipyleaflet.Map.add(m, ipyleaflet.AttributionControl(position="bottomright"))
    m.站點圖層 = layer
    m.點擊站點 = 顯示站點
    m.資訊視窗 = info
    m.彈出視窗 = popup
    return m


def 更新地圖(m, 資料):
    # 替換同一層資料，不重複 add；關閉上一站資訊，避免顯示舊篩選內容。
    m.彈出視窗.close_popup()
    m.資訊視窗.value = ""
    m.站點圖層.data = 站點GeoJSON(資料)
    center, zoom = 地圖範圍(資料)
    m.center = center
    m.zoom = zoom


def 關閉地圖(m):
    # 解除點擊 callback 對地圖的引用，再關閉各層與其附屬 widget。
    m.站點圖層.on_click(m.點擊站點, remove=True)
    widgets = {}

    def 收集(value):
        if isinstance(value, ipywidgets.Widget):
            if id(value) in widgets:
                return
            widgets[id(value)] = value
            for child in value.trait_values().values():
                收集(child)
        elif isinstance(value, (list, tuple)):
            for child in value:
                收集(child)
        elif isinstance(value, dict):
            for child in value.values():
                收集(child)

    收集(m)
    收集(getattr(m, "_layer_manager_widget", None))
    收集(m.資訊視窗)
    收集(m.彈出視窗)
    for widget in reversed(list(widgets.values())):
        widget.close()
    m.點擊站點 = None


def 站點表HTML(資料):
    rows = []
    for r in 資料.sort_values("sna").to_dict("records"):
        state = "營運" if r["營運中"] else "停用"
        rows.append(f"<tr><td>{escape(r['sna'])}</td><td>{r['available_rent_bikes']}</td><td>{state}</td></tr>")
    return '<table class="station-table"><thead><tr><th>站名</th><th>回報車數</th><th>狀態</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'


@solara.component_vue("chart_width.vue")
def 圖表容器寬度(width: int = 280, on_width=None):
    """由瀏覽器回報可用寬度。"""
    pass


@solara.component
def 自適應長條圖(fig):
    width, set_width = solara.use_state(280)
    圖表容器寬度(width=width, on_width=set_width)
    fig.update_layout(width=width, autosize=False)
    solara.FigurePlotly(fig, dependencies=[fig, width])


@solara.component
def Page():
    solara.Title("YouBike 站點地圖")
    solara.Style("""
    .v-application {width:100%; max-width:100vw; min-width:0;}
    .solara-content-main, .solara-autorouter-content {width:100%; max-width:100vw; min-width:0;}
    .w5-page .v-sheet {min-width:0; max-width:100%;}
    .w5-page, .w5-page .v-row, .w5-page .v-col, .w5-page .col {min-width:0; max-width:100%;}
    .w5-page {width:100%; max-width:100vw; padding:8px; box-sizing:border-box;}
    .w5-page .js-plotly-plot, .w5-page .plot-container, .w5-page .plotly,
    .w5-page .widget-subarea, .w5-page .widget-box {width:100% !important; max-width:100%; min-width:0;}
    .station-table {width:100%; table-layout:fixed; border-collapse:collapse; font-size:14px;}
    .station-table td,.station-table th {padding:8px; border-bottom:1px solid #ddd; overflow-wrap:anywhere; text-align:left;}
    .station-table th:first-child {width:60%;}
    .w5-page .v-select__selection {white-space:normal; overflow-wrap:anywhere;}
    .w5-page .leaflet-container {isolation:isolate;}
    .leaflet-popup-content .widget-html-content {white-space:normal; overflow-wrap:anywhere;}
    @media(max-width:600px) {.w5-page h1 {font-size:24px;} .w5-page .v-row {margin:0;}}
    """)
    資料 = 篩選站點(行政區.value, 時段.value)
    m = solara.use_memo(lambda: 建立地圖(資料), [])
    solara.use_effect(lambda: 更新地圖(m, 資料), [行政區.value, 時段.value])
    # 每個頁面只建立一張地圖；頁面卸載時釋放 widgets。
    solara.use_effect(lambda: lambda: 關閉地圖(m), [m])
    with solara.Column(classes=["w5-page"]):
        solara.Markdown("# YouBike 站點地圖")
        solara.Markdown("歷史快照，非即時車況。納入停用站；回報數不代表全部可以借用。")
        with solara.ColumnsResponsive(default=[12, 12], medium=[6, 6]):
            solara.Select(label="行政區", value=行政區, values=行政區選項)
            solara.Select(label="快照時間（UTC+8）", value=時段, values=時段選項)
        summary = 各時段統計(資料).iloc[0]
        solara.Markdown(f"**{行政區.value}｜{時段.value}**  \n站點 {len(資料)} 個（營運 {summary['營運站數']}、停用 {summary['停用站數']}）；回報總數 {summary['回報可借車總數']} 輛，其中停用站回報 {summary['停用站回報車數']} 輛。")
        級別 = 資料["available_rent_bikes"].map(車數級別)
        counts = [int(級別.eq(i).sum()) for i in range(4)]
        legend = ' '.join(f'<span style="display:inline-block;margin:4px"><span style="color:{c}">●</span> {label}：{n}站</span>' for c,label,n in zip(分級顏色,分級名稱,counts))
        solara.HTML(tag="div", unsafe_innerHTML=legend+'<p>黑色虛線外框：停用站。點站點可看站名、回報車數及狀態。</p>')
        with solara.ColumnsResponsive(default=[12, 12], medium=[7, 5]):
            with solara.Column(style={"min-width":"0", "isolation":"isolate"}):
                ipywidgets.Box.element(children=[m])
            with solara.Column(style={"min-width":"0"}):
                chart = px.bar(x=分級名稱, y=counts, color=分級名稱,
                    color_discrete_map=dict(zip(分級名稱,分級顏色)),
                    labels={"x":"回報車數級別", "y":"站數"}, title="本次快照站點分布")
                chart.update_layout(autosize=True, height=360, showlegend=False,
                    margin=dict(l=40,r=10,t=50,b=60), yaxis_rangemode="tozero")
                自適應長條圖(chart)
        solara.Markdown("### 本次站點清單（與地圖相同範圍）")
        solara.HTML(tag="div", unsafe_innerHTML=站點表HTML(資料))
        with solara.Details(summary="補充：所選行政區四個快照的回報總數（非單一時段）"):
            across = 各時段統計(df[df.sarea==行政區.value])
            fig = px.bar(across,x="時段",y="回報可借車總數",title="跨時段比較（含停用）")
            fig.update_layout(autosize=True,height=360,margin=dict(l=40,r=10,t=50,b=100),yaxis_rangemode="tozero")
            自適應長條圖(fig)
        solara.Markdown("資料：[臺北市政府交通局 YouBike 2.0](https://data.taipei/dataset/detail?id=c6bc8aed-557d-41d5-bfb1-8da24f78f2fb)，政府資料開放授權條款第1版。底圖：© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。時間是來源發布時間（UTC+8）。快照跨日且不等間隔，不能代表固定通勤模式。臺大公館校區不併入行政區。")
