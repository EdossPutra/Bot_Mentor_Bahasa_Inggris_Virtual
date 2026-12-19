# Konfigurasi dari file env (di sini dipakai INSTRUCTION_DIR, yaitu folder tempat file instruksi disimpan)
import src.core.env as env

# lru_cache = "mengingat" hasil function supaya tidak dikerjakan ulang
from functools import lru_cache

# Catatan: dua import ini TIDAK dipakai di kode ini (lihat bagian catatan di bawah)
from supabase import Client, create_client


@lru_cache  # ingat hasil untuk setiap nama file yang pernah dibaca
def load_instruction(name: str):
    """Baca file instruksi berdasarkan nama file, contoh: load_instruction('agend-lead)"""

    # Susun lokasi file: folder instruksi + nama + ekstensi .md
    # Contoh: src/agents/instructions/agent-lead.md
    path = env.INSTRUCTION_DIR / f"{name}.md"

    # Jika file tidak ada, hentikan program dengan pesan error yang jelas
    if not path.exists():
        raise FileNotFoundError(
            f"File instruksi tidak ditemukan: {path}. \n"
            f"Cek nama file di {env.INSTRUCTION_DIR}"
        )

    # Jika ada, baca seluruh isinya sebagai teks (UTF-8) lalu kembalikan
    return path.read_text(encoding="utf-8")