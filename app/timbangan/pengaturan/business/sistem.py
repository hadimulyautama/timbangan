"""Read-only browser projection of the existing Native system page.

Values come from the canonical Native readers. Never serialize config objects,
credentials, or another tenant chosen by request input.
"""
def proyeksi(bukti, sesi, versi, *, admin: bool, super_admin: bool):
    def parameter(rows):
        # Same strings as the Native macro; extra keys stay server-side.
        return [{key: str(row[key]) for key in ("nama", "nilai", "env", "arti")}
                for row in rows]
    return {
        "bukti": parameter(bukti),
        "sesi": parameter(sesi) if admin else None,
        "boleh_ubah_operasional": bool(super_admin),
        "aplikasi": {key: versi[key] for key in ("versi", "komit", "revisi")},
        "skema": ({key: versi[key] for key in ("keadaan", "revisi", "head")}
                  if admin else None),
    }
