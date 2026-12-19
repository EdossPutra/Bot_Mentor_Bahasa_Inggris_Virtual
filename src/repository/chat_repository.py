import src.core.supabase as supabase
from loguru import logger
from typing import Literal


class ChatRepository:
    """
    Repository = kelas khusus yang mengurus komunikasi dengan database.
    Semua operasi baca/tulis data chat dikumpulkan di sini, supaya bagian
    lain dari aplikasi tidak perlu tahu detail query ke Supabase.
    """

    def __init__(self):
        # Dijalankan otomatis saat objek dibuat.
        # Mengambil koneksi (client) Supabase untuk dipakai semua method di bawah.
        self.supabase = supabase.get_supabase_client()

    # ------------------------------------------------------------------
    # Menyimpan 1 pesan teks ke tabel chat_histories
    # ------------------------------------------------------------------
    def save_message(self, user_id: int, role: Literal["user", "model"], message_text: str):
        # role hanya boleh "user" (pengirim manusia) atau "model" (balasan AI)
        self.supabase.table("chat_histories").insert({
            "user_id": user_id,            # pemilik percakapan
            "role": role,                  # siapa yang bicara
            "message_text": message_text,  # isi pesan
        }).execute()  # .execute() = benar-benar kirim perintah ke database

    # ------------------------------------------------------------------
    # Mengambil seluruh riwayat chat milik satu user
    # ------------------------------------------------------------------
    def load_history_by_user_id(self, user_id: int):
        result = (
            self.supabase.table("chat_histories")
            .select("role", "message_text")   # hanya ambil 2 kolom ini
            .eq("user_id", user_id)           # filter: hanya milik user ini
            .order("created_at", desc=False)  # urut dari yang paling lama ke baru
            .execute()
        )
        return result  # data ada di result.data

    # ------------------------------------------------------------------
    # Menyimpan data user baru (jika belum terdaftar)
    # ------------------------------------------------------------------
    def save_user(self, user_id: int, username: str, chat_id: int):
        # 1) Cek dulu apakah user sudah ada di tabel chat_user
        exist_user = (
            self.supabase.table("chat_user")
            .select("user_id")
            .eq("user_id", user_id)
            .execute()
        )
        # 2) Jika ada datanya, berhenti: tidak perlu simpan dua kali
        if len(exist_user.data) > 0:
            logger.debug(f"user {user_id} sudah terdaftar")
            return

        # 3) Jika belum ada, masukkan user baru
        result = (self.supabase.table("chat_user").insert(
            {"user_id": user_id, "user_name": username, "chat_id": chat_id}
        )).execute()
        logger.info(f"user {user_id} berhasil didaftarkan")
        return result

    # ------------------------------------------------------------------
    # Menyimpan "artifact" (misalnya file audio) sebagai balasan model
    # ------------------------------------------------------------------
    def save_artifact(self, user_id: int, artifact_path):
        self.supabase.table("chat_histories").insert(
           {
                "user_id": user_id,
                "role": "model",                    # artifact selalu dari model
                "message_text": "[audio]",          # teks penanda, karena isinya file
                "artifacts": str(artifact_path),     # lokasi file, disimpan sebagai string
           }
        ).execute()

    # ------------------------------------------------------------------
    # Mengambil artifact TERBARU milik satu user
    # ------------------------------------------------------------------
    def get_last_artifact_by_user_id(self, user_id: int):
        result = (
            self.supabase.table("chat_histories")
            .select("artifacts")
            .eq("user_id", user_id)
            .not_.is_("artifacts", "null")      # buang baris yang artifacts-nya kosong
            .order("created_at", desc=True)    # urut dari yang paling baru
            .limit(1)                          # ambil 1 saja = yang terbaru
            .execute()
        )
        return result

    def get_users(self):
        return self.supabase.table("chat_user").select("user_id").execute()