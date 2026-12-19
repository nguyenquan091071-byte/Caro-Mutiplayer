import argparse,socket,uuid
from dung_chung.giao_thuc import receive_message,send_message,FramingError,ConnectionClosedError
def run(host,port,message):
    request={'request_id':str(uuid.uuid4()),'type':'ECHO','data':{'message':message}}
    try:
        with socket.create_connection((host,port),timeout=5) as client:
            print(f'[CLIENT] Da ket noi {host}:{port}'); send_message(client,request); response=receive_message(client); print(f'[CLIENT] Da nhan: {response}')
            print('[CLIENT] KIEM TRA ECHO THANH CONG' if response.get('status')=='SUCCESS' and response.get('data')==request else '[CLIENT] ECHO KHONG KHOP')
    except (FramingError,ConnectionClosedError,OSError) as e: print(f'[CLIENT] Loi: {e}')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=5000); p.add_argument('--message',default='xin chao server'); a=p.parse_args(); run(a.host,a.port,a.message)
