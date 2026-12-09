"""Report inputs and permissions, without HTTP/ORM/database types."""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol
from hmu_identitas import peran

class FilterTidakSah(ValueError): pass
class SesiBerubah(ValueError): pass

@dataclass(frozen=True)
class Periode:
    dari: date
    sampai: date
    halaman: int = 1
    ukuran: int = 20

    def validasi(self):
        if (type(self.dari) is not date or type(self.sampai) is not date
            or type(self.halaman) is not int or not 1 <= self.halaman <= 2**31-1
            or type(self.ukuran) is not int or self.ukuran not in (10,20,50,100)):
            raise FilterTidakSah('Periode atau ukuran daftar tidak sah.')
        return self

    @classmethod
    def parse(cls, dari, sampai, halaman, ukuran, today):
        # Preserve _rentang: either malformed date resets BOTH endpoints;
        # reversed periods stay valid and produce no period rows.
        try:
            a=date.fromisoformat(dari) if dari else today-timedelta(days=30)
            b=date.fromisoformat(sampai) if sampai else today
        except (ValueError,TypeError):
            a,b=today-timedelta(days=30),today
        try:p,n=int(halaman),int(ukuran)
        except (ValueError,TypeError):raise FilterTidakSah('Halaman atau ukuran daftar tidak sah.')
        return cls(a,b,p,n).validasi()

class Repository(Protocol):
    async def ringkasan(self, actor, f:Periode): ...
    async def selisih(self, f:Periode): ...

def periksa(actor):
    if actor is None or not actor.is_admin or not peran.admin_keatas(peran.dari_timbangan(actor.role)):
        raise PermissionError('Laporan hanya tersedia untuk Admin.')

def periksa_scope(scope, expected):
    if expected and expected != scope:raise SesiBerubah('Sesi berubah. Muat ulang laporan.')
