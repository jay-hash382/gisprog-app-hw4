"""轉乘頁資料層；不啟動背景工作。"""
import base64
import gzip
import json
import threading
import time
from functools import lru_cache
from pathlib import Path

import requests
import zlib
import history
from plan_b import 捷運

ROOT = Path(__file__).parent
lock = threading.Lock()
last = {}
retry = {}


def pack(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    return base64.b64encode(gzip.compress(raw, compresslevel=3, mtime=0)).decode()


@lru_cache(maxsize=1)
def network():
    data = json.loads(gzip.decompress((ROOT / 'network.json.gz').read_bytes()))
    data['districts'] = json.loads((ROOT/'district_lookup.json').read_text(encoding='utf8'))['對照']
    data['metro'] = [[k,*v] for k,v in 捷運.items()]
    return pack(data)


@lru_cache(maxsize=1)
def replay():
    frames = []
    df = history._查詢("SELECT 抓取時間, StationUID, 空車 FROM 歷史 ORDER BY 抓取時間")
    for t, group in df.groupby('抓取時間'):
        frames.append([t.strftime('%H:%M'), dict(zip(group.StationUID,group.空車.astype(int)))])
    return pack(frames)


def arrivals(snapshot, gps=False):
    name = "BusData" if gps else "EstimateTime"
    with lock:
        if not snapshot and time.monotonic() >= retry.get(name, 0):
            try:
                r = requests.get('https://tcgbusfs.blob.core.windows.net/blobbus/Get'+name+'.gz',timeout=(3,6))
                r.raise_for_status()
                buf = r.content
                obj = json.loads(gzip.decompress(buf) if buf.startswith(b'\x1f\x8b') else buf)
                if not obj['BusInfo'] or not obj['EssentialInfo']['UpdateTime']:
                    raise ValueError('缺少班次')
                last[name] = obj
            except (ValueError, KeyError, TypeError, OSError, EOFError, zlib.error):
                last[name] = None
            retry[name] = time.monotonic() + 60
        live = not snapshot and last.get(name) is not None
        data = last[name] if live else json.loads(gzip.decompress((ROOT/('gps.json.gz' if gps else 'arrival.json.gz')).read_bytes()))
        if gps:
            return pack([data['EssentialInfo']['UpdateTime'], live, vehicles(data)])
        eta = {str(i['StopID']):int(i['EstimateTime']) for i in data['BusInfo']
               if str(i.get('EstimateTime','')).isdigit() and str(i.get('GoBack')) in ('0','1')}
        return pack([data['EssentialInfo']['UpdateTime'],live,eta])


def bikes(r):
    cols = ['StationUID','站名','緯度','經度','可借車','可還空位','ServiceStatus']
    table = r['表'].loc[r['表'].有座標,cols]
    return pack(dict(rows=json.loads(table.to_json(orient='values',force_ascii=False)),
                     time=str(r['資料時間'])[:19], first=str(r['最早資料時間'])[:19],
                     fallback=r['抓取時間'] is None,
                     error=' '.join(filter(None,[r['錯誤'],r['站點錯誤']]))))


def vehicles(data):
    points = []
    for r in data['BusInfo']:
        try:
            y, x = float(r['Latitude']), float(r['Longitude'])
            if int(r['RouteID']) > 0 and 24.92 < y < 25.23 and 121.4 < x < 121.69:
                if str(r.get('DutyStatus')) == '1':
                    speed = str(r.get('Speed', ''))
                    points.append([str(r['RouteID']), y, x, r['DataTime'],
                                   int(speed) if speed.isdigit() and int(speed) <= 130 else None])
        except (TypeError, ValueError, KeyError):
            continue
    return points


@lru_cache(maxsize=1)
def _parking_file():
    return json.loads(gzip.decompress((ROOT / 'parking.json.gz').read_bytes()))


def parking_xml(raw):
    from xml.etree import ElementTree as ET
    root = ET.fromstring(raw)

    def count(item, field):
        try:
            return int(item.findtext(field))
        except (TypeError, ValueError):
            return None

    return {'UPDATETIME': root.findtext('UPDATETIME'),
            'park': [{'id': r.findtext('ID'), 'availablecar': count(r, 'AVAILABLECAR'),
                      'availablemotor': count(r, 'AVAILABLEMOTOR')}
                     for r in root.findall('PARK') if r.findtext('ID')]}


def parking(snapshot):
    from xml.etree.ElementTree import ParseError
    from datetime import datetime, timezone, timedelta
    lots, example = _parking_file()
    key = 'parking'
    now = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)

    def parse(data):
        stamp = datetime.strptime(data['UPDATETIME'].replace('CST ', ''),
                                  '%a %b %d %H:%M:%S %Y')
        if (stamp - now).total_seconds() > 60:
            raise ValueError('未來時間')
        spaces = {r['id']: [r.get('availablecar'), r.get('availablemotor')]
                  for r in data['park'] if isinstance(r, dict) and r.get('id')}
        if not any(type(n) is int and n >= 0 for pair in spaces.values() for n in pair):
            raise ValueError('缺少車位回報')
        return stamp, spaces

    if snapshot:
        stamp, sample = parse(example)
        return pack([lots, sample, stamp.strftime('歷史快照 %Y/%m/%d %H:%M 臺灣時間')])
    with lock:
        if time.monotonic() >= retry.get(key, 0):
            try:
                response = requests.get(
                    'https://tcgbusfs.blob.core.windows.net/blobtcmsv/TCMSV_allavailable.xml',
                    timeout=(2, 4))
                response.raise_for_status()
                record = parse(parking_xml(response.content))
                if key not in last or record[0] >= last[key][0]:
                    last[key] = record
                last['parking_error'] = False
            except (OSError, ValueError, TypeError, AttributeError, KeyError, ParseError):
                last['parking_error'] = True
            retry[key] = time.monotonic() + 90
        record = last.get(key)
        failed = last.get('parking_error')
    if not record:
        stamp, sample = parse(example)
        return pack([lots, {}, '更新失敗，內附快照僅供參考', sample,
                     stamp.strftime('%Y/%m/%d %H:%M 臺灣時間')])
    stamp, spaces = record
    label = stamp.strftime('%Y/%m/%d %H:%M 臺灣時間')
    if failed or (now - stamp).total_seconds() > 900:
        reason = '更新失敗' if failed else '超過 15 分鐘'
        return pack([lots, {}, reason + '，僅供參考', spaces, label])
    return pack([lots, spaces, '更新 ' + label])


@lru_cache(maxsize=1)
def road_file():
    return json.loads(gzip.decompress((ROOT / 'curb.json.gz').read_bytes()))


def parse_roads(raw, coords):
    import xml.etree.ElementTree as ET
    from io import BytesIO
    rows = []
    for _, item in ET.iterparse(BytesIO(raw)):
        if item.tag != 'ROAD':
            continue
        get = item.findtext
        key = get('roadSegID')
        try:
            total = int(get('roadSegTotalValue'))
            free = int(get('roadSegAvail'))
            if total > 0 and key and get('roadSegCarType') == '1':
                rows.append([get('roadSegName') or key, *coords.get(key, [None, None, '']),
                             total, free if 0 <= free <= total else None,
                             get('roadSegFee'), get('roadSegtimeStart'), get('roadSegtimeEnd'),
                             get('roadSegUpdatetime'), key])
        except (ValueError, TypeError):
            pass
        item.clear()
    if not rows:
        raise ValueError('無路段資料')
    return rows


def roadside(snapshot):
    from xml.etree.ElementTree import ParseError
    coords, sample = road_file()
    if snapshot:
        return pack(['歷史快照', sample])
    with lock:
        if time.monotonic() >= retry.get('curb', 0):
            try:
                r = requests.get('https://tcgbusfs.blob.core.windows.net/blobtcmsv/TCMSV_roadquery.xml',
                                 timeout=(3, 10))
                r.raise_for_status()
                last['curb'] = parse_roads(r.content, coords)
                last['curb_label'] = '市府回報'
            except (OSError, ValueError, ParseError):
                last['curb_label'] = '更新失敗 · ' + ('上次回報' if 'curb' in last else '歷史快照')
            retry['curb'] = time.monotonic() + 120
        return pack([last['curb_label'], last.get('curb', sample)])
