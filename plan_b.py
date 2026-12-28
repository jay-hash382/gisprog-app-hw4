"""用捷運站代表點找借車和還車備案。"""
import json
from pathlib import Path
from html import escape
from urllib.parse import urlencode

import numpy as np
import pandas as pd

捷運 = json.loads(Path(__file__).with_name("metro.json").read_text(encoding="utf8"))


def 附近(表, 站名, 半徑):
    緯, 經 = 捷運[站名]
    候選 = 表.loc[表.有座標].copy()
    y = np.radians(候選.緯度.astype(float))
    x = np.radians(候選.經度.astype(float) - 經)
    a = np.sin((y - np.radians(緯)) / 2)**2 + np.cos(y)*np.cos(np.radians(緯))*np.sin(x / 2)**2
    候選["距離"] = 12742000 * np.arcsin(np.sqrt(a.clip(0, 1)))
    return 候選.loc[候選.距離 <= 半徑].sort_values(["距離", "StationUID"])


def 可用(表, 欄):
    return 表.loc[表.ServiceStatus.eq(1) & 表[欄].gt(0)]


def 路線(起, 終, 模式, 標題):
    參數 = urlencode(dict(api=1, origin=",".join(map(str, 起)),
                          destination=",".join(map(str, 終)), travelmode=模式))
    return f'<a target="_blank" rel="noopener noreferrer" href="https://www.google.com/maps/dir/?{escape(參數)}">{標題} ↗</a>'


def 卡片(表, 起, 終, 半徑):
    借區 = 附近(表, 起, 半徑)
    還區 = 附近(表, 終, 半徑)
    借 = 可用(借區, "可借車")
    還 = 可用(還區, "可還空位")
    組合 = [(b, r) for b in 借.itertuples() for r in 還.itertuples()
          if b.StationUID != r.StationUID]
    提醒 = "範圍內找不到借車站"
    if not 借區.empty:
        最近 = 借區.iloc[0]
        狀態 = "狀態不明"
        if pd.notna(最近.ServiceStatus) and 最近.ServiceStatus != 1:
            狀態 = "暫停營運"
        elif pd.notna(最近.ServiceStatus):
            if pd.notna(最近.可借車) and 最近.可借車 >= 0:
                狀態 = f"可借 {最近.可借車} 輛"
        提醒 = f"最近的 {escape(str(最近.站名))} 距離 {最近.距離:.0f} m，{狀態}"
    內容 = [f'<section class="pb">{點位背景(表, 起, 終, len(借), len(還))}<aside><p>{提醒}</p>']
    if 組合:
        b, r = min(組合, key=lambda pair: pair[0].距離 + pair[1].距離)
        內容.append('<div class="pair">')
        for 標, 點, 值, 單位, 左, 右 in [
            ("01　借車", b, b.可借車, "輛", 捷運[起], (b.緯度,b.經度)),
            ("02　還車", r, r.可還空位, "格", (r.緯度,r.經度), 捷運[終])]:
            內容.append(f'<article><small>{標} · 直線 {點.距離:.0f} m</small><h3>{escape(str(點.站名))}</h3>'
                      f'<strong>{值} {單位}</strong>　{路線(左,右,"walking","步行路線")}</article>')
        內容.append('</div>')
        if b.可借車 <= 2 or r.可還空位 <= 2:
            內容.append('<p>車或空位只剩 1–2 個，建議出發前再確認。</p>')
        for 名稱, 選項, 排除, 欄, 單位 in [("另可借",借,b.StationUID,"可借車","輛"),("另可還",還,r.StationUID,"可還空位","格")]:
            其他 = 選項.loc[~選項.StationUID.isin([b.StationUID,r.StationUID])].head(2)
            if not 其他.empty:
                內容.append(f'<p>{名稱}　'+"、".join(f'{escape(str(row.站名))}（{row.距離:.0f} m，{row[欄]} {單位}）' for _,row in 其他.iterrows())+'</p>')
    else:
        原因 = "起點附近沒有可借車輛" if 借.empty else "終點附近沒有可還空位" if 還.empty else "只有同一站可借還"
        內容.append(f'<h3>{原因}，建議改搭大眾運輸或放大搜尋範圍。</h3>')
    內容.append(路線(捷運[起],捷運[終],"transit","查公車與捷運轉乘方案")+'</aside></section>')
    return "".join(內容)


def 點位背景(表, 起, 終, 借數, 還數):
    # 等距圓柱投影只用於畫面；搜尋與配對仍使用原本的球面距離。
    def xy(緯, 經):
        return (經 - 121.54) * 3650, (25.065 - 緯) * 4030

    a, b = xy(*捷運[起]), xy(*捷運[終])
    x, y = (a[0]+b[0])/2, (a[1]+b[1])/2
    尺度 = max(1, abs(a[0]-b[0])/360, abs(a[1]-b[1])/190)
    def 投影(pt):
        return 350+(pt[0]-x)/尺度, 235+(pt[1]-y)/尺度

    色組 = {"#f78154":[], "#f3c364":[], "#57cadd":[], "#69788a":[]}
    for r in 表.loc[表.有座標].itertuples():
        u,v = 投影(xy(float(r.緯度),float(r.經度)))
        if not (0 < u < 700 and 0 < v < 460):
            continue
        色 = "#69788a"
        if pd.notna(r.ServiceStatus) and r.ServiceStatus == 1 and pd.notna(r.可借車) and r.可借車 >= 0:
            色 = "#f78154" if r.可借車 == 0 else "#f3c364" if r.可借車 <= 2 else "#57cadd"
        色組[色].append(f"M{u:.1f} {v:.1f}h.01")
    圖 = ['<div class="sky"><svg aria-hidden="true" viewBox="0 0 700 460" stroke-linecap="round">']
    for 色, 點 in 色組.items():
        圖.append(f'<path d="{"".join(點)}" stroke="{色}" stroke-width="4" opacity=".78"/>')
    for (u,v),名,色,偏 in [(投影(a),起,"#ffd45a",-36 if a[1]<=b[1] else 46),(投影(b),終,"#6ddbe7",46 if a[1]<=b[1] else -36)]:
        圖.append(f'<g transform="translate({u} {v})"><circle r="23" fill="{色}" fill-opacity=".15" stroke="{色}"/><circle r="8" fill="{色}" stroke="#081424" stroke-width="3"/><text y="{偏}" text-anchor="middle" style="font:bold 21px sans-serif;paint-order:stroke;stroke:#080f19;stroke-width:6px;fill:{色}">{escape(名)}</text></g>')
    圖.append(f'</svg><header>起點可借 <b>{借數}</b> 站　／　終點可還 <b>{還數}</b> 站</header>')
    圖.append('<footer>周邊站點 · 可借車數　<span style="color:#f78154">● 0</span>　<span style="color:#f3c364">● 1–2</span>　<span style="color:#57cadd">● 3+</span>　● 停用或未知</footer></div>')
    return "".join(圖)
