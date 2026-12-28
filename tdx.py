"""TDX 資料層：token 快取、全站共用的 TTL 快取、開發模式讀快照、API 失敗時保留上一次成功的資料。

這個模組在伺服器上只載入一次，所有使用者共用同一份快取：
不管有幾個人同時開著 App，同一個縣市的即時資料 10 分鐘內只會呼叫 TDX 一次。

環境變數：
- TDX_MODE：設為 live 才會呼叫 TDX；沒設（或設成其他值）就是開發模式，讀 data/snapshot/ 的快照。
- TDX_CLIENT_ID、TDX_CLIENT_SECRET：TDX 會員中心的金鑰。只放在 Codespaces secrets 或 Render 的 Environment Variables。
"""

import gzip
import json
import os
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

TW = ZoneInfo("Asia/Taipei")
AUTH_URL = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
API_BASE = "https://tdx.transportdata.tw/api/basic/v2/Bike"
快照資料夾 = Path(__file__).parent / "data" / "snapshot"

即時模式 = os.environ.get("TDX_MODE", "").strip().lower() == "live"
快取分鐘 = 10  # 即時資料 10 分鐘內抓過就不再呼叫（TDX 每 1 分鐘更新一次，10 分鐘是額度與即時性的取捨）
站點快取小時 = 24  # 站點位置很少變動，一天抓一次就好
失敗後等幾分鐘 = 10  # 失敗時將下次嘗試設為本輪開始後 10 分鐘，減少持續故障時的重試

# $select：只拿 App 用得到的欄位，傳輸量比較小（臺中市即時資料 gzip 後 29.8 KB → 19.1 KB，2026-11-19 實測）
即時欄位 = "StationUID,ServiceStatus,AvailableRentBikes,AvailableReturnBikes,SrcUpdateTime,UpdateTime"
站點欄位 = "StationUID,StationID,StationName,StationPosition,BikesCapacity"

_token = {"value": None, "expires": 0.0}
_快取 = {}  # 縣市代碼 → 這個縣市的站點、即時資料、抓取時間、錯誤訊息
_鎖 = threading.Lock()  # 同一時間只讓一個使用者去更新快取，其他人等它更新完直接用
呼叫紀錄 = []  # 這次啟動後的每一次 API 呼叫（時間、種類、狀態碼、gzip KB），用來核對會員中心的使用統計


def _取得token(重新取得=False):
    """回傳 access token；還沒過期就沿用（token 效期 24 小時，TDX 要求實作 token 快取）。"""
    if not 重新取得 and _token["value"] and time.time() < _token["expires"] - 60:
        return _token["value"]
    r = requests.post(
        AUTH_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": os.environ["TDX_CLIENT_ID"],
            "client_secret": os.environ["TDX_CLIENT_SECRET"],
        },
        timeout=30,
    )
    r.raise_for_status()
    資料 = r.json()
    _token["value"] = 資料["access_token"]
    _token["expires"] = time.time() + 資料["expires_in"]
    return _token["value"]


def _呼叫(種類, 縣市, 欄位):
    """每次嘗試皆記錄；不印金鑰與回應內容。401 只重試一次。"""
    for attempt in range(2):
        token = _取得token(重新取得=attempt > 0)
        record = {"時間": datetime.now(TW).isoformat(), "種類": 種類,
                  "縣市": 縣市, "狀態碼": None, "gzip_KB": None}
        try:
            with requests.get(f"{API_BASE}/{種類}/City/{縣市}",
                    headers={"authorization": f"Bearer {token}", "Accept-Encoding": "gzip"},
                    params={"$format": "JSON", "$select": 欄位}, timeout=(10, 30), stream=True) as r:
                record["狀態碼"] = r.status_code
                wire = r.raw.read(decode_content=False)
                record["傳輸bytes"] = len(wire)
                record["gzip_KB"] = round(len(wire) / 1024, 3)
                if r.status_code == 401 and attempt == 0:
                    continue
                r.raise_for_status()
                body = gzip.decompress(wire) if r.headers.get("Content-Encoding", "").lower() == "gzip" else wire
                data = json.loads(body)
                if not isinstance(data, list) or not data:
                    raise ValueError("站點回應為空或格式異常")
                return data
        except Exception as e:
            record["錯誤類型"] = type(e).__name__
            raise
        finally:
            呼叫紀錄.append(record)
            print("TDX 呼叫", record, flush=True)


def _讀快照(種類, 縣市):
    """開發模式：讀 data/snapshot/ 裡的原始回應（和 API 回傳的格式一樣）。"""
    檔案 = 快照資料夾 / f"{種類.lower()}_{縣市}.json.gz"
    with gzip.open(檔案, "rt", encoding="utf-8") as f:
        return json.load(f)


def _整理站點(資料):
    """站點 API 的 list → 每站一列：StationUID、站名、經度、緯度、車柱數。"""
    表 = pd.DataFrame(
        {
            "StationUID": [d["StationUID"] for d in 資料],
            "站名": [d["StationName"]["Zh_tw"].replace("YouBike2.0_", "") for d in 資料],
            "經度": [d["StationPosition"]["PositionLon"] for d in 資料],
            "緯度": [d["StationPosition"]["PositionLat"] for d in 資料],
            "車柱數": [d.get("BikesCapacity") for d in 資料],
        }
    )
    表["車柱數"] = 表["車柱數"].astype("Int64")  # 有些站沒有車柱數，用可空整數，不會變成小數
    return 表


def _整理即時(資料):
    """即時 API 的 list → 每站一列。

    彰化縣、雲林縣（Moovo）沒有 AvailableReturnBikes，可借車數為 0 的站也沒有 AvailableRentBikes，
    所以用 d.get()：缺的欄位是空值，不是 0。
    """
    表 = pd.DataFrame(
        {
            "StationUID": [d["StationUID"] for d in 資料],
            "ServiceStatus": [d.get("ServiceStatus") for d in 資料],
            "可借車": [d.get("AvailableRentBikes") for d in 資料],
            "可還空位": [d.get("AvailableReturnBikes") for d in 資料],
            "UpdateTime": [d.get("UpdateTime") for d in 資料],
        }
    )
    表[["ServiceStatus", "可借車", "可還空位"]] = 表[["ServiceStatus", "可借車", "可還空位"]].astype("Int64")
    表["UpdateTime"] = pd.to_datetime(表["UpdateTime"], utc=True, errors="raise").dt.tz_convert(TW)
    return 表


def 判斷狀態(表):
    """臺北缺值不補零；0／2 為停用，其他未知狀態另列。"""
    rent, ret = 表["可借車"], 表["可還空位"]
    valid = rent.notna() & ret.notna() & rent.ge(0) & ret.ge(0)
    valid &= rent.mod(1).eq(0) & ret.mod(1).eq(0)
    active = 表["ServiceStatus"].eq(1).fillna(False)
    state = pd.Series("資料不足", index=表.index)
    state[active & valid] = "正常"
    state[active & valid & ret.eq(0)] = "滿站"
    state[active & valid & rent.eq(0)] = "空車"
    state[active & valid & rent.eq(0) & ret.eq(0)] = "空車且滿站"
    state[表["ServiceStatus"].isin([0, 2])] = "暫停營運"
    return state


def _錯誤說明(e):
    """把例外轉成使用者看得懂的原因。"""
    if isinstance(e, requests.HTTPError):
        狀態碼 = e.response.status_code
        return {401: "HTTP 401（金鑰錯誤或 token 失效）", 429: "HTTP 429（呼叫太頻繁）"}.get(狀態碼, f"HTTP {狀態碼}")
    if isinstance(e, requests.Timeout):
        return "連線逾時"
    if isinstance(e, requests.ConnectionError):
        return "連不上 TDX"
    if isinstance(e, KeyError):
        return f"沒有設定環境變數 {e.args[0]}"
    return type(e).__name__


def _更新站點(快取, 縣市, 現在):
    if 現在 < 快取.get("站點下次更新", 現在):
        return
    try:
        table = _整理站點(_呼叫("Station", 縣市, 站點欄位))
        if table["StationUID"].isna().any() or table["StationUID"].duplicated().any():
            raise ValueError("站點代碼缺值或重複")
        快取["站點"] = table
        快取["站點錯誤"] = None
        快取["站點來源"] = "API"
        快取["站點下次更新"] = 現在 + timedelta(hours=站點快取小時)
    except Exception as e:
        快取["站點錯誤"] = "站點資料更新失敗：" + _錯誤說明(e)
        快取["站點下次更新"] = 現在 + timedelta(minutes=失敗後等幾分鐘)
        if "站點" not in 快取:
            快取["站點"] = _整理站點(_讀快照("Station", 縣市))
            快取["站點來源"] = "內附快照"


def _更新即時(快取, 縣市, 現在):
    if 現在 < 快取.get("下次更新", 現在):
        return
    try:
        table = _整理即時(_呼叫("Availability", 縣市, 即時欄位))
        if table["StationUID"].isna().any() or table["StationUID"].duplicated().any():
            raise ValueError("即時代碼缺值或重複")
        if table["UpdateTime"].isna().any():
            raise ValueError("來源更新時間缺值")
        快取.update(即時=table, 抓取時間=現在, 錯誤=None,
                     下次更新=現在+timedelta(minutes=快取分鐘))
    except Exception as e:
        快取["錯誤"] = f"{現在:%H:%M} 更新失敗：{_錯誤說明(e)}"
        快取["下次更新"] = 現在+timedelta(minutes=失敗後等幾分鐘)
        print(快取["錯誤"], flush=True)
        if "即時" not in 快取:
            快取["即時"] = _整理即時(_讀快照("Availability", 縣市))
            快取["抓取時間"] = None


_展示快取 = {}


def 取得即時資料(縣市, 強制快照=False):
    """單一伺服器程序共用快取與鎖；無使用者呼叫時不自行輪詢。"""
    with _鎖:
        使用即時 = 即時模式 and not 強制快照
        cache = (_展示快取 if 即時模式 and 強制快照 else _快取).setdefault(縣市, {})
        now = datetime.now(TW)
        if 使用即時:
            _更新站點(cache, 縣市, now)
            _更新即時(cache, 縣市, now)
        elif "即時" not in cache:
            cache.update(站點=_整理站點(_讀快照("Station", 縣市)),
                         即時=_整理即時(_讀快照("Availability", 縣市)),
                         抓取時間=None, 錯誤=None, 站點錯誤=None, 站點來源="內附快照")
        表 = cache["即時"].merge(cache["站點"], on="StationUID", how="left",
                              indicator=True, validate="one_to_one")
        表["有座標"] = (pd.to_numeric(表["緯度"], errors="coerce").between(-90,90)
                         & pd.to_numeric(表["經度"], errors="coerce").between(-180,180))
        表["站名"] = 表["站名"].fillna(表["StationUID"])
        表["狀態"] = 判斷狀態(表)
        return {"表":表.drop(columns="_merge"),
                "資料時間":表["UpdateTime"].max(), "最早資料時間":表["UpdateTime"].min(),
                "抓取時間":cache.get("抓取時間"),
                "下次更新":cache.get("下次更新") if 使用即時 else None,
                "站點下次更新":cache.get("站點下次更新"),
                "錯誤":cache.get("錯誤"), "站點錯誤":cache.get("站點錯誤"),
                "站點來源":cache.get("站點來源"),
                "沒有座標":int((~表["有座標"]).sum()), "呼叫次數":len(呼叫紀錄)}
