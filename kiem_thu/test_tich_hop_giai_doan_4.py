import unittest
from datetime import datetime,timedelta
from may_chu.khoi_chay_may_chu import MayChuGiaiDoan4

class TestTichHopGiaiDoan4(unittest.TestCase):
    def test_session_tran_khan_gia_rank(self):
        now=datetime(2026,1,1); server=MayChuGiaiDoan4(lambda:now)
        server.tao_phien('px','x'); server.tao_phien('po','o'); server.tao_tran('t','px','po')
        snapshots=[]; server.xem_tran('t','spectator',snapshots.append)
        server.danh_dau_nuoc_di('t','x',0,0,'r1'); now+=timedelta(seconds=3); server.danh_dau_nuoc_di('t','o',1,0,'r2')
        for i in range(1,4):
            now+=timedelta(seconds=3); server.danh_dau_nuoc_di('t','x',0,i,'x'+str(i)); now+=timedelta(seconds=3); server.danh_dau_nuoc_di('t','o',1,i,'o'+str(i))
        now+=timedelta(seconds=3); server.danh_dau_nuoc_di('t','x',0,4,'win'); self.assertEqual(snapshots[-1]['ket_qua'],'X_THANG'); self.assertTrue(server.ket_thuc_va_tinh_diem('t'))
        self.assertFalse(server.ket_thuc_va_tinh_diem('t'))

    def test_reconnect_va_timeout(self):
        now=datetime(2026,1,1); server=MayChuGiaiDoan4(lambda:now); server.tao_phien('px','x'); server.tao_phien('po','o'); server.tao_tran('t','px','po'); server.mat_ket_noi('po'); now+=timedelta(seconds=61); self.assertEqual(server.tran['t'].het_han_mat_ket_noi(now),True); self.assertEqual(server.tran['t'].ket_qua,'X_THANG')
