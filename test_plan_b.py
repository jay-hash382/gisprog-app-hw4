import unittest
from unittest.mock import patch
import tdx
import plan_b


class PlanTests(unittest.TestCase):
    def setUp(self):
        with patch.object(tdx, "即時模式", True), patch.object(tdx, "_呼叫") as api:
            self.table = tdx.取得即時資料("Taipei", True)["表"]
            api.assert_not_called()

    def test_empty_nearest(self):
        card = plan_b.卡片(self.table, "科技大樓", "大安森林公園", 500)
        self.assertIn("可借 0 輛", card)
        self.assertIn("復興南路二段273號前", card)
        self.assertIn("02　還車", card)

    def test_closed(self):
        card = plan_b.卡片(self.table.assign(ServiceStatus=0), "科技大樓", "市政府", 300)
        self.assertIn("沒有可借車輛", card)
        self.assertIn("travelmode=transit", card)

    def test_full(self):
        card = plan_b.卡片(self.table.assign(可還空位=0), "科技大樓", "市政府", 500)
        self.assertIn("沒有可還空位", card)
