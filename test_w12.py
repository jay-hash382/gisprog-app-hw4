"""W12 離線驗證：不連 TDX，不含真實金鑰。"""
import os
os.environ.pop("TDX_MODE", None)
import unittest, gzip, json, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from unittest.mock import patch
import pandas as pd
import tdx

class DataTests(unittest.TestCase):
    def setUp(self):
        tdx._快取.clear();tdx.呼叫紀錄.clear();tdx.即時模式=False
    def test_snapshot_no_network(self):
        with patch.object(tdx.requests,"get",side_effect=AssertionError("network")), patch.object(tdx.requests,"post",side_effect=AssertionError("network")):
            r=tdx.取得即時資料("Taipei")
            self.assertGreater(len(r["表"]),1800)
            self.assertEqual(r["呼叫次數"],0)
            self.assertIsNone(r["抓取時間"])
            print("snapshot counts",r["表"]["狀態"].value_counts().to_dict(),flush=True)
    def test_shared_concurrency(self):
        tdx.即時模式=True; calls=[]
        def fake(kind,city,fields):
            calls.append(kind);time.sleep(.02)
            return tdx._讀快照(kind,city)
        with patch.object(tdx,"_呼叫",side_effect=fake):
            with ThreadPoolExecutor(max_workers=30) as pool:
                results=list(pool.map(lambda _:tdx.取得即時資料("Taipei"),range(30)))
            self.assertEqual(calls.count("Availability"),1)
            self.assertEqual(calls.count("Station"),1)
            self.assertEqual(len({r["資料時間"] for r in results}),1)
            tdx._快取["Taipei"]["下次更新"]=datetime.now(tdx.TW)-timedelta(seconds=1)
            tdx.取得即時資料("Taipei")
            self.assertEqual(calls.count("Availability"),2)
            self.assertEqual(calls.count("Station"),1)
    def test_last_success_and_cooldown(self):
        tdx.即時模式=True
        with patch.object(tdx,"_呼叫",side_effect=lambda k,c,f:tdx._讀快照(k,c)):
            first=tdx.取得即時資料("Taipei")
        tdx._快取["Taipei"]["下次更新"]=datetime.now(tdx.TW)-timedelta(seconds=1)
        with patch.object(tdx,"_呼叫",side_effect=tdx.requests.Timeout) as request:
            r=tdx.取得即時資料("Taipei");tdx.取得即時資料("Taipei")
            self.assertEqual(request.call_count,1)
            self.assertIn("逾時",r["錯誤"])
            self.assertEqual(r["抓取時間"],first["抓取時間"])
            pd.testing.assert_frame_equal(r["表"],first["表"])
    def test_failure_retry_ten_minutes(self):
        # 用指定時間驗證兩種資料在第 9 分鐘不重試、第 10 分鐘才可重試。
        for updater, deadline in [(tdx._更新即時,"下次更新"),(tdx._更新站點,"站點下次更新")]:
            with self.subTest(deadline=deadline):
                tdx._快取.clear()
                tdx.取得即時資料("Taipei")
                cache=tdx._快取["Taipei"]
                start=datetime.now(tdx.TW)
                with patch.object(tdx,"_呼叫",side_effect=tdx.requests.Timeout) as request:
                    updater(cache,"Taipei",start)
                    self.assertEqual(cache[deadline],start+timedelta(minutes=10))
                    updater(cache,"Taipei",start+timedelta(minutes=9))
                    self.assertEqual(request.call_count,1)
                    updater(cache,"Taipei",start+timedelta(minutes=10))
                    self.assertEqual(request.call_count,2)

    def test_cold_failure(self):
        tdx.即時模式=True
        with patch.object(tdx,"_呼叫",side_effect=tdx.requests.ConnectionError):
            r=tdx.取得即時資料("Taipei")
            self.assertIsNone(r["抓取時間"])
            self.assertTrue(r["錯誤"]);self.assertTrue(r["站點錯誤"])
    def test_missing_values(self):
        table=pd.DataFrame({"ServiceStatus":pd.Series([1,1,1,0,1,1],dtype="Int64"),
                            "可借車":pd.Series([None,0,3,5,0,2],dtype="Int64"),
                            "可還空位":pd.Series([3,4,0,3,0,3],dtype="Int64")})
        self.assertEqual(tdx.判斷狀態(table).tolist(),["資料不足","空車","滿站","暫停營運","空車且滿站","正常"])
    def test_unmatched_retained(self):
        r=tdx.取得即時資料("Taipei")
        tdx._快取["Taipei"]["站點"]=tdx._快取["Taipei"]["站點"].iloc[1:].copy()
        new=tdx.取得即時資料("Taipei")
        self.assertEqual(len(r["表"]),len(new["表"]))
        self.assertEqual(new["沒有座標"],r["沒有座標"]+1)
    def test_timeout_logged(self):
        with patch.object(tdx,"_取得token",return_value="offline-test"),patch.object(tdx.requests,"get",side_effect=tdx.requests.Timeout):
            with self.assertRaises(tdx.requests.Timeout):tdx._呼叫("Availability","Taipei",tdx.即時欄位)
        self.assertEqual(len(tdx.呼叫紀錄),1)
        self.assertIsNone(tdx.呼叫紀錄[0]["gzip_KB"])

class MapTests(unittest.TestCase):
    def test_map_update(self):
        import app
        tdx.即時模式=False;tdx._快取.clear()
        table=app.即時表(tdx.取得即時資料("Taipei"))
        m=app.建立地圖(table)
        try:
            app.更新地圖(m,table,"全市")
            m.zoom=15;m.center=(25.04,121.55)
            count=len(m.layers)
            for _ in range(3):app.更新地圖(m,table,"全市")
            self.assertEqual(m.zoom,15)
            self.assertEqual(tuple(m.center),(25.04,121.55))
            self.assertEqual(len(m.layers),count)
            self.assertEqual(len(m.站點圖層.data["features"]),int(table["有座標"].sum()))
            m.點擊站點(feature=m.站點圖層.data["features"][0])
            self.assertIn("可還空位",m.資訊視窗.value)
        finally:app.關閉地圖(m)

if __name__=="__main__":unittest.main(verbosity=2)
