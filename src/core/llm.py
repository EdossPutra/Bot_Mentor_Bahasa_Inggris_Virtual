# Mengambil konfigurasi dari file env (di sini berisi GEMINI_API_KEY)
import src.core.env as env

# lru_cache = alat untuk "mengingat" hasil sebuah fungsi
from functools import lru_cache

# Library resmi Google untuk memakai Gemini (AI)
from google import genai
from google.genai import types


@lru_cache(maxsize=1)  # simpan hasil fungsi di bawah, maksimal 1 hasil
def get_gemini_client():
    # Buat client Gemini memakai API key dari env.
    # Client ini seperti "kartu akses" untuk berkomunikasi dengan Gemini.
    gemini_client = genai.Client(api_key=env.GEMINI_API_KEY,  http_options=types.HttpOptions(api_version="v1beta"),)

    # Kembalikan client agar bisa dipakai bagian lain program
    return gemini_client