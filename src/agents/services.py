# =============================================================================
# Modul layanan latihan Bahasa Inggris berbasis Gemini
# Fungsi utama: membuat latihan (writing/speaking/listening/reading),
# mengevaluasi jawaban peserta (writing & speaking), memberi tips belajar,
# dan membuat laporan belajar dalam bentuk PDF.
# =============================================================================

import random   # dipakai untuk memilih tips belajar secara acak
import json     # untuk mengubah teks JSON dari Gemini menjadi dict
import wave     # untuk menulis data audio mentah (PCM) menjadi file .wav
import time     # untuk jeda (sleep) saat menunggu file audio selesai diproses

# Modul internal project
import src.core.env as env              # konfigurasi: nama model, folder output, dll.
import src.core.llm as llm              # helper untuk membuat client Gemini
import src.core.prompts as prompts      # helper untuk memuat system instruction dari file
import src.core.artifacts as artifacts  # helper untuk melampirkan file (audio, dll.) ke balasan
import src.core.supabase as supabase


from datetime import datetime
from pathlib import Path
from google.genai import types                    # tipe/config dari Google GenAI SDK
from markdown_pdf import MarkdownPdf, Section     # konversi Markdown -> PDF
from typing import Literal                        # membatasi nilai argumen ke pilihan tertentu
from loguru import logger                         # logging
import io

# Schema Pydantic: mendefinisikan bentuk JSON yang HARUS dikembalikan Gemini
from src.core.schemas import (
    LearningReportSchema,          # struktur laporan belajar
    ListeningExerciseSchema,       # struktur latihan listening (script, speaker, pertanyaan)
    EvaluateUserIntentionSchema,   # struktur hasil klasifikasi jenis skill
    EvaluateSpeakingSchema,        # struktur hasil penilaian speaking
)

# Client Gemini dibuat sekali di level modul, lalu dipakai ulang oleh semua fungsi
gemini_client = llm.get_gemini_client()

# Timestamp dipakai sebagai bagian dari nama file output
timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
supabase_client = supabase.get_supabase_client()

# -----------------------------------------------------------------------------
# ROUTER LATIHAN
# -----------------------------------------------------------------------------
def generate_exercise(
        text: str,
        skill_types: Literal["reading", "speaking", "listening", "writing"]
):
    logger.info(f"generate_exercise dipanggil: {skill_types}")
    # Memilih fungsi pembuat latihan sesuai jenis skill (pattern matching)
    match skill_types:
        case "writing":
            return writing_exercise(text=text)
        case "speaking":
            return speaking_exercise(text=text)
        case "listening":
            return listening_exercise(text=text)
        case "reading":
            return reading_exercise(text=text)


# -----------------------------------------------------------------------------
# PEMBUAT LATIHAN: WRITING, SPEAKING, READING
# Ketiganya polanya sama: muat system instruction -> susun prompt -> panggil
# Gemini -> kembalikan teks. Bedanya hanya file instruction dan isi prompt.
# -----------------------------------------------------------------------------
def writing_exercise(text: str):
    logger.info("writing_exercise dipanggil")
    model = env.GEMINI_MODEL
    # System instruction (aturan/persona model) dimuat dari file prompt
    system_instructions = prompts.load_instruction("agent-writing-exercise")
    # Prompt berisi permintaan peserta
    prompt = (
        f"Buatkan latihan writing berdasarkan permintaan user sebagai berikut: \n{text}"
    )
    response = gemini_client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instructions
        ),
    )

    return response.text  # latihan dalam bentuk teks biasa


def speaking_exercise(text: str):
    logger.info("speaking_exercise dipanggil")
    model = env.GEMINI_MODEL
    system_instructions = prompts.load_instruction("agent-speaking-exercise")
    prompt = (
        f"Buatkan latihan speaking berdasarkan permintaan user sebagai berikut: \n{text}"
    )
    response = gemini_client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instructions
        ),
    )

    return response.text


def reading_exercise(text: str):
    logger.info("reading_exercise dipanggil")
    model = env.GEMINI_MODEL
    system_instructions = prompts.load_instruction("agent-reading-exercise")
    prompt = (
        f"Buatkan latihan reading berdasarkan permintaan user sebagai berikut: \n{text}"
    )
    response = gemini_client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instructions
        ),
    )

    return response.text


# -----------------------------------------------------------------------------
# LISTENING: dibuat dalam 3 tahap (script -> audio -> file .wav)
# -----------------------------------------------------------------------------
def _listening_generate_script(text: str):
    """Tahap 1: minta Gemini membuat script percakapan 2 orang + pertanyaan (JSON terstruktur)."""
    model = env.GEMINI_MODEL
    system_instruction = prompts.load_instruction("agent-generate-script")
    prompt = f"Buatkan 1 latihan listening berdasarkan permintaan peserta berikut ini: \n{text}"

    response = gemini_client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            # Memaksa output Gemini mengikuti bentuk ListeningExerciseSchema
            response_json_schema=ListeningExerciseSchema.model_json_schema(),
        )
    )

    data = ListeningExerciseSchema.model_validate(json.loads(response.text))

    return data


def _listening_generate_audio_script(generate_script: ListeningExerciseSchema):
    """Tahap 2: ubah script menjadi audio (text-to-speech) dengan 2 suara berbeda."""
    model = env.GEMINI_MODEL_TTS
    script = generate_script.script
    speaker_one = generate_script.speaker_one
    speaker_two = generate_script.speaker_two

    # Format multi-speaker: satu teks, tiap baris "Nama: kalimat"
    parts = [
        {
            "text": line.text,
            "speech_metadata": {
                "speaker": line.speech_metadata.speaker,
                "style": line.speech_metadata.style,
            },
        }
        for line in script
    ]

    response = gemini_client.models.generate_content(
        model=model,
        contents=[{"role": "user", "parts": parts}],
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                    speaker_voice_configs=[
                        types.SpeakerVoiceConfig(
                            speaker=speaker_one,
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                    voice_name="Puck"
                                )
                            ),
                        ),
                        types.SpeakerVoiceConfig(
                            speaker=speaker_two,
                            voice_config=types.VoiceConfig(
                                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                    voice_name="Kore"
                                )
                            ),
                        ),
                    ]
                )
            ),
        ),
    )

    candidates = response.candidates or []
    for candidate in candidates:
        parts = candidate.content.parts if candidate.content else []
        for part in parts:
            if part.inline_data and part.inline_data.data:
                return part.inline_data.data

    raise ValueError("Model TTS tidak mengembalikan audio")


# raw audio adalah format PCM hasil generate audio dari gemini 3.8 flash tts
def _raw_audio_to_bytes(
        pcm: bytes,
        channels: int = 1,       # mono
        rate: int = 24000,       # sample rate 24 kHz (sesuai output TTS Gemini)
        sample_width: int = 2    # 2 byte = 16-bit
):
    
    """Tahap 3: bungkus data PCM mentah menjadi file .wav yang bisa diputar."""
    audio_bytes = io.BytesIO()
    with wave.open(audio_bytes, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return audio_bytes.getvalue()


def listening_exercise(text: str):
    logger.info("listening_exercise dipanggil")
    try:
        # timestamp dibuat per pemanggilan, supaya nama file tidak bentrok
        file_name = f"listening-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.wav"

        # 1. Buat script percakapan dua orang
        generate_script = _listening_generate_script(text=text)

        # 2. Ubah script menjadi audio (TTS)
        raw_audio = _listening_generate_audio_script(generate_script=generate_script)

        # 3. Bungkus menjadi file wav
        audio_wave_bytes = _raw_audio_to_bytes(raw_audio)

        # 4. Upload ke Supabase storage
        result_upload = supabase_client.storage.from_("artifacts").upload(
            path=file_name,
            file=audio_wave_bytes,
            file_options={"content-type": "audio/wav"},
        )

        # 5. Titipkan ke artifacts agar terkirim ke user
        artifacts.add(
            path=result_upload.path,
            kind="audio",
            caption="dengarkan audio latihan listening ini, lalu jawab pertanyaan",
        )

        question_text = "\n".join(f"- {question}" for question in generate_script.questions)

        return (
            "audio latihan listening sudah berhasil dibuat dan terlampir otomatis \n"
            f"Pertanyaan : {question_text}"
        )
    except Exception:
        logger.exception("listening_exercise gagal")
        raise


# -----------------------------------------------------------------------------
# KLASIFIKASI JENIS SKILL
# -----------------------------------------------------------------------------
def skill_type_classification(text: str):
    """Menentukan kebutuhan latihan yang tepat berdasarkan pesan yang disampaikan oleh peserta"""
    logger.info(f"skill_type_classification dipanggil: {text}")

    try:
        model = env.GEMINI_MODEL
        system_instruction = prompts.load_instruction("agent-skill-type-classifier")
        prompt = f"Analisa pesan yang disampaikan oleh peserta kemudian tentukan latihan 'skill_types' yang tepat :\n{text}"

        response = gemini_client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_json_schema=EvaluateUserIntentionSchema.model_json_schema(),
                temperature=0.3,  # rendah = jawaban lebih konsisten/deterministik
            ),
        )

        data = EvaluateUserIntentionSchema.model_validate(json.loads(response.text))

        # Setelah skill ditentukan, langsung buatkan latihannya
        return generate_exercise(text=text, skill_types=data.skill_types)
    except Exception:
        logger.exception("skill_type_classification gagal")
        raise


# -----------------------------------------------------------------------------
# TIPS BELAJAR
# -----------------------------------------------------------------------------
def get_learning_tip():
    """Memberikan satu tips berguna untuk belajar bahasa inggris"""

    tips = [
        "Latihan berbicara 10 menit sehari lebih efektif daripada belajar 2 jam seminggu sekali.",
        "Tonton film atau series berbahasa Inggris dengan subtitle bahasa Inggris, bukan Indonesia.",
        "Catat 5 kata baru setiap hari dan coba gunakan masing-masing dalam satu kalimat.",
        "Jangan takut salah — kesalahan adalah bagian dari proses belajar yang paling berharga.",
        "Coba berpikir dalam Bahasa Inggris saat melakukan aktivitas sehari-hari.",
    ]

    return random.choice(tips)  # pilih satu tips secara acak


# -----------------------------------------------------------------------------
# EVALUASI WRITING
# -----------------------------------------------------------------------------
def evaluate_writing(text: str):
    """Evaluasi dan review terhadap grammar dan penulisan dari teks bahasa inggris yang dikirim oleh peserta"""

    model = env.GEMINI_MODEL
    system_instruction = prompts.load_instruction("agent-evaluate-writing")
    prompt = f"Periksa grammar dari tulisan bahasa inggris berikut ini: \n{text}"

    response = gemini_client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
        )
    )

    return response.text  # hasil review dalam bentuk teks


# -----------------------------------------------------------------------------
# EVALUASI SPEAKING (voice note)
# -----------------------------------------------------------------------------
def evaluate_speaking(voice_file_path: str):
    """Periksa pelafalan dari file voice note (.ogg) yang dikirim oleh peserta"""

    model = env.GEMINI_MODEL
    system_instruction = prompts.load_instruction("agent-evaluate-speaking")
    prompt = "dengarkan rekaman voice note berikut ini dan berikan penilaian kamu"

    # Upload file audio ke Gemini Files API
    voice_file = gemini_client.files.upload(file=voice_file_path)

    # Menunggu sampai Gemini selesai memproses file
    while voice_file.state.name == "PROCESSING":
        logger.info("file audio sedang di proses")
        time.sleep(5)  # tunggu 5 detik lalu cek ulang
        voice_file = gemini_client.files.get(name=voice_file.name)

    if voice_file.state.name == "FAILED":
        raise ValueError("file audio gagal diupload")

    response = gemini_client.models.generate_content(
        model=model,
        contents=[voice_file, prompt],
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            # Output dipaksa mengikuti EvaluateSpeakingSchema (correction, score, summary)
            response_json_schema=EvaluateSpeakingSchema.model_json_schema(),
            temperature=0.3,
        )
    )

    # Ubah JSON string -> objek Pydantic yang sudah tervalidasi
    data = EvaluateSpeakingSchema.model_validate(json.loads(response.text))

    return data.summary


# -----------------------------------------------------------------------------
# LAPORAN BELAJAR (PDF)
# -----------------------------------------------------------------------------
def generate_report(
        conversation_history: list[types.Content],  # riwayat percakapan/latihan peserta
        username: str,
        start_date: str,
        end_date: str,
):
    """Membuat laporan belajar bahasa inggris dalam rentang waktu tertentu"""

    model = env.GEMINI_MODEL
    system_instruction = prompts.load_instruction("agent-report")
    prompt = f"Buatkan laporan bahasa inggris atas nama {username} dari tanggal {start_date} sampai {end_date} dengan menganalisis riwayat latihan berikut ini  \n{conversation_history}"

    response = gemini_client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_json_schema=LearningReportSchema.model_json_schema(),
        )
    )

    data = LearningReportSchema.model_validate(json.loads(response.text))

    report_content = data.markdown_content  # isi laporan dalam format Markdown

    
    report_file_path =  f"laporan-belajar-{timestamp}.pdf"

    pdf_bytes = io.BytesIO()

    # Konversi Markdown -> PDF; toc_level=2 membuat daftar isi dari heading level 1-2
    pdf = MarkdownPdf(toc_level=2)
    pdf.add_section(Section(report_content))
    pdf.save_bytes(pdf_bytes)

    pdf_file_bytes = pdf_bytes.getvalue()

    #upload ke supabase storage
    result_upload = supabase_client.storage.from_("artifacts").upload(
        path=report_file_path,
        file=pdf_file_bytes,
        file_options={"content-type": "application/pdf"}
    )
    logger.success(f"Berhasil membuat laporan: {result_upload.path}")
    return result_upload.path # path PDF dikembalikan agar bisa dikirim ke peserta