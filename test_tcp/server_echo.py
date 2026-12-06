import argparse,socket
from dung_chung.giao_thuc import receive_message,send_message,FramingError,ConnectionClosedError
def run(host,port):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); server.bind((host,port)); server.listen(5); print(f'[SERVER] Dang lang nghe tai {host}:{port}')
        while True:
            client,address=server.accept()
            with client:
                print(f'[SERVER] Client ket noi: {address}')
                try:
                    request=receive_message(client); send_message(client,{'request_id':request.get('request_id','unknown'),'type':'ECHO_RESULT','status':'SUCCESS','data':request,'error':None}); print('[SERVER] Da gui phan hoi echo')
                except (FramingError,ConnectionClosedError,OSError) as e: print(f'[SERVER] Loi: {e}')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=5000); a=p.parse_args(); run(a.host,a.port)
