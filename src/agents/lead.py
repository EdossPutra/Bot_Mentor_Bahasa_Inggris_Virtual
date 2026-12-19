# env      : konfigurasi (API key, nama folder, dll.)
import src.core.env as env
# llm      : tempat membuat client Gemini (get_gemini_client)
import src.core.llm as llm
# services : kumpulan "tool" yang bisa dipanggil AI (evaluasi writing, dll.)
import src.agents.services as services
# prompts  : untuk membaca file instruksi (load_instruction)
import src.core.prompts as prompts
# artifacts : keranjang file hasil (audio, dokumen) yang akan dikirim ke user
import src.core.artifacts as artifacts

from loguru import logger

from src.repository.chat_repository import ChatRepository
from google.genai import types   # tipe data bawaan Gemini (Content, Part, dll.)


MAX_HISTORY_ITEMS = 10

class LeaAgent:
    """
    Agen utama (otak chatbot). Tugasnya:
    menerima pesan user -> ambil riwayat -> tanya Gemini -> simpan jawaban.
    """

    def __init__(self, user_id):
        self.user_id = user_id
        # Dijalankan sekali saat objek dibuat: menyiapkan semua "alat"

        # Client untuk berkomunikasi dengan Gemini
        self.gemini_client = llm.get_gemini_client()

        # Daftar tool yang boleh dipakai AI. Gemini akan memutuskan sendiri
        # kapan memanggil salah satunya.
        self.tools = [
            services.skill_type_classification,  # menentukan jenis skill
            services.evaluate_writing,           # menilai tulisan
            services.get_learning_tip,           # memberi tips belajar
        ]

        # Penghubung ke database Supabase
        self.chat_repository = ChatRepository()

        # Isi file instruksi agent-lead.md (system prompt: "kamu adalah ...")
        self.lead_agent_instruction = prompts.load_instruction("agent-lead")

        self.chat_model = None
        self.history = []

    def _load_history(self, user_id: int):
        """Mengambil history chat dari Supabase dan diubah ke format Gemini"""
        # Awalan _ = penanda "method internal", hanya dipakai di dalam class ini

        response = self.chat_repository.load_history_by_user_id(user_id=user_id)

        # List comprehension: ubah setiap baris database menjadi objek Content
        # milik Gemini (role + isi pesan)
        return [
            types.Content(
                role=row["role"],                                # "user" / "model"
                parts=[types.Part(text=row["message_text"])]     # isi pesan
            )
            for row in response.data   # ulangi untuk tiap baris riwayat
        ]

    def start_or_resume(self, init_history=None):
        if init_history:
            self.history = init_history

        if len(self.history) > MAX_HISTORY_ITEMS:
            self.history = self.history[-MAX_HISTORY_ITEMS:]      

        self.chat_model = self.gemini_client.chats.create(
            model = env.GEMINI_API_KEY, 
            config=types.GenerateContentConfig(
                system_instruction=self.lead_agent_instruction, tools=self.tools
            ),
            history=self.history,
        )  

    def handle_send_message(self, int, message_text: str):
        """Alur utama: user mengirim pesan teks."""

        if not self.chat_model: 
            self.start_or_resume(init_history=self._load_history(user_id=self.user_id))

        # 1) Simpan pesan user ke database
        self.chat_repository.save_message(
            user_id=self.user_id, role="user", message_text=message_text
        )

        respone_token_count = self.gemini_client.models.count_tokens(
            model=env.GEMINI_MODEL, contents=message_text
        )

        logger.debug(f"total tokens:  {respone_token_count.total_tokens}")

        # 3) Siapkan keranjang artifact kosong untuk request ini
        artifacts.start()

        logger.info(f"Model yang dipakai: {env.GEMINI_MODEL}")
        
        # 4) Kirim riwayat ke Gemini, lengkap dengan instruksi dan tools
        response = self.chat_model.send_message(message_text)

        # 5) Ambil teks jawaban, dan ambil file yang dititipkan tool ke keranjang
        answer = response.text
        artifacts_data = artifacts.collect()

        # 6) Simpan setiap file ke database
        for item in artifacts_data:
            self.chat_repository.save_artifact(
                user_id=self.user_id, artifact_path=item["path"]
            )

        # 7) Simpan jawaban model ke database
        self.chat_repository.save_message(
            role="model", user_id=self.user_id, message_text=answer
        )

        # 8) Ambil artifact terakhir dari database
        # collected_artifacts = self.chat_repository.get_last_artifact_by_user_id(
        #     user_id=user_id
        # )

        # 9) Kembalikan teks + file ke pemanggil (misalnya handler Telegram)
        return {"text": answer, "artifacts": artifacts_data}

    def handle_send_voice(self, voice_file_path: str):
        """Alur: user mengirim voice note untuk dinilai speaking-nya."""

        # Catat bahwa user mengirim voice note
        self.chat_repository.save_message(
            user_id=self.user_id, role="user", message_text=["voice note"]  # <- lihat catatan
        )

        # Nilai rekaman suara lewat service
        evaluation_speaking_result = services.evaluate_speaking(
            voice_file_path=voice_file_path
        )

        # Simpan hasil penilaian sebagai pesan model
        self.chat_repository.save_message(
            user_id=self.user_id, role="model", message_text=evaluation_speaking_result
        )

        return evaluation_speaking_result

    def handle_report(self, username: str, start_date: str, end_date: str):
        """Alur: user minta laporan belajar pada rentang tanggal tertentu."""

        # Catat permintaan laporan sebagai pesan user
        self.chat_repository.save_message(
            user_id=self.user_id,
            role="user",
            message_text=f"[generate learning report: {start_date} - {end_date}]",
        )

        # Ambil riwayat belajar sebagai bahan laporan
        history = self._load_history(user_id=self.user_id)

        # Service membuat file laporan dan mengembalikan lokasinya
        report_file_path = services.generate_report(
            conversation_history=history,
            start_date=start_date,
            end_date=end_date,
            username=username,
        )

        # Catat bahwa laporan sudah selesai
        self.chat_repository.save_message(
            user_id=self.user_id,
            role="model",
            message_text=f"[generate learning report: {start_date} - {end_date} sudah selesau dicetak]"
        )

        return report_file_path