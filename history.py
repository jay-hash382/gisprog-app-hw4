"""沿用 W14 課堂範例的連線與查詢方式，統計臺北市 HW10 快照。"""
from pathlib import Path

import duckdb

資料夾 = Path(__file__).resolve().parent / "data" / "history"
_con = duckdb.connect(config={"threads": 2})
# 保留缺行政區的站，以便在頁面上交代有多少站次沒進分區統計。
_con.execute("""
    CREATE TABLE 歷史 AS
    SELECT timezone('Asia/Taipei', k.抓取時間) AS 抓取時間,
           k.StationUID, n.鄉鎮市區, k.AvailableRentBikes = 0 AS 空車
    FROM read_parquet(?) k
    LEFT JOIN read_parquet(?) n USING (StationUID)
    WHERE k.ServiceStatus = 1 AND k.AvailableRentBikes >= 0
""", [(資料夾 / "availability/Taipei_*.parquet").as_posix(),
      (資料夾 / "站點鄉鎮_Taipei.parquet").as_posix()])
_con.execute("SET enable_external_access = false")


def _查詢(sql, 參數=None):
    """執行一段 SQL，回傳 pandas DataFrame。

    同一個連線不能同時給好幾個使用者用，所以每次查詢開一個自己的 cursor，查完就關。
    """
    with _con.cursor() as cur:
        return cur.execute(sql, 參數 or []).df()


def 資料概況():
    return _查詢("""
        SELECT count(DISTINCT 抓取時間) AS 快照數, min(抓取時間) AS 開始,
               max(抓取時間) AS 結束, count(*) AS 有效站次,
               count(DISTINCT StationUID) FILTER (WHERE 鄉鎮市區 IS NULL) AS 未配對站,
               count(*) FILTER (WHERE 鄉鎮市區 IS NULL) AS 未配對站次
        FROM 歷史
    """).iloc[0].to_dict()


def 鄉鎮清單():
    return _查詢("SELECT DISTINCT 鄉鎮市區 FROM 歷史 WHERE 鄉鎮市區 IS NOT NULL ORDER BY 1").鄉鎮市區.tolist()


def 鄉鎮小時(鄉鎮):
    """依實際日期及小時分組，保留完整精度到畫面再四捨五入。"""
    return _查詢("""
        SELECT date_trunc('hour', 抓取時間) AS 小時,
               count(DISTINCT 抓取時間) AS 快照數, count(*) AS 站次,
               count(*) FILTER (WHERE 空車) AS 空車站次,
               空車站次 / 站次 AS 空車比例
        FROM 歷史 WHERE 鄉鎮市區 = ?
        GROUP BY 1 ORDER BY 1
    """, [鄉鎮])
