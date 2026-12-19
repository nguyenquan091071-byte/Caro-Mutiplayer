"""4-byte Big Endian length-prefixed JSON framing."""
import json, socket, struct
from typing import Any
HEADER_SIZE=4
MAX_MESSAGE_SIZE=1024*1024
class FramingError(ValueError): pass
class ConnectionClosedError(ConnectionError): pass
def encode_message(message: dict[str,Any], max_size:int=MAX_MESSAGE_SIZE)->bytes:
    if not isinstance(message,dict): raise TypeError('message phai la dict')
    try: payload=json.dumps(message,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    except (TypeError,ValueError) as e: raise FramingError('JSON khong the ma hoa') from e
    if len(payload)>max_size: raise FramingError('goi tin vuot gioi han')
    return struct.pack('!I',len(payload))+payload
def decode_message(frame:bytes,max_size:int=MAX_MESSAGE_SIZE)->dict[str,Any]:
    if len(frame)<4: raise FramingError('thieu header')
    length=struct.unpack('!I',frame[:4])[0]
    if length>max_size or len(frame)!=4+length: raise FramingError('frame sai kich thuoc')
    try: value=json.loads(frame[4:].decode('utf-8'))
    except (UnicodeDecodeError,json.JSONDecodeError) as e: raise FramingError('JSON khong hop le') from e
    if not isinstance(value,dict): raise FramingError('JSON goc phai la object')
    return value
def _read_exactly(sock:socket.socket,size:int)->bytes:
    data=bytearray()
    while len(data)<size:
        chunk=sock.recv(size-len(data))
        if not chunk: raise ConnectionClosedError('peer dong ket noi giua frame')
        data.extend(chunk)
    return bytes(data)
def send_message(sock:socket.socket,message:dict[str,Any],max_size:int=MAX_MESSAGE_SIZE)->None: sock.sendall(encode_message(message,max_size))
def receive_message(sock:socket.socket,max_size:int=MAX_MESSAGE_SIZE)->dict[str,Any]:
    header=_read_exactly(sock,4); length=struct.unpack('!I',header)[0]
    if length>max_size: raise FramingError('goi tin vuot gioi han')
    return decode_message(header+_read_exactly(sock,length),max_size)
