"""Batas daftar HMU. Tidak mengubah audit atau kewenangan pembaca."""
SIZES=(10,20,50,100)
def size(value):
    return int(value) if value in {str(n) for n in SIZES} else 20

def page(value):
    try:
        n=int(value or 1)
        return n if 0<n<=2147483647 else 1
    except (ValueError,TypeError):
        return 1

def bounded_page(requested,total,limit):
    return min(requested,max(1,(total+limit-1)//limit))
