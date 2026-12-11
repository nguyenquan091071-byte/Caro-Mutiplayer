"""Tinh rank/XP idempotent va dieu phoi giai 8 nguoi."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

RANKS={'E':(0,5,0),'D':(250,10,5),'C':(500,15,7),'B':(750,20,10),'A':(1000,30,15)}
XP_THANG=20; XP_THUA=10

class QuanLyRankXP:
    def __init__(self): self.nguoi={}; self.lich_su=[]; self.da_tinh=set()
    def them_nguoi(self, ma: str, bac='E', diem=0, xp=0): self.nguoi[ma]={'bac':bac,'diem':diem,'xp':xp,'cap_do':max(1,min(10,xp//100+1))}
    @staticmethod
    def _bac_theo_diem(diem):
        return max((bac for bac, (muc, _, _) in RANKS.items() if diem >= muc), key=lambda bac:RANKS[bac][0])
    def tinh_ket_qua(self, ma_tran: str, nguoi_thang: str, nguoi_thua: str, xep_hang=True, now=None):
        if not xep_hang or ma_tran in self.da_tinh: return False
        now=now or datetime.now(); a,b=self.nguoi[nguoi_thang],self.nguoi[nguoi_thua]; cap=(now-timedelta(hours=24)); pair=[x for x in self.lich_su if x['cap'] in {(nguoi_thang,nguoi_thua),(nguoi_thua,nguoi_thang)} and x['luc']>=cap]
        if len({x['tran'] for x in pair})>=3: return False
        a['diem']+=RANKS[b['bac']][1]; b['diem']=max(0,b['diem']-RANKS[b['bac']][2]); a['bac']=self._bac_theo_diem(a['diem']); b['bac']=self._bac_theo_diem(b['diem']); a['xp']+=XP_THANG; b['xp']+=XP_THUA
        a['cap_do']=max(a['cap_do'],min(10,a['xp']//100+1)); b['cap_do']=max(b['cap_do'],min(10,b['xp']//100+1)); self.da_tinh.add(ma_tran)
        self.lich_su += [{'tran':ma_tran,'cap':(nguoi_thang,nguoi_thua),'luc':now,'nguoi':nguoi_thang,'delta_xp':XP_THANG},{'tran':ma_tran,'cap':(nguoi_thang,nguoi_thua),'luc':now,'nguoi':nguoi_thua,'delta_xp':XP_THUA}]
        return True

@dataclass
class GiaiDau:
    ma_giai: str
    nguoi_choi: list[str]
    bang_a: list[str] = field(default_factory=list)
    bang_b: list[str] = field(default_factory=list)
    diem: dict[str,int] = field(default_factory=dict)
    ket_qua: list[tuple[str,str,str]] = field(default_factory=list)
    vong: str = 'dang_ky'
    vo_dich: str | None = None

class QuanLyGiaiDau:
    def tao(self, ma_giai: str, nguoi_choi: list[str]) -> GiaiDau:
        if len(nguoi_choi)!=8 or len(set(nguoi_choi))!=8: raise ValueError('giai dau phai co dung 8 nguoi')
        g=GiaiDau(ma_giai,nguoi_choi,nguoi_choi[:4],nguoi_choi[4:]); g.diem={p:0 for p in nguoi_choi}; g.vong='vong_bang'; return g
    def ghi_ket_qua_vong_bang(self,g:GiaiDau,a:str,b:str,thang:str):
        if g.vong!='vong_bang': raise ValueError('khong o vong bang')
        g.ket_qua.append((a,b,thang)); g.diem[thang]+=3
        if len(g.ket_qua)>=12: g.vong='ban_ket'
    def vao_ban_ket(self,g:GiaiDau)->list[tuple[str,str]]:
        def top(bang): return sorted(bang,key=lambda p:g.diem[p],reverse=True)[:2]
        a,b=top(g.bang_a),top(g.bang_b); return [(a[0],b[1]),(b[0],a[1])]
    def ghi_ket_qua_loai_truc_tiep(self,g:GiaiDau,thang:str):
        if g.vong not in ('ban_ket','chung_ket'): raise ValueError('sai vong')
        if g.vong=='ban_ket':
            winners=getattr(g,'ban_ket_thang',[]); winners.append(thang); g.ban_ket_thang=winners
            if len(winners)==2: g.vong='chung_ket'; g.nguoi_vao_chung_ket=tuple(winners)
        else:
            if thang not in getattr(g,'nguoi_vao_chung_ket',()): raise ValueError('nguoi thang khong o chung ket')
            g.vong='ket_thuc'; g.vo_dich=thang
