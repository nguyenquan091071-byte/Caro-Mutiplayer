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
        if self.ket_qua or nguoi not in (self.nguoi_x,self.nguoi_o) or (nguoi==self.nguoi_x and self.luot!='X') or (nguoi==self.nguoi_o and self.luot!='O'): raise ValueError('nuoc di khong hop le')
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

RANKS4={'E':(0,5,0),'D':(250,10,5),'C':(500,15,7),'B':(750,20,10),'A':(1000,30,15)}

class QuanLyRankXP4:
    def __init__(self, csdl=None): self.nguoi={}; self.da_tinh=set(); self.csdl=csdl
    def them(self, ma, bac='E', diem=0, xp=0):
        if self.csdl:
            ho_so=self.csdl.lay_nguoi_choi(ma)
            if ho_so:
                bac=ho_so['bac_xep_hang']; diem=ho_so['diem_xep_hang']; xp=ho_so['diem_kinh_nghiem']
        self.nguoi[ma]={'bac':bac,'diem':diem,'xp':xp,'cap_do':max(1,min(10,xp//100+1))}
    @staticmethod
    def _bac(diem): return max((bac for bac,(muc,_,_) in RANKS4.items() if diem>=muc),key=lambda bac:RANKS4[bac][0])
    def tinh(self, ma_tran, thang, thua):
        if ma_tran in self.da_tinh: return False
        a,b=self.nguoi[thang],self.nguoi[thua]
        old_a,old_b=dict(a),dict(b)
        a['diem']+=RANKS4[b['bac']][1]; b['diem']=max(0,b['diem']-RANKS4[b['bac']][2])
        a['bac']=self._bac(a['diem']); b['bac']=self._bac(b['diem'])
        a['xp']+=20; b['xp']+=10
        for player in (a,b): player['cap_do']=max(1,min(10,player['xp']//100+1))
        try:
            if self.csdl:
                cap_nhat={ma:{'bac':player['bac'],'diem':player['diem'],'xp':player['xp'],'cap_do':player['cap_do']} for ma,player in ((thang,a),(thua,b))}
                if hasattr(self.csdl,'cap_nhat_rank_xp_batch'): self.csdl.cap_nhat_rank_xp_batch(cap_nhat)
                else:
                    for ma, player in ((thang,a),(thua,b)):
                        self.csdl.cap_nhat_rank_xp(ma, player['bac'], player['diem'], player['xp'], player['cap_do'])
        except Exception:
            a.clear(); a.update(old_a); b.clear(); b.update(old_b)
            raise
        self.da_tinh.add(ma_tran); return True

@dataclass
class GiaiDau4:
    ma_giai: str; nguoi_choi: list[str]=field(default_factory=list); bang_a: list[str]=field(default_factory=list); bang_b: list[str]=field(default_factory=list); diem: dict[str,int]=field(default_factory=dict); vong: str='dang_ky'; vo_dich: str|None=None; ket_qua: list[tuple[str,str,str]]=field(default_factory=list); ban_ket_thang: list[str]=field(default_factory=list); ban_ket_cap_da_xu_ly: list[tuple[str,str]]=field(default_factory=list); chung_ket: tuple[str,str]|None=None

class QuanLyGiaiDau4:
    def tao(self, ma_giai, nguoi=None):
        g=GiaiDau4(ma_giai)
        for p in (nguoi or []): self.dang_ky(g,p)
        return g
    def dang_ky(self,g,nguoi):
        if g.vong!='dang_ky' or nguoi in g.nguoi_choi or len(g.nguoi_choi)>=8: raise ValueError('khong the dang ky giai')
        g.nguoi_choi.append(nguoi); g.diem[nguoi]=0
        if len(g.nguoi_choi)==8: self.bat_dau(g)
    def huy_dang_ky(self,g,nguoi):
        if g.vong!='dang_ky' or nguoi not in g.nguoi_choi: raise ValueError('khong the huy dang ky')
        g.nguoi_choi.remove(nguoi); g.diem.pop(nguoi,None)
    def bat_dau(self,g):
        if g.vong!='dang_ky' or len(g.nguoi_choi)!=8 or len(set(g.nguoi_choi))!=8: raise ValueError('giai dau can dung 8 nguoi')
        g.bang_a=g.nguoi_choi[:4]; g.bang_b=g.nguoi_choi[4:]; g.vong='vong_bang'
    def ghi_vong_bang(self,g,a,b,thang):
        cung_bang=(a in g.bang_a and b in g.bang_a) or (a in g.bang_b and b in g.bang_b)
        if g.vong!='vong_bang' or a==b or not cung_bang or thang not in (a,b,'HOA'): raise ValueError('ket qua vong bang khong hop le')
        if any({x,y}=={a,b} for x,y,_ in g.ket_qua): raise ValueError('tran da co ket qua')
        g.ket_qua.append((a,b,thang))
        if thang == 'HOA': g.diem[a]+=1; g.diem[b]+=1
        else: g.diem[thang]+=3
        if len(g.ket_qua)>=12: g.vong='ban_ket'
    def vao_ban_ket(self,g):
        if g.vong not in ('ban_ket','vong_bang'): raise ValueError('chua den vong ban ket')
        top=lambda x: sorted(x,key=lambda p:g.diem[p],reverse=True)[:2]; a,b=top(g.bang_a),top(g.bang_b); return [(a[0],b[1]),(b[0],a[1])]
    def ghi_ket_qua_loai_truc_tiep(self,g,thang):
        if g.vong=='ban_ket':
            pair=next((tuple(sorted(p)) for p in self.vao_ban_ket(g) if thang in p),None)
            if pair is None or pair in g.ban_ket_cap_da_xu_ly: raise ValueError('cap ban ket khong hop le hoac da co ket qua')
            g.ban_ket_cap_da_xu_ly.append(pair)
            g.ban_ket_thang.append(thang)
            if len(g.ban_ket_thang)==2: g.chung_ket=tuple(g.ban_ket_thang); g.vong='chung_ket'
        elif g.vong=='chung_ket':
            if thang not in g.chung_ket: raise ValueError('nguoi thang khong o chung ket')
            g.vo_dich=thang; g.vong='ket_thuc'
        else: raise ValueError('sai vong')
    def xu_thua_60s(self,g,nguoi,begun_at,now,doi_thu=None):
        if now-begun_at < timedelta(seconds=60): raise ValueError('chua het han 60 giay')
        if g.vong=='vong_bang':
            if doi_thu is None or (nguoi not in g.diem or doi_thu not in g.diem): raise ValueError('thieu cap dau vong bang')
            self.ghi_vong_bang(g,nguoi,doi_thu,doi_thu)
            return
        if g.vong=='ban_ket':
            pair=next((p for p in self.vao_ban_ket(g) if nguoi in p),None)
        elif g.vong=='chung_ket': pair=g.chung_ket if g.chung_ket and nguoi in g.chung_ket else None
        else: raise ValueError('khong co tran dang cho xu ly')
        if not pair: raise ValueError('nguoi choi khong thuoc cap dau')
        self.ghi_ket_qua_loai_truc_tiep(g,next(p for p in pair if p!=nguoi))

class MayChuGiaiDoan4:
    def __init__(self, clock=datetime.now, csdl=None): self.clock=clock; self.phien=QuanLyPhien4(clock); self.tran={}; self.rank=QuanLyRankXP4(csdl)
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
