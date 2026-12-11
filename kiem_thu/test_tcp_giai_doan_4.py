import threading,time,unittest,uuid
from may_chu.giai_doan_4 import MayChuGiaiDoan4,MayChuTCP4
from dung_chung.giao_thuc import send_message,receive_message
import socket

class TestTCPGiaiDoan4(unittest.TestCase):
    def test_socket_create_match_and_move(self):
        server=MayChuTCP4(MayChuGiaiDoan4(),port=0); server.mo_cong(); thread=threading.Thread(target=server.chay,daemon=True); thread.start()
        try:
            with socket.create_connection(('127.0.0.1',server.port)) as x:
                for req in ({'request_id':'s1','type':'CREATE_SESSION','data':{'ma_phien':'px','ma_nguoi_choi':'x'}},{'request_id':'s2','type':'CREATE_SESSION','data':{'ma_phien':'po','ma_nguoi_choi':'o'}},{'request_id':'m1','type':'CREATE_MATCH','data':{'ma_tran':'t','ma_phien_x':'px','ma_phien_o':'po'}},{'request_id':'mv','type':'MOVE','data':{'ma_tran':'t','ma_nguoi_choi':'x','so_dong':0,'so_cot':0}}):
                    send_message(x,req); self.assertEqual(receive_message(x)['status'],'SUCCESS')
        finally: server.dung()
