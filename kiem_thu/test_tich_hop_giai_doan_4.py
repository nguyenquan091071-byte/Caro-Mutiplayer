import unittest
from datetime import datetime,timedelta
from may_chu.giai_doan_4 import MayChuGiaiDoan4

class TestTichHopGiaiDoan4(unittest.TestCase):
    def test_session_tran_khan_gia_rank(self):
        now=datetime(2026,1,1); server=MayChuGiaiDoan4(lambda:now)
        server.tao_phien('px','x'); server.tao_phien('po','o'); server.tao_tran('t','px','po')
        snapshots=[]; server.tran['t'].them_khan_gia('spectator',snapshots.append)
        server.tran['t'].nuoc_di('x',0,0,'r1',now); now+=timedelta(seconds=3); server.tran['t'].nuoc_di('o',1,0,'r2',now)
        for i in range(1,4):
            now+=timedelta(seconds=3); server.tran['t'].nuoc_di('x',0,i,'x'+str(i),now); now+=timedelta(seconds=3); server.tran['t'].nuoc_di('o',1,i,'o'+str(i),now)
        now+=timedelta(seconds=3); server.tran['t'].nuoc_di('x',0,4,'win',now); self.assertEqual(snapshots[-1]['ket_qua'],'X_THANG'); self.assertTrue(server.rank.tinh('t','x','o'))
        self.assertFalse(server.rank.tinh('t','x','o'))

    def test_reconnect_va_timeout(self):
        now=datetime(2026,1,1); server=MayChuGiaiDoan4(lambda:now); server.tao_phien('px','x'); server.tao_phien('po','o'); server.tao_tran('t','px','po'); server.tran['t'].mat_ket_noi('o',now); now+=timedelta(seconds=61); self.assertEqual(server.tran['t'].het_han(now),True); self.assertEqual(server.tran['t'].ket_qua,'X_THANG')
