"""Các nghiệp vụ Giai đoạn 4 độc lập, tích hợp với framing hiện có."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import socket, threading
from dung_chung.giao_thuc import receive_message, send_message, ConnectionClosedError, FramingError

@dataclass
class Phien4:
    ma_phien: str
    ma_nguoi_choi: str
    ma_tran: str | None = None
    mat_luc: datetime | None = None

class QuanLyPhien4:
    def __init__(self, clock=datetime.now): self.clock=clock; self.phien={}
    def tao(self, ma_phien, ma_nguoi): self.phien[ma_phien]=Phien4(ma_phien,ma_nguoi); return self.phien[ma_phien]
    def gan_tran(self, ma_phien, ma_tran): self.phien[ma_phien].ma_tran=ma_tran
    def mat_ket_noi(self, ma_phien):
        p=self.phien[ma_phien]; p.mat_luc=self.clock(); return p.mat_luc+timedelta(seconds=60)
    def khoi_phuc(self, ma_phien):
        p=self.phien.get(ma_phien)
        if not p or (p.mat_luc and self.clock()-p.mat_luc>timedelta(seconds=60)): return None
        p.mat_luc=None; return p

class TranDau4:
    def __init__(self, ma_tran, nguoi_x, nguoi_o):
        self.ma_tran=ma_tran; self.nguoi_x=nguoi_x; self.nguoi_o=nguoi_o; self.ban_co=[['' for _ in range(19)] for _ in range(19)]; self.luot='X'; self.ket_qua=None; self.mat_luc=None; self.khan_gia={}; self._requests=set()
    def snapshot(self): return {'ma_tran':self.ma_tran,'ban_co':self.ban_co,'luot':self.luot,'ket_qua':self.ket_qua}
    def them_khan_gia(self, ma, callback): self.khan_gia[ma]=callback; callback(self.snapshot())
    def roi_khan_gia(self, ma): self.khan_gia.pop(ma,None)
    def nuoc_di(self, nguoi, dong, cot, request_id, now):
        if request_id in self._requests: raise ValueError('request_id da xu ly')
        if self.ket_qua or nguoi not in (self.nguoi_x,self.nguoi_o) or (nguoi=='x' and self.luot!='X') or (nguoi=='o' and self.luot!='O'): raise ValueError('nuoc di khong hop le')
        if not (0<=dong<19 and 0<=cot<19) or self.ban_co[dong][cot]: raise ValueError('vi tri khong hop le')
        ky_hieu='X' if nguoi==self.nguoi_x else 'O'; self.ban_co[dong][cot]=ky_hieu; self._requests.add(request_id)
        if self._thang(dong,cot,ky_hieu): self.ket_qua=ky_hieu+'_THANG'
        else: self.luot='O' if self.luot=='X' else 'X'
        s=self.snapshot()
        for cb in list(self.khan_gia.values()): cb(s)
        return s
    def _thang(self,r,c,k):
        for dr,dc in ((1,0),(0,1),(1,1),(1,-1)):
            n=1
            for sign in (-1,1):
                rr,cc=r+sign*dr,c+sign*dc
                while 0<=rr<19 and 0<=cc<19 and self.ban_co[rr][cc]==k: n+=1; rr+=sign*dr; cc+=sign*dc
            if n>=5: return True
        return False
    def mat_ket_noi(self, nguoi, now): self.mat_luc=(nguoi,now); return now+timedelta(seconds=60)
    def het_han(self, now):
        if self.mat_luc and now-self.mat_luc[1]>timedelta(seconds=60): self.ket_qua=('O_THANG' if self.mat_luc[0]==self.nguoi_x else 'X_THANG'); return True
        return False

class QuanLyRankXP4:
    def __init__(self): self.nguoi={}; self.da_tinh=set()
    def them(self, ma): self.nguoi[ma]={'bac':'E','diem':0,'xp':0,'cap_do':1}
    def tinh(self, ma_tran, thang, thua):
        if ma_tran in self.da_tinh: return False
        a,b=self.nguoi[thang],self.nguoi[thua]; a['diem']+=20; b['diem']=max(0,b['diem']-5); a['xp']+=20; b['xp']+=10; a['bac']='B' if a['diem']>=750 else a['bac']; self.da_tinh.add(ma_tran); return True

@dataclass
class GiaiDau4:
    ma_giai: str; nguoi_choi: list[str]; bang_a: list[str]; bang_b: list[str]; diem: dict[str,int]=field(default_factory=dict); vong: str='vong_bang'; vo_dich: str|None=None

class QuanLyGiaiDau4:
    def tao(self, ma_giai, nguoi):
        if len(nguoi)!=8 or len(set(nguoi))!=8: raise ValueError('giai dau phai co dung 8 nguoi')
        return GiaiDau4(ma_giai,nguoi,nguoi[:4],nguoi[4:],{p:0 for p in nguoi})
    def ghi_vong_bang(self,g,a,b,thang): g.diem[thang]+=3
    def vao_ban_ket(self,g):
        top=lambda x: sorted(x,key=lambda p:g.diem[p],reverse=True)[:2]; a,b=top(g.bang_a),top(g.bang_b); return [(a[0],b[1]),(b[0],a[1])]

class MayChuGiaiDoan4:
    def __init__(self, clock=datetime.now): self.clock=clock; self.phien=QuanLyPhien4(clock); self.tran={}; self.rank=QuanLyRankXP4()
    def tao_phien(self,p,u): self.phien.tao(p,u); self.rank.them(u)
    def tao_tran(self,t,px,po): self.tran[t]=TranDau4(t,self.phien.phien[px].ma_nguoi_choi,self.phien.phien[po].ma_nguoi_choi); self.phien.gan_tran(px,t); self.phien.gan_tran(po,t); return self.tran[t].snapshot()
    def xu_ly_goi(self, req, sock=None):
        rid=req.get('request_id','unknown'); typ=req.get('type'); d=req.get('data') or {}
        try:
            if typ=='CREATE_SESSION': self.tao_phien(d['ma_phien'],d['ma_nguoi_choi']); result={'ma_phien':d['ma_phien']}
            elif typ=='CREATE_MATCH': result=self.tao_tran(d['ma_tran'],d['ma_phien_x'],d['ma_phien_o'])
            elif typ=='MOVE': result=self.tran[d['ma_tran']].nuoc_di(d['ma_nguoi_choi'],d['so_dong'],d['so_cot'],rid,self.clock())
            else: raise ValueError('loai request khong duoc ho tro')
            return {'request_id':rid,'type':typ+'_RESULT','status':'SUCCESS','data':result,'error':None}
        except (KeyError,ValueError) as e: return {'request_id':rid,'type':'ERROR','status':'ERROR','data':{},'error':{'code':'INVALID_REQUEST','message':str(e)}}

class MayChuTCP4:
    def __init__(self, bo=None, host='127.0.0.1', port=0): self.bo=bo or MayChuGiaiDoan4(); self.host=host; self.port=port; self.server=None
    def mo_cong(self): self.server=socket.socket(); self.server.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); self.server.bind((self.host,self.port)); self.server.listen(10); self.port=self.server.getsockname()[1]
    def chay(self):
        while self.server:
            try: c,_=self.server.accept()
            except OSError: break
            threading.Thread(target=self._phuc_vu,args=(c,),daemon=True).start()
    def _phuc_vu(self,c):
        with c:
            try:
                while True: send_message(c,self.bo.xu_ly_goi(receive_message(c),c))
            except (ConnectionClosedError,FramingError,OSError): pass
    def dung(self):
        if self.server: self.server.close(); self.server=None
