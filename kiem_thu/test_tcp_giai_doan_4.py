import threading,time,unittest,uuid
from may_chu.khoi_chay_may_chu import MayChuGiaiDoan4,MayChuTCP
from may_khach.ket_noi_mang import KetNoiMang

class TestTCPGiaiDoan4(unittest.TestCase):
    def test_socket_create_match_and_move(self):
        server=MayChuTCP(MayChuGiaiDoan4(),port=0); server.mo_cong(); thread=threading.Thread(target=server.chay,daemon=True); thread.start()
        try:
            with KetNoiMang(port=server.port).ket_noi() as x, KetNoiMang(port=server.port).ket_noi() as o:
                x.gui({'request_id':'s1','type':'CREATE_SESSION','data':{'ma_phien':'px','ma_nguoi_choi':'x'}}); o.gui({'request_id':'s2','type':'CREATE_SESSION','data':{'ma_phien':'po','ma_nguoi_choi':'o'}})
                self.assertEqual(x.gui({'request_id':'m1','type':'CREATE_MATCH','data':{'ma_tran':'t','ma_phien_x':'px','ma_phien_o':'po'}})['status'],'SUCCESS')
                self.assertEqual(x.gui({'request_id':'mv','type':'MOVE','data':{'ma_tran':'t','ma_nguoi_choi':'x','so_dong':0,'so_cot':0}})['status'],'SUCCESS')
        finally: server.dung()
