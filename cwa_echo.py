"""氣象署 O-A0059-001，擷取北臺灣格網。"""
from datetime import datetime
from threading import Lock
from time import monotonic

import numpy as np
import requests
from pyproj import Transformer
from starlette.responses import JSONResponse

URL = "https://cwaopendata.s3.ap-northeast-1.amazonaws.com/Observation/O-A0059-001.json"
_lock = Lock()
_until = 0
_frame = None


def convert(doc):
    data = doc["cwaopendata"]
    ds = data["dataset"]
    p = ds["datasetInfo"]["parameterSet"]
    if data["dataid"] != "O-A0059-001" or "TWD67" not in ds["contents"]["contentDescription"]:
        raise ValueError("unexpected source")
    if tuple(float(p[k]) for k in ("StartPointLongitude", "StartPointLatitude", "GridResolution",
                                  "GridDimensionX", "GridDimensionY")) != (115, 18, .0125, 921, 881):
        raise ValueError("unexpected grid")
    dt = datetime.fromisoformat(p["DateTime"])
    if not dt.tzinfo:
        raise ValueError("missing timezone")
    grid = np.fromstring(ds["contents"]["content"], sep=",", dtype=np.float32).reshape(881, 921)
    # 等距 Web Mercator 像素中心反查 TWD67 格點，以臺灣 TM2 近似轉換。
    x, y = Transformer.from_crs(4326, 3857, always_xy=True).transform([120.5, 122.5], [24, 26])
    xx, yy = np.meshgrid(np.linspace(*x, 640, endpoint=False)+(x[1]-x[0])/1280,
                         np.linspace(*y[::-1], 640, endpoint=False)-(y[1]-y[0])/1280)
    e, n = Transformer.from_crs(3857, 3826, always_xy=True).transform(xx, yy)
    lon, lat = Transformer.from_crs(3828, 3821, always_xy=True).transform(
        e-807.8-0.00001549*e-0.000006521*n, n+248.6-0.00001549*n-0.000006521*e)
    values = grid[np.rint((lat-18)*80).astype(int), np.rint((lon-115)*80).astype(int)]
    from PIL import Image
    import base64
    import io
    palette = np.array([[0,0,0,0], [80,200,255,255], [0,105,245,255], [0,175,85,255],
                        [255,213,0,255], [255,125,0,255], [220,20,40,255], [165,0,180,255]], dtype="uint8")
    image = Image.fromarray(palette[np.digitize(values, [5,15,25,35,40,45,55])])
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return dict(time=int(dt.timestamp()), png=base64.b64encode(buf.getvalue()).decode())


def radar(request):
    global _until, _frame
    with _lock:
        if monotonic() >= _until:
            try:
                response = requests.get(URL, timeout=(4, 12))
                response.raise_for_status()
                _frame = convert(response.json())
                _until = monotonic()+300
            except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
                _until = monotonic()+60
                _frame = None
        return JSONResponse(_frame, status_code=200 if _frame else 503)
