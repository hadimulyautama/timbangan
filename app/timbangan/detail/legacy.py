"""Compatibility port for existing Native policy; never a second write rule."""
from types import SimpleNamespace
from datetime import datetime
from app.timbangan import service
from app.timbangan.models import ROLE_SUPERADMIN

class CanonicalPolicy:
    def permits(self,t,actor,lock):
        x=SimpleNamespace(**t)
        for k in ('created_at','timbang1_waktu','timbang2_waktu','timbang2_waktu_sistem'):
            if getattr(x,k):setattr(x,k,datetime.fromisoformat(getattr(x,k)))
        x.selesai=t['status_tiket'] in ('SELESAI','DITUTUP_PAKSA')
        can,reason=service.boleh_mengubah(x,actor,lock)
        return {'correct':can,'reason':reason,'other':(service.boleh_membatalkan(actor,x) and x.status_transaksi!='VOID') or actor.role==ROLE_SUPERADMIN}
