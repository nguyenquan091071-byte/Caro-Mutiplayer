import socket,threading,unittest
from dung_chung.giao_thuc import encode_message,decode_message,receive_message,FramingError
class TestGiaoThuc(unittest.TestCase):
    def test_encode_decode(self):
        m={'request_id':'1','type':'ECHO','data':{'x':1}}; self.assertEqual(decode_message(encode_message(m)),m)
    def test_cat_goi(self):
        a,b=socket.socketpair(); frame=encode_message({'type':'ECHO','data':{'x':1}})
        t=threading.Thread(target=lambda:[b.send(bytes([x])) for x in frame]); t.start(); self.assertEqual(receive_message(a)['data']['x'],1); t.join(); a.close(); b.close()
    def test_json_sai(self):
        with self.assertRaises(FramingError): decode_message(b'\x00\x00\x00\x08not-json')
