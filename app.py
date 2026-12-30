"""臺北 YouBike 空站觀察：115-1 地理資訊系統運用程式的 App 範本。

執行方式：在終端機輸入 solara run app.py
"""

from pathlib import Path
import math
import json
import threading
from datetime import datetime
import tdx
import history
import plan_b
import transit

import pandas as pd
import plotly.express as px
import solara
import leafmap.leafmap as leafmap
import ipyleaflet
import ipywidgets
from html import escape
from solara.server.starlette import app as server_app
from starlette.routing import Mount, Route
import cwa_echo
from starlette.staticfiles import StaticFiles

if not any(getattr(route, "path", "") == "/cwa-echo" for route in server_app.routes):
    server_app.routes.insert(0, Route("/cwa-echo", cwa_echo.radar))

# 僅提供專案內獨立的公開路網目錄，避免依賴部署環境的上層資料夾。
if not any(getattr(route, "path", "") == "/planb-routes" for route in server_app.routes):
    server_app.routes.insert(0, Mount("/planb-routes", StaticFiles(directory=Path(__file__).with_name("public"))))


外觀 = Path(__file__).with_name("atlas.css").read_text(encoding="utf8")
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


狀態樣式 = {
    "空車": {"radius":8,"fillColor":"#D55E00","fillOpacity":0.95,"color":"#222","weight":1},
    "滿站": {"radius":8,"fillColor":"#fff","fillOpacity":0.7,"color":"#0072B2","weight":3},
    "暫停營運": {"radius":6,"fillColor":"#fff","fillOpacity":0,"color":"#333","weight":2,"dashArray":"3 3"},
    "正常": {"radius":4,"fillColor":"#777","fillOpacity":0.8,"color":"#fff","weight":1},
    "資料不足": {"radius":6,"fillColor":"#CC79A7","fillOpacity":0.5,"color":"#222","weight":2,"dashArray":"1 3"},
    "空車且滿站": {"radius":9,"fillColor":"#D55E00","fillOpacity":0.9,"color":"#0072B2","weight":3},
}


def 顯示值(value):
    return "未知" if pd.isna(value) else str(int(value))


def 站點GeoJSON(資料):
    features=[]
    for row in 資料.loc[資料["有座標"]].to_dict("records"):
        features.append({"type":"Feature","id":row["StationUID"],
            "geometry":{"type":"Point","coordinates":[float(row["longitude"]),float(row["latitude"])]},
            "properties":{"站名":row["sna"],"狀態":row["狀態"],
                          "回報可借":顯示值(row["可借車"]),"可還空位":顯示值(row["可還空位"]),
                          "行政區":row["sarea"],"資料時間":時間文字(row["UpdateTime"])}})
    return {"type":"FeatureCollection","features":features}


def 站點樣式(feature):
    return 狀態樣式[feature["properties"]["狀態"]]


def 地圖範圍(資料):
    # 以最窄手機的可用尺寸計算初始範圍，不建立等待前端回報的 fit_bounds 背景工作。
    資料=資料.loc[資料["有座標"]]
    if 資料.empty: return (25.05,121.54),11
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
        zoom=zoom, height="400px", width="100%",
        basemap=ipyleaflet.TileLayer(url="https://wmts.nlsc.gov.tw/wmts/EMAP/default/GoogleMapsCompatible/{z}/{y}/{x}", name="臺灣通用電子地圖", attribution="© 內政部國土測繪中心",max_zoom=19), draw_control=False,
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
        狀態 = props["狀態"]
        info.value = f"<b>{escape(props['站名'])}</b><br>{escape(狀態)}<br>回報可借：{props['回報可借']} 輛<br>可還空位：{props['可還空位']}<br>資料時間：{escape(props['資料時間'])}<br>停用或資料不足時不保證可借還。"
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


def 更新地圖(m, 資料, 區="全市"):
    # 替換同一層資料，不重複 add；關閉上一站資訊，避免顯示舊篩選內容。
    m.彈出視窗.close_popup()
    m.資訊視窗.value = ""
    m.站點圖層.data = 站點GeoJSON(資料)
    if getattr(m,"目前行政區",None) != 區:
        center, zoom = 地圖範圍(資料)
        m.center = center
        m.zoom = zoom
        m.目前行政區 = 區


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
    rows=[]
    for r in 資料.sort_values(["狀態","sna"]).to_dict("records"):
        rows.append(f"<tr><td>{escape(r['sna'])}<br><small>{escape(r['sarea'])}</small></td>"
                    f"<td>{顯示值(r['可借車'])}</td><td>{顯示值(r['可還空位'])}</td>"
                    f"<td>{escape(r['狀態'])}</td></tr>")
    return '<table class="station-table"><thead><tr><th>站名／行政區</th><th>可借</th><th>可還</th><th>狀態</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'


行政區對照=json.loads((Path(__file__).parent/"district_lookup.json").read_text(encoding="utf-8"))["對照"]


def 時間文字(t):
    return "未知" if pd.isna(t) else f"{t:%Y-%m-%d %H:%M:%S}"


def 即時表(result):
    table=result["表"].copy()
    table["sarea"]=table.StationUID.map(行政區對照).fillna("未對照")
    table["sna"]=table["站名"]
    table["latitude"]=table["緯度"]
    table["longitude"]=table["經度"]
    return table


def use_定時檢查(秒數=60):
    tick,set_tick=solara.use_state(0)
    def wait(cancel: threading.Event):
        while not cancel.wait(秒數):
            set_tick(lambda n:n+1)
    solara.use_thread(wait,dependencies=[])
    return tick


def 摘要(table):
    active=table.ServiceStatus.eq(1).fillna(False)
    rent=pd.to_numeric(table["可借車"],errors="coerce")
    ret=pd.to_numeric(table["可還空位"],errors="coerce")
    valid_r=active & rent.notna() & rent.ge(0) & rent.mod(1).eq(0)
    valid_b=active & ret.notna() & ret.ge(0) & ret.mod(1).eq(0)
    return {"空車":int((valid_r & rent.eq(0)).sum()),"滿站":int((valid_b & ret.eq(0)).sum()),
            "借分母":int(valid_r.sum()),"還分母":int(valid_b.sum()),
            "營運":int(active.sum()),"停用":int(table.ServiceStatus.isin([0,2]).sum()),
            "不足":int(table["狀態"].eq("資料不足").sum())}


@solara.component_vue("chart_width.vue")
def 圖表容器寬度(width: int = 280, on_width=None):
    """由瀏覽器回報可用寬度。"""
    pass


@solara.component
def 自適應長條圖(fig):
    width, set_width = solara.use_state(280)
    圖表容器寬度(width=width, on_width=set_width)
    fig.update_layout(width=width, autosize=False, paper_bgcolor="#0b131f",
                      plot_bgcolor="#0b131f", font_color="#dbe4ef")
    fig.update_xaxes(gridcolor="#263447")
    fig.update_yaxes(gridcolor="#263447")
    solara.FigurePlotly(fig, dependencies=[fig, width])


@solara.component
def 即時頁(展示=False):
    solara.Title("臺北 YouBike 即時監控")
    tick=use_定時檢查()
    result=solara.use_memo(lambda:tdx.取得即時資料("Taipei", 展示),[tick, 展示])
    all_rows=即時表(result)
    區,set_區=solara.use_state("全市")
    keyword,set_keyword=solara.use_state("")
    資料=all_rows if 區=="全市" else all_rows.loc[all_rows.sarea.eq(區)]
    m=solara.use_memo(lambda:建立地圖(資料),[])
    solara.use_effect(lambda:更新地圖(m,資料,區),[區,tick])
    solara.use_effect(lambda:lambda:關閉地圖(m),[m])
    with solara.Column(classes=["w5-page"]):
        solara.Markdown("# 臺北 YouBike 即時監控")
        stamp=時間文字(result["資料時間"])
        earliest=時間文字(result["最早資料時間"])
        if result["抓取時間"] is None:
            solara.Warning(f"歷史快照，非即時車況｜資料時間 {stamp}（UTC+8）。"+
                           (result["錯誤"] or "快照模式，不呼叫 TDX。"))
        elif result["錯誤"]:
            solara.Warning(f"{result['錯誤']}。目前保留上次成功資料，資料時間 {stamp}（UTC+8），不是最新車況。")
        else:
            solara.Info(f"TDX 資料時間 {stamp}（UTC+8）；本站取得時間 {時間文字(result['抓取時間'])}。每10分鐘最多更新一次，不是每秒即時。")
        age=(datetime.now(tdx.TW)-result["最早資料時間"]).total_seconds()/60 if pd.notna(result["最早資料時間"]) else None
        if age is not None and age>15:
            solara.Warning(f"最早一筆資料距現在約 {int(age)} 分鐘，請留意時效。")
        if result["站點錯誤"]:solara.Warning(result["站點錯誤"]+"；位置資料沿用 "+result["站點來源"])
        next_time=時間文字(result["下次更新"]) if tdx.即時模式 else "開發模式不更新 API"
        solara.Markdown(f"資料時間範圍：{earliest}～{stamp}。下次可嘗試更新：{next_time}；有人開啟頁面時每60秒檢查快取，實際更新可能稍晚。")
        solara.Select(label="行政區（W9 對照；新站可能未對照）",value=區,on_value=set_區,
                      values=["全市"]+行政區們+["未對照"])
        metrics=摘要(資料)
        with solara.ColumnsResponsive(default=[12,12,12],medium=[4,4,4]):
            for label,count,denom in [("空車",metrics["空車"],metrics["借分母"]),("滿站",metrics["滿站"],metrics["還分母"])]:
                with solara.Card():
                    ratio=f"{count/denom:.1%}" if denom else "無有效分母"
                    solara.Markdown(f"**{label}：{count} 站｜{ratio}**\n\n分母：本範圍正常營運且該欄有效的 {denom} 站。")
            with solara.Card():
                solara.Markdown(f"**停用：{metrics['停用']} 站**\n\n資料不足 {metrics['不足']} 站；範圍共 {len(資料)} 站。")
        solara.Markdown("空車＝可借0輛；滿站＝可還0位。兩者同時為0會同時計入兩個指標。停用回報數不表示可實際借還；缺值不當成0。")
        solara.HTML(tag="div",unsafe_innerHTML='<p>圖例：<b style="color:#D55E00">●</b> 空車（橘色大實心點）；<b style="color:#0072B2">◯</b> 滿站（藍色粗圈）；正常（灰色小點）；暫停營運（虛線空心圈）；資料不足（紫色點線圈）；空車且滿站（橘心藍框）。點站點看文字狀態。</p>')
        with solara.ColumnsResponsive(default=[12,12],medium=[7,5]):
            with solara.Column(style={"min-width":"0","isolation":"isolate"}):
                ipywidgets.Box.element(children=[m])
            with solara.Column(style={"min-width":"0"}):
                active=資料.loc[資料.ServiceStatus.eq(1).fillna(False) & 資料["可借車"].notna() & 資料["可借車"].ge(0)]
                counts=[int(active["可借車"].map(車數級別).eq(i).sum()) for i in range(4)]
                chart=px.bar(pattern_shape_sequence=[""], x=分級名稱,y=counts,color=分級名稱,
                    color_discrete_map=dict(zip(分級名稱,分級顏色)),labels={"x":"可借車數級別","y":"站數"},
                    title="所選範圍營運站車數分布")
                chart.update_layout(height=360,showlegend=False,margin=dict(l=40,r=10,t=50,b=60),yaxis_rangemode="tozero")
                自適應長條圖(chart)
        solara.Markdown("### 本次站點清單")
        solara.InputText(label="搜尋站名（只篩選下方清單）",value=keyword,on_value=set_keyword)
        listed=資料.loc[資料.sna.str.contains(keyword,case=False,regex=False,na=False)]
        solara.Markdown(f"找到 {len(listed)} 站；顯示前100站，可輸入站名縮小範圍。")
        solara.HTML(tag="div",unsafe_innerHTML=站點表HTML(listed.head(100)))
        with solara.Details(summary="保留 W5：歷史四個快照比較，非目前車況"):
            if 區 not in 行政區們:
                solara.Markdown("請選十二行政區之一查看舊資料；歷史資料沒有全市未對照站。")
            else:
                across=各時段統計(df.loc[df.sarea.eq(區)])
                fig=px.bar(across, pattern_shape_sequence=[""], x="時段",y="回報可借車總數",title="歷史回報總數（含停用，2026年9月至10月）")
                fig.update_layout(height=360,margin=dict(l=40,r=10,t=50,b=100))
                自適應長條圖(fig)
                solara.Markdown("這些是舊的四份快照，含停用回報數，分母與即時主圖不同；跨日且不等間隔，不代表固定通勤模式。")
        unknown=int(all_rows.sarea.eq("未對照").sum())
        solara.Markdown(f"資料來源：[TDX 公共自行車站點與即時車位](https://tdx.transportdata.tw/)，政府資料開放授權條款第1版。底圖：臺灣通用電子地圖 © 內政部國土測繪中心。行政區依本人 W9（2026-10-28）對照，全市 {unknown} 站未對照，仍保留於全市統計。全市 {result['沒有座標']} 站沒有有效座標，保留統計但未畫點。")
        solara.Markdown(f"本次伺服器啟動後資料 API 請求嘗試：**{result['呼叫次數']} 次**（不含 token 認證；重啟歸零）。畫面回報不保證抵達站點時仍有車位。")


@solara.component
def 歷史頁():
    區, 選區 = solara.use_state("中山區")
    比較區, 選比較區 = solara.use_state("中正區")
    solara.Title("臺北 YouBike 歷史比較")
    概況 = history.資料概況()
    清單 = history.鄉鎮清單()
    with solara.Column(classes=["w5-page"]):
        solara.Markdown("# 臺北 YouBike 歷史比較")
        solara.Info(f"歷史快照，不是即時資料、不會自動更新。"
                    f"{概況['開始']:%Y/%m/%d %H:%M} 至 {概況['結束']:%Y/%m/%d %H:%M}"
                    f"（臺灣時間）共 {概況['快照數']} 份。")
        solara.Markdown("### 同一個時段，哪一區比較容易遇到空車？")
        with solara.ColumnsResponsive(default=[12, 12], medium=[6, 6]):
            solara.Select(label="想看的行政區", values=清單, value=區, on_value=選區)
            solara.Select(label="比較行政區", values=清單, value=比較區, on_value=選比較區)
        左 = history.鄉鎮小時(區)
        右 = history.鄉鎮小時(比較區)
        if 左.empty or 右.empty:
            solara.Warning("查無資料，請重新選擇行政區。")
            return
        表 = 左.assign(行政區=區)
        if 區 != 比較區:
            表 = pd.concat([表, 右.assign(行政區=比較區)], ignore_index=True)
            差 = (左.set_index("小時").空車比例 - 右.set_index("小時").空車比例).dropna()
            if not 差.empty:
                時 = 差.abs().idxmax()
                高, 低 = (區, 比較區) if 差[時] >= 0 else (比較區, 區)
                solara.Markdown(f"**差距最大在 {時:%H} 點**　{高}比{低}高 {abs(差[時])*100:.2f} 個百分點。"
                                if 差[時] else "兩區在共同時段的空車比例相同。")
        else:
            solara.Markdown("兩邊選到同一區，只顯示一次。")
        表["時段"] = 表.小時.dt.strftime("%H 點")
        fig = px.bar(表, pattern_shape_sequence=[""], x="時段", y="空車比例", color="行政區", barmode="group",
                     color_discrete_sequence=["#69cedc", "#ffcb63"], text_auto=".2%")
        fig.update_yaxes(tickformat=".0%", rangemode="tozero")
        fig.update_layout(height=320, legend_orientation="h", margin=dict(l=5,r=5,t=25,b=5))
        自適應長條圖(fig)
        行 = ["|行政區|時段|快照數|空車站次／有效站次|空車比例|", "|---|---|---:|---:|---:|"]
        for r in 表.sort_values("小時", kind="stable").itertuples():
            行.append(f"|{r.行政區}|{r.時段}|{r.快照數}|{r.空車站次}／{r.站次}|{r.空車比例:.2%}|")
        solara.Markdown("\n".join(行))
        solara.Markdown("每站每次快照算一站次。只計營運中且可借車數有效的站，0 輛算空車。"
                        "各小時取樣次數不同，比例不能直接換算成沒車的分鐘數。")
        solara.Markdown(f"來源：TDX 臺北市公共自行車即時車位（HW10）及 HW13 站點鄉鎮對照表。"
                        f"全市 {概況['有效站次']:,} 個有效站次中，有 {概況['未配對站']} 站共 "
                        f"{概況['未配對站次']} 站次未配到行政區，未列入比較。")


@solara.component
def 轉乘頁(展示):
    solara.Title("轉乘 Plan B｜臺北捷運 × YouBike")
    起, 選起 = solara.use_state("科技大樓")
    終, 選終 = solara.use_state("大安森林公園")
    範圍, 選範圍 = solara.use_state("500 m")
    tick = use_定時檢查()
    r = solara.use_memo(lambda: tdx.取得即時資料("Taipei", 展示), [tick, 展示])
    with solara.Column(classes=["w5-page"]):
        solara.Markdown("# 轉乘 Plan B")
        solara.Markdown("下捷運後沒車？選兩個捷運站當地標，先看附近哪裡能借、到站哪裡能還。")
        時間 = 時間文字(r["資料時間"])
        if r["抓取時間"] is None:
            solara.Warning(f"歷史快照 · {時間}（UTC+8）｜非即時車況。"+(r["錯誤"] or "展示時不呼叫 API。"))
        elif r["錯誤"]:
            solara.Warning(f"{r['錯誤']}，沿用 {時間}（UTC+8）舊資料。")
        else:
            solara.Info(f"TDX 車況 · {時間}（UTC+8）｜每 10 分鐘最多更新一次")
        if r["站點錯誤"]:
            solara.Warning(r["站點錯誤"] + "，沿用" + r["站點來源"])
        with solara.ColumnsResponsive(default=[12,12,12],medium=[5,5,2]):
            solara.Select(label="下車站", values=list(plan_b.捷運), value=起, on_value=選起)
            solara.Select(label="目的地附近的捷運站", values=list(plan_b.捷運), value=終, on_value=選終)
            solara.Select(label="兩端半徑", values=["300 m","500 m","800 m"], value=範圍, on_value=選範圍)
        if 起 == 終:
            solara.Info("請選擇不同的起點與目的地。")
        else:
            solara.HTML(tag="div",unsafe_innerHTML=plan_b.卡片(r["表"],起,終,int(範圍.split()[0])))
        solara.Markdown("**使用限制**　兩端直線距離合計最短的可借還組合，不含騎乘距離。捷運站中心不等於出口，未考慮坡度、跨河與道路。車位不保留。外部 Google 地圖另行查詢路線，本頁不提供公車到站預測。")
        solara.Markdown("來源：TDX 臺北市公共自行車、臺北捷運站點（2026/10/23 課堂快照）。")


@solara.component
def 原頁(初始, 強制):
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
    solara.Style(外觀)
    分頁, 切換 = solara.use_state(初始)
    展示 = 強制
    with solara.Row(classes=["nav14"]):
        solara.HTML(tag="div", unsafe_innerHTML='<span class="brand">◉　PLAN B</span>')
        for 名稱 in ["轉乘", "即時", "歷史"]:
            solara.Button(名稱, color="primary", outlined=分頁 != 名稱,
                          on_click=lambda 名稱=名稱: 切換(名稱))
    if 分頁 == "轉乘":
        轉乘頁(展示)
    elif 分頁 == "歷史":
        歷史頁()
    else:
        即時頁(展示)

@solara.component_vue("city.vue")
def 城市(curb: str, parking: str, bikes: str, network: str, replay: str, arrivals: str, gps: str, mode: str,
       on_mode=None, offline: bool = True):
    pass


@solara.component
def Page():
    solara.Title("轉乘 Plan B")
    模式, 設定 = solara.use_state("1:1" if not tdx.即時模式 else "1:0")
    分頁, 展示值 = 模式.split(":")
    展示 = 展示值 == "1" or not tdx.即時模式
    tick = use_定時檢查()
    if 分頁 in ("bike", "history"):
        solara.Button("← 返回歷史" if 分頁 == "history" else "← 返回 YouBike", on_click=lambda: 設定(("4:" if 分頁 == "history" else "2:") + 展示值))
        原頁("歷史" if 分頁 == "history" else "即時", 展示)
    else:
        地圖頁(tick, 分頁, 展示, 模式, 設定)


@solara.component
def 地圖頁(tick, 分頁, 展示, 模式, 設定):
    歷史 = 分頁 == "4"
    車況 = solara.use_memo(lambda: transit.bikes(tdx.取得即時資料("Taipei", 展示 or 分頁 not in ("1", "2"))),
                          [tick if 分頁 in ("1", "2") else 0, 展示, 分頁 in ("1", "2")])
    公車 = 分頁 in ("1","3")
    班次 = solara.use_memo(lambda: transit.arrivals(展示) if 公車 else "",
                          [tick if 公車 else 0, 展示, 公車])
    車輛 = solara.use_memo(lambda: transit.arrivals(展示, True) if 公車 else "",
                          [tick if 公車 else 0, 展示, 公車])
    停車頁 = 分頁 in ("1", "7")
    車位 = solara.use_memo(lambda: transit.parking(展示) if 停車頁 else "",
                          [tick if 停車頁 else 0, 展示, 停車頁])
    路邊 = solara.use_memo(lambda: transit.roadside(展示) if 分頁 == "8" else "",
                          [tick if 分頁 == "8" else 0, 展示, 分頁 == "8"])
    城市(curb=路邊, parking=車位, gps=車輛, bikes=車況, network=transit.network(), replay=transit.replay() if 歷史 else "",
       arrivals=班次, mode=模式, on_mode=設定, offline=not tdx.即時模式)
