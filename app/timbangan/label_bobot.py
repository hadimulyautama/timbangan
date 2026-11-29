"""Label hasil tersimpan saja; tidak dipakai input, wire atau perhitungan."""
from decimal import Decimal,InvalidOperation,ROUND_HALF_UP


def kg_hasil_tampilan(nilai):
    if nilai is None:
        return '-'
    try:
        n=Decimal(str(nilai))
    except (ValueError,TypeError,InvalidOperation):
        return 'Bobot belum tersedia'
    if not n.is_finite():
        return 'Bobot belum tersedia'
    if abs(n)<Decimal('0.01'):
        # Nol tetap menyisakan tanda negatif bila catatan historis negatif.
        n=Decimal('-0.00') if n.is_signed() else Decimal('0.00')
    teks=format(n.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP),',.2f')
    return teks.replace(',','_').replace('.',',').replace('_','.')+' kg'
