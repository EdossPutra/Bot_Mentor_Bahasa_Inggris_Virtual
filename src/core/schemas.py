# BaseModel = kelas dasar Pydantic untuk membuat "cetakan data"
# Field     = untuk memberi aturan dan deskripsi pada tiap isian
from pydantic import BaseModel, Field

# Literal = membatasi nilai hanya pada pilihan tertentu
from typing import Literal

class ScriptSpeechMetadata(BaseModel):
    speaker: str = Field(..., description="Nama dari salah satu speaker")
    style: str = Field(..., description="Gaya bicara dari salah satu speaker. Untuk pria dengan isi dengan : calm and relaxed. Untuk wanita isi dengan cheerful and friendly")


class ListeningExerciseScriptSchema(BaseModel):
    text: str = Field(..., description="kalimat yang disampaikan oleh speaker")
    speech_metadata: ScriptSpeechMetadata

# ------------------------------------------------------------------
# Cetakan 1: latihan listening (dialog dua orang + pertanyaan)
# ------------------------------------------------------------------
class ListeningExerciseSchema(BaseModel):
    # "..." artinya WAJIB diisi (tidak boleh kosong)
    speaker_one: str = Field(..., description="Nama pembicara pertama, misalnya: 'Joe'")
    speaker_two: str = Field(..., description="Nama pembicara kedua, misalnya 'Jane'")

    # Dialog yang nanti dibacakan oleh TTS (Text-to-Speech)
    script: list[ListeningExerciseScriptSchema] = Field(
        ..., description="Dialog yang dibacakan oleh TTS (Text-to-Speech)"
    )

    # Daftar pertanyaan (list berisi teks) untuk menguji pemahaman dari script
    questions: list[str] = Field(
        ..., description="Daftar pertanyaan untuk menguji pemahaman peserta berdasarkan 'script' "
    )


# ------------------------------------------------------------------
# Cetakan 2: hasil analisis "peserta ingin latihan skill apa?"
# ------------------------------------------------------------------
class EvaluateUserIntentionSchema(BaseModel):
    # Literal = hanya boleh salah satu dari 4 nilai ini
    skill_types: Literal["reading", "speaking", "writing", "listening"] = Field(
        ..., description="pilihan salah satu skill_types yang dibutuhkan peserta"
    )


# ------------------------------------------------------------------
# Cetakan 3: penilaian untuk SATU skill
# ------------------------------------------------------------------
class LearningSkillTypesSchema(BaseModel):
    category: str = Field(..., description="salah satu kategori skill_types: reading, speaking, writing, dan listening")
    title: str = Field(..., description="judul Latihan")
    feedback: str = Field(..., description="penilaian object dengan metode sandwich feedback")
    score: int = Field(..., description="nilai kemampuan dalam rentang 1-10")


# ------------------------------------------------------------------
# Cetakan 4: laporan belajar keseluruhan
# ------------------------------------------------------------------
class LearningReportSchema(BaseModel):
    start_date: str = Field(..., description="Tanggal mulai belajar")
    end_date: str = Field(..., description="Tanggal akhir belajar")
    username: str = Field(..., description="username dari peserta")
    global_score: int = Field(..., description="nilai keseluruhan")
    skill_types: list[LearningSkillTypesSchema]   # <- nested schema
    markdown_content: str = Field(..., description="laporan dalam format markdown")


class EvaluateSpeakingSchema(BaseModel):
    correction: str = Field(..., description="catatan perbaikan pengucapan bahasa inggris untuk peserta")
    score: str = Field(..., description="rentang nilai dari 1-10 untuk pengucapan bahasa inggris dari peserta")
    summary: str = Field(..., description="gabungan correction dan score")
