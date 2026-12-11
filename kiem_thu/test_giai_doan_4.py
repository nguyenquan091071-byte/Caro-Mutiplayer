import unittest
from datetime import datetime,timedelta
from may_chu.giai_doan_4 import QuanLyPhien4 as QuanLyPhien, TranDau4 as TranDau, QuanLyRankXP4 as QuanLyRankXP, QuanLyGiaiDau4 as QuanLyGiaiDau

class TestGiaiDoan4(unittest.TestCase):
    def test_khoi_phuc_60_giay(self):
        now=datetime(2026,1,1); q=QuanLyPhien(lambda:now); q.tao('p','u'); q.mat_ket_noi('p'); self.assertIsNotNone(q.khoi_phuc('p'))
    def test_qua_han_60_giay(self):
        now=datetime(2026,1,1); q=QuanLyPhien(lambda:now); q.tao('p','u'); q.mat_ket_noi('p'); now+=timedelta(seconds=61); self.assertIsNone(q.khoi_phuc('p'))
    def test_dung_nguoi_mat_ket_noi_de_xu_thua(self):
        t=TranDau('t','x','o'); now=datetime(2026,1,1); t.mat_ket_noi('o',now); self.assertTrue(t.het_han(now+timedelta(seconds=61))); self.assertEqual(t.ket_qua,'X_THANG')
    def test_khan_gia_chi_nhan_snapshot(self):
        t=TranDau('t','x','o'); nhan=[]; t.them_khan_gia('s',nhan.append); t.nuoc_di('x',0,0,'r1',datetime(2026,1,1)); self.assertEqual(nhan[-1]['ban_co'][0][0],'X'); self.assertEqual(t.luot,'O')
    def test_rank_idempotent_va_gioi_han(self):
        r=QuanLyRankXP(); r.them('a'); r.them('b'); self.assertTrue(r.tinh('m1','a','b')); self.assertFalse(r.tinh('m1','a','b'))
    def test_giai_8_nguoi(self):
        g=QuanLyGiaiDau().tao('g',[str(i) for i in range(8)]); self.assertEqual((len(g.bang_a),len(g.bang_b)),(4,4));
        for i in range(12): g.diem[str(i%4)]+=3
        self.assertEqual(len(QuanLyGiaiDau().vao_ban_ket(g)),2)
