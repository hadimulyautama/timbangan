from app.timbangan.barang_masuk.presentation.serializers import project as incoming
from app.timbangan import format as fmt

def project(model):
    data=incoming(model)
    data['formulir']['jasa']=True
    # Labels are formatted on the server; the client does not infer owners,
    # eligibility, masses or create a synthetic order/customer relationship.
    data['formulir']['pesanan']=[dict(id=str(p.id),label=f'{p.kode} · {p.nama_pelanggan} · {fmt.kg(p.berat_kg)}'+(f' · {p.truk} truk' if p.truk else '')) for p in model['raw']['orders']]
    return data
