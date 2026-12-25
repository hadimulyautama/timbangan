"""Versi tiket yang naik di setiap perubahan, dan klaim pemakaian tiket.

Menambah dua tabel dan pemicu; tak satu pun kolom atau baris tiket diubah.
Versinya diisi PEMICU, bukan kode aplikasi, karena tiket ditulis dari tiga
tempat: Python, Rust, dan (sampai basis datanya dipisah) PadiFlow.
"""
from alembic import op
import sqlalchemy as sa

revision = '0053_versi_klaim_tiket'
down_revision = '0052_siklus_pengiriman'
branch_labels = depends_on = None

TABEL = ('timbangan_transaksi', 'timbangan_muatan', 'timbangan_penimbangan')


def _sql_fungsi(skema: str) -> str:
    # SECURITY DEFINER: penulis lain di basis data yang sama tak perlu diberi
    # hak atas tabel versi, dan penyimpanan tiketnya tak boleh gagal karenanya.
    return f"""
CREATE FUNCTION timbangan_catat_versi() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = "{skema}", pg_temp AS $f$
DECLARE
    lama integer;
    baru integer;
    tid integer;
    hapus boolean := false;
BEGIN
    IF TG_OP = 'UPDATE' AND to_jsonb(NEW) - 'updated_at' = to_jsonb(OLD) - 'updated_at' THEN
        RETURN NULL;
    END IF;
    IF TG_TABLE_NAME = 'timbangan_transaksi' THEN
        IF TG_OP = 'DELETE' THEN baru := OLD.id; hapus := true; ELSE baru := NEW.id; END IF;
    ELSIF TG_OP = 'DELETE' THEN
        baru := OLD.transaksi_id;
    ELSE
        baru := NEW.transaksi_id;
        IF TG_OP = 'UPDATE' THEN lama := OLD.transaksi_id; END IF;
    END IF;
    FOR tid IN SELECT DISTINCT x FROM unnest(ARRAY[lama, baru]) x WHERE x IS NOT NULL ORDER BY x LOOP
        INSERT INTO timbangan_versi_tiket AS v (transaksi_id, versi, xid, dihapus, waktu)
        VALUES (tid, 1, txid_current(), hapus, clock_timestamp())
        ON CONFLICT (transaksi_id) DO UPDATE
           SET versi = v.versi + 1, xid = EXCLUDED.xid, waktu = EXCLUDED.waktu,
               -- Muatan yang ikut terhapus tidak menghidupkan lagi tiketnya.
               dihapus = CASE WHEN TG_TABLE_NAME = 'timbangan_transaksi' THEN EXCLUDED.dihapus ELSE v.dihapus END;
    END LOOP;
    RETURN NULL;
END $f$"""


def pasang_pemicu(jalankan, skema: str) -> None:
    jalankan(_sql_fungsi(skema))
    for tabel in TABEL:
        jalankan(f"CREATE TRIGGER trg_{tabel}_versi AFTER INSERT OR UPDATE OR DELETE ON {tabel} "
                 "FOR EACH ROW EXECUTE FUNCTION timbangan_catat_versi()")


def upgrade():
    pg = op.get_bind().dialect.name == 'postgresql'
    op.create_table('timbangan_versi_tiket',
        sa.Column('transaksi_id', sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column('versi', sa.BigInteger(), nullable=False),
        sa.Column('xid', sa.BigInteger(), nullable=False),
        sa.Column('dihapus', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('waktu', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_timbangan_versi_tiket_urutan', 'timbangan_versi_tiket', ['xid', 'transaksi_id'])
    op.create_table('timbangan_klaim',
        sa.Column('kunci', sa.String(64), primary_key=True),
        sa.Column('transaksi_id', sa.Integer(), nullable=False),
        sa.Column('kode_tiket', sa.String(40), nullable=False),
        sa.Column('pemakai', sa.String(24), nullable=False),
        sa.Column('versi_tiket', sa.BigInteger(), nullable=False),
        sa.Column('status', sa.String(12), nullable=False),
        sa.Column('acuan', sa.String(64)),
        sa.Column('alasan_lepas', sa.Text()),
        sa.Column('dibuat', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('tercatat_pada', sa.DateTime(timezone=True)),
        sa.Column('dilepas_pada', sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('dipegang','tercatat','dilepas')", name='ck_timbangan_klaim_status'))
    op.create_index('ix_timbangan_klaim_transaksi', 'timbangan_klaim', ['transaksi_id'])
    op.create_index('uq_timbangan_klaim_hidup', 'timbangan_klaim', ['transaksi_id'], unique=True,
                    postgresql_where=sa.text("status <> 'dilepas'"), sqlite_where=sa.text("status <> 'dilepas'"))
    if not pg:
        return
    # Kunci dulu, baru menyalin: tiket yang disimpan di antara penyalinan dan
    # pemasangan pemicu tak akan pernah mendapat versi. Menunggu paling lama
    # sepuluh detik, supaya rilis yang tertahan gagal dan diulang entrypoint,
    # bukan membuat pos timbang menunggu tanpa batas.
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"LOCK TABLE {', '.join(TABEL)} IN SHARE ROW EXCLUSIVE MODE")
    op.execute("INSERT INTO timbangan_versi_tiket (transaksi_id, versi, xid) "
               "SELECT id, 1, txid_current() FROM timbangan_transaksi")
    pasang_pemicu(op.execute, op.get_bind().execute(sa.text('SELECT current_schema()')).scalar_one())


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM timbangan_klaim LIMIT 1')).first():
        raise RuntimeError('Klaim tiket sudah dipakai PadiFlow; jangan hapus bukti pemakaiannya.')
    if op.get_bind().dialect.name == 'postgresql':
        for tabel in TABEL:
            op.execute(f'DROP TRIGGER IF EXISTS trg_{tabel}_versi ON {tabel}')
        op.execute('DROP FUNCTION IF EXISTS timbangan_catat_versi()')
    op.drop_table('timbangan_klaim')
    op.drop_table('timbangan_versi_tiket')
