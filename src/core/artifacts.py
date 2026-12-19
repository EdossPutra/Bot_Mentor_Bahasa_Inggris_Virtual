# contextvars = fitur Python untuk menyimpan data yang "terikat pada satu request"
import contextvars
from typing import Optional, TypedDict


# TypedDict = cetakan untuk dictionary dengan kunci yang sudah ditentukan
# Satu Artifact = satu file hasil (misalnya audio) yang akan dikirim ke user
class Artifact(TypedDict):
    path: str                # lokasi file, contoh: "output/dialog.mp3"
    kind: str                # jenis file: "audio" / "document"
    caption: Optional[str]   # keterangan file (boleh kosong / None)


# "Keranjang" artifact. Isinya list of Artifact, atau None kalau belum dimulai.
# default=None artinya: sebelum start() dipanggil, keranjangnya belum ada.
_artifact: contextvars.ContextVar[Optional[list[Artifact]]] = contextvars.ContextVar(
    "artifact", default=None
)


def start() -> None:
    """Mulai keranjang artifact baru untuk request saat ini."""
    _artifact.set([])  # buat keranjang kosong


def add(path: str, kind: str = "audio", caption: Optional[str] = None):
    """Catat salah satu artifact untuk dikirim oleh layer pengirim (CLI/telegram)"""
    bucket = _artifact.get()  # ambil keranjang milik request ini

    # Kalau start() belum dipanggil, tidak ada keranjang -> abaikan saja
    if bucket is None:
        return

    # Masukkan artifact ke keranjang
    bucket.append({"path": path, "kind": kind, "caption": caption})


def collect() -> list[Artifact]:
    """Ambil semua artifact yang terkumpul pada request ini"""
    # Kalau keranjang None, kembalikan list kosong supaya aman dipakai
    return _artifact.get() or []