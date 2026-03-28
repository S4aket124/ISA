"""
Labour Shield - AI Voice Assistant for Workers
Helps illiterate labourers get answers in their regional language
Pipeline: Voice → STT → Translate → LLM → Translate → TTS → Voice
"""

import streamlit as st
import os
import tempfile
import time
from pathlib import Path

# ─────────────────────────────────────────────
# PAGE CONFIG  (must be first Streamlit call)
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Labour Shield",
    page_icon="🛡️",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────
# LANGUAGE MAP
# key  = display name shown in UI
# stt  = Whisper language code
# nmt  = Helsinki-NLP model suffix  (en→xx or xx→en)
# tts  = gTTS language code
# ─────────────────────────────────────────────
LANGUAGES = {
    "Tamil   (தமிழ்)":    {"stt": "ta", "nmt": "ta", "tts": "ta"},
    "Hindi   (हिन्दी)":   {"stt": "hi", "nmt": "hi", "tts": "hi"},
    "Telugu  (తెలుగు)":   {"stt": "te", "nmt": "te", "tts": "te"},
    "Kannada (ಕನ್ನಡ)":    {"stt": "kn", "nmt": "kn", "tts": "kn"},
    "Malayalam (മലയാളം)": {"stt": "ml", "nmt": "ml", "tts": "ml"},
    "Bengali (বাংলা)":    {"stt": "bn", "nmt": "bn", "tts": "bn"},
    "Marathi (मराठी)":    {"stt": "mr", "nmt": "mr", "tts": "mr"},
    "Odia    (ଓଡ଼ିଆ)":   {"stt": "or", "nmt": "or", "tts": "or"},
}

SYSTEM_PROMPT = """You are a trusted advisor helping illiterate daily-wage workers in India.
They may ask about wage theft, unpaid salary, unfair work contracts, money scams,
landlord disputes, or unsafe working conditions.

Rules:
- Answer in simple, direct English sentences.
- Maximum 5 sentences total.
- Never use legal jargon or complicated words.
- Be kind, clear, and supportive.
- If something is illegal (like not paying wages), say so clearly.
- Always end with one practical action they can take right now."""


# ─────────────────────────────────────────────
# LAZY IMPORTS  (load heavy libraries only when needed)
# ─────────────────────────────────────────────
# ─────────────────────────────────────────────
# HELPER FUNCTIONS FOR STT
# ─────────────────────────────────────────────

import threading
from collections import Counter

def is_hallucinated(text: str) -> bool:
    """Detect Whisper's repetitive hallucination loops."""
    if not text:
        return True
    words = text.strip().split()
    if len(words) < 3:
        return False
    counts = Counter(words)
    most_common_word, most_common_count = counts.most_common(1)[0]
    if most_common_count / len(words) > 0.4:
        print(f"Hallucination detected: '{most_common_word}' x{most_common_count}/{len(words)}")
        return True
    return False


def transcribe_with_timeout(model, audio_path, kwargs, timeout=30):
    """Run transcription in a thread with timeout to prevent infinite hang."""
    result = {"text": "", "error": None}

    def _run():
        try:
            segments, _ = model.transcribe(audio_path, **kwargs)
            result["text"] = " ".join(seg.text for seg in segments).strip()
        except Exception as e:
            result["error"] = str(e)

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=timeout)

    if t.is_alive():
        raise RuntimeError(f"Transcription timed out after {timeout}s. Please try a shorter recording.")
    if result["error"]:
        raise RuntimeError(result["error"])

    return result["text"]


def get_audio_format(audio_bytes: bytes) -> str:
    """Detect audio format from magic bytes."""
    if audio_bytes[:4] == b'RIFF':
        return 'wav'
    elif audio_bytes[:4] == b'\x1a\x45\xdf\xa3':
        return 'webm'
    elif audio_bytes[:4] == b'OggS':
        return 'ogg'
    elif audio_bytes[:3] == b'ID3' or audio_bytes[:2] == b'\xff\xfb':
        return 'mp3'
    else:
        return 'webm'

@st.cache_resource(show_spinner=False)
def load_whisper_model():
    """Load Whisper STT model once and cache it."""
    try:
        from faster_whisper import WhisperModel
        # "base" model is fast and free, works well for Indian languages
        model = WhisperModel("small", device="cpu", compute_type="int8")
        return model, "faster_whisper"
    except ImportError:
        try:
            import whisper
            model = whisper.load_model("small")
            return model, "whisper"
        except ImportError:
            return None, "none"


@st.cache_resource(show_spinner=False)
def load_translation_models(lang_code: str):
    """Use deep_translator as primary — no heavy model download needed."""
    try:
        from deep_translator import GoogleTranslator
        # Quick connectivity test
        GoogleTranslator(source="hi", target="en").translate("नमस्ते")
        return {"type": "googletrans"}
    except Exception:
        # Only fall back to Helsinki if Google fails
        try:
            from transformers import MarianMTModel, MarianTokenizer
            to_en_name   = f"Helsinki-NLP/opus-mt-{lang_code}-en"
            from_en_name = f"Helsinki-NLP/opus-mt-en-{lang_code}"
            tokenizer_to_en   = MarianTokenizer.from_pretrained(to_en_name)
            model_to_en       = MarianMTModel.from_pretrained(to_en_name)
            tokenizer_from_en = MarianTokenizer.from_pretrained(from_en_name)
            model_from_en     = MarianMTModel.from_pretrained(from_en_name)
            return {
                "to_en":   (tokenizer_to_en, model_to_en),
                "from_en": (tokenizer_from_en, model_from_en),
                "type":    "helsinki",
            }
        except Exception:
            return {"type": "none"}


# ─────────────────────────────────────────────
# STEP 2 — SPEECH TO TEXT
# ─────────────────────────────────────────────

def is_hallucinated(text: str) -> bool:
    """Detect Whisper's repetitive hallucination loops."""
    if not text:
        return True
    words = text.strip().split()
    if len(words) < 3:
        return False
    # Check if any single word repeats more than 40% of total
    from collections import Counter
    counts = Counter(words)
    most_common_word, most_common_count = counts.most_common(1)[0]
    if most_common_count / len(words) > 0.4:
        print(f"Hallucination detected: '{most_common_word}' repeated {most_common_count}/{len(words)} times")
        return True
    return False


def get_audio_format(audio_bytes: bytes) -> str:
    """Detect audio format from magic bytes."""
    if audio_bytes[:4] == b'RIFF':
        return 'wav'
    elif audio_bytes[:4] == b'\x1a\x45\xdf\xa3':
        return 'webm'
    elif audio_bytes[:4] == b'OggS':
        return 'ogg'
    elif audio_bytes[:3] == b'ID3' or audio_bytes[:2] == b'\xff\xfb':
        return 'mp3'
    else:
        return 'webm'  # fallback


def speech_to_text(audio_bytes: bytes, lang_code: str) -> str:
    import subprocess, os, tempfile

    model, model_type = load_whisper_model()

    fmt = get_audio_format(audio_bytes)
    print(f"Detected audio format: {fmt}")

    # Save input file
    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{fmt}") as f:
        f.write(audio_bytes)
        input_path = f.name

    # FIX: always use a DIFFERENT filename for output
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
        wav_path = f.name  # separate temp file, never same as input

    audio_path = input_path  # default fallback

    try:
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", input_path,
             "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", wav_path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        if result.returncode == 0 and os.path.getsize(wav_path) > 2000:
            audio_path = wav_path
            print(f"ffmpeg OK → {os.path.getsize(wav_path)} bytes")
        else:
            print("ffmpeg failed:", result.stderr.decode()[-300:])
            audio_path = input_path  # use original WAV directly
    except Exception as e:
        print(f"ffmpeg exception: {e}")
        audio_path = input_path

    try:
        text = ""

        if model_type == "faster_whisper":
            attempts = [
                dict(beam_size=5, language=lang_code, vad_filter=False,
                     temperature=0.0, no_speech_threshold=0.3,
                     repetition_penalty=1.3, condition_on_previous_text=False),
                dict(beam_size=1, language=lang_code, vad_filter=False,
                     temperature=0.4, repetition_penalty=1.5,
                     condition_on_previous_text=False, no_speech_threshold=0.2),
                dict(beam_size=1, vad_filter=False, temperature=0.4,
                     repetition_penalty=1.5, condition_on_previous_text=False),
            ]
            for i, kwargs in enumerate(attempts):
                text = transcribe_with_timeout(model, audio_path, kwargs, timeout=30)
                print(f"Attempt {i+1}: '{text}'")
                if text and not is_hallucinated(text):
                    break

        elif model_type == "whisper":
            result = model.transcribe(audio_path, fp16=False, language=lang_code,
                                      temperature=0.0, condition_on_previous_text=False)
            text = result["text"].strip()

        print(f"Final text: '{text}'")

        if not text or is_hallucinated(text):
            raise RuntimeError(
                "Could not understand the audio. Please speak clearly into the mic."
            )

    finally:
        for p in [input_path, wav_path]:
            try:
                if p and os.path.exists(p):
                    os.unlink(p)
            except Exception:
                pass

    return text
# ─────────────────────────────────────────────
# STEP 3 — TRANSLATE REGIONAL → ENGLISH
# ─────────────────────────────────────────────

def translate_to_english(text: str, lang_code: str) -> str:
    """Translate regional language text to English."""
    models = load_translation_models(lang_code)

    if models["type"] == "helsinki":
        tokenizer, model = models["to_en"]
        inputs = tokenizer([text], return_tensors="pt", padding=True, truncation=True, max_length=512)
        translated = model.generate(**inputs)
        return tokenizer.batch_decode(translated, skip_special_tokens=True)[0]

    else:  # deep-translator fallback
        try:
            from deep_translator import GoogleTranslator
            return GoogleTranslator(source=lang_code, target="en").translate(text)
        except Exception:
            return text   # Last resort: return as-is and let LLM handle it


# ─────────────────────────────────────────────
# STEPS 4 & 5 — LLM  (free tier: Groq)
# ─────────────────────────────────────────────

def ask_llm(english_question: str, api_key: str) -> str:
    """Send English question to free-tier LLM, get English answer."""
    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",   # Free tier model on Groq
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": english_question},
            ],
            max_tokens=300,
            temperature=0.3,   # Lower = more consistent, factual answers
        )
        return response.choices[0].message.content.strip()

    except ImportError:
        raise RuntimeError("groq package not installed. Run: pip install groq")
    except Exception as e:
        error_str = str(e)
        if "401" in error_str or "authentication" in error_str.lower():
            raise RuntimeError("Invalid Groq API key. Please check your key at console.groq.com")
        if "rate" in error_str.lower():
            raise RuntimeError("Rate limit reached. Please wait 60 seconds and try again.")
        raise RuntimeError(f"LLM error: {error_str}")


# ─────────────────────────────────────────────
# STEP 6 — TRANSLATE ENGLISH → REGIONAL
# ─────────────────────────────────────────────

def translate_from_english(text: str, lang_code: str) -> str:
    """Translate English answer back to regional language."""
    models = load_translation_models(lang_code)

    if models["type"] == "helsinki":
        tokenizer, model = models["from_en"]
        inputs = tokenizer([text], return_tensors="pt", padding=True, truncation=True, max_length=512)
        translated = model.generate(**inputs)
        return tokenizer.batch_decode(translated, skip_special_tokens=True)[0]

    else:  # deep-translator fallback
        try:
            from deep_translator import GoogleTranslator
            return GoogleTranslator(source="en", target=lang_code).translate(text)
        except Exception:
            return text   # Return English if translation fails


# ─────────────────────────────────────────────
# STEPS 7 & 8 — TEXT TO SPEECH
# ─────────────────────────────────────────────

def text_to_speech(text: str, lang_code: str) -> bytes:
    """Convert regional language text → audio bytes using gTTS."""
    try:
        from gtts import gTTS
        import io
        tts = gTTS(text=text, lang=lang_code, slow=False)
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)
        return audio_buffer.read()

    except ImportError:
        raise RuntimeError("gtts not installed. Run: pip install gtts")
    except Exception as e:
        raise RuntimeError(f"TTS error: {str(e)}")


# ─────────────────────────────────────────────
# FULL PIPELINE  (chains all 8 steps)
# ─────────────────────────────────────────────

def run_full_pipeline(audio_bytes: bytes, lang_code: str, tts_lang: str, api_key: str):
    """
    Runs all 8 steps and returns a dict with results from each step.
    Shows progress to the user in real time.
    """
    results = {}
    progress = st.progress(0)
    status   = st.empty()

    try:
        # Step 2 — STT
        status.info("🎙️ Listening to your voice...")
        results["regional_text"] = speech_to_text(audio_bytes, lang_code)
        progress.progress(25)

        if not results["regional_text"]:
            raise RuntimeError("Could not understand the audio. Please speak clearly and try again.")

        # Step 3 — Translate to English
        status.info("🔄 Understanding your question...")
        results["english_question"] = translate_to_english(results["regional_text"], lang_code)
        progress.progress(45)

        # Steps 4 & 5 — LLM
        status.info("🤔 Getting your answer...")
        results["english_answer"] = ask_llm(results["english_question"], api_key)
        progress.progress(70)

        # Step 6 — Translate back
        status.info("🔄 Translating answer to your language...")
        results["regional_answer"] = translate_from_english(results["english_answer"], lang_code)
        progress.progress(85)

        # Steps 7 & 8 — TTS
        status.info("🔊 Preparing voice response...")
        results["audio"] = text_to_speech(results["regional_answer"], tts_lang)
        progress.progress(100)

        status.success("✅ Done! Listen to your answer below.")
        results["success"] = True

    except Exception as e:
        progress.empty()
        status.error(f"❌ Error: {str(e)}")
        results["success"] = False
        results["error"]   = str(e)

    return results


# ─────────────────────────────────────────────
# STREAMLIT UI
# ─────────────────────────────────────────────

def main():
    # ── Header ──────────────────────────────
    st.markdown("""
    <div style="text-align:center; padding: 1.5rem 0 0.5rem;">
        <div style="font-size: 3rem;">🛡️</div>
        <h1 style="font-size: 1.8rem; font-weight: 600; margin: 0.25rem 0 0.1rem;">Labour Shield</h1>
        <p style="color: #888; font-size: 0.95rem; margin: 0;">
            Speak your problem. We answer in your language.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # ── Sidebar: API Key ─────────────────────
    with st.sidebar:
        st.header("⚙️ Settings")
        st.markdown("**Groq API Key** (free)")
        api_key = st.text_input(
    "Groq API Key",
    type="password",
    value=st.secrets.get("GROQ_API_KEY", ""),
    placeholder="gsk_...",
    help="Get your free key at console.groq.com",
    label_visibility="collapsed",
)
        st.caption("🔗 [Get free key at console.groq.com](https://console.groq.com)")
        st.markdown("---")
        st.markdown("**About this app**")
        st.caption(
            "Labour Shield helps daily-wage workers ask questions about their rights, "
            "wages, and contracts — entirely by voice, in their own language."
        )

    # ── Language Selector ────────────────────
    st.subheader("1️⃣  Choose your language")
    selected_lang = st.selectbox(
        "Language",
        options=list(LANGUAGES.keys()),
        label_visibility="collapsed",
    )
    lang_info = LANGUAGES[selected_lang]
    lang_code = lang_info["stt"]
    tts_lang  = lang_info["tts"]

    st.markdown(f"<p style='color:#888; font-size:0.85rem;'>Selected: {selected_lang.strip()}</p>",
                unsafe_allow_html=True)

    st.divider()

    # ── Audio Input ──────────────────────────
    st.subheader("2️⃣  Record your question")
    st.caption("Press the microphone button, speak your question, then press stop.")

    audio_value = st.audio_input(
        "Speak now",
        label_visibility="collapsed",
    )

    # ── Example questions (for demo/testing) ─
    with st.expander("📝 Example questions you can ask"):
        st.markdown("""
        - My employer hasn't paid me for 2 months. What can I do?
        - My contractor is asking me to sign a paper I don't understand. Is this safe?
        - Someone told me I need to pay ₹500 to get a job. Is this a scam?
        - My landlord is threatening to throw me out without notice. What are my rights?
        - I got injured at work. Who will pay for my treatment?
        - My employer is keeping my ID documents. Is this legal?
        """)

    st.divider()

    # ── Run Pipeline ─────────────────────────
    st.subheader("3️⃣  Get your answer")

    if audio_value is not None:
        if not api_key:
            st.warning("⚠️ Please enter your Groq API key in the sidebar first.")
        else:
            # FIX 5: Read bytes ONCE, reuse everywhere
            audio_bytes = audio_value.read()
            # Add this right after: audio_bytes = audio_value.read()
            if audio_bytes:
                    st.write(f"✅ Audio captured: {len(audio_bytes):,} bytes")
                    
                    # Show detected format (first 4 bytes = magic bytes)
                    magic = audio_bytes[:4]
                    st.write(f"Format magic bytes: {magic.hex()}")
                    # webm starts with 1a45dfa3
                    # wav starts with 52494646
                    # ogg starts with 4f676753
            st.audio(audio_bytes, format="audio/webm")
            st.write("Audio size (bytes):", len(audio_bytes))

            if st.button("🎙️ Get Answer", type="primary", use_container_width=True):
                if len(audio_bytes) < 1000:
                    st.error("Audio too short — please record at least 2 seconds.")
                else:
                    results = run_full_pipeline(audio_bytes, lang_code, tts_lang, api_key)

                    if results.get("success"):
                        st.divider()
                        st.subheader("🔊 Your Answer (Voice)")
                        st.audio(results["audio"], format="audio/mp3", autoplay=True)

                        with st.expander("📖 See text version"):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.markdown("**Your question (transcribed)**")
                                st.info(results.get("regional_text", "—"))
                                st.markdown("**Translated to English**")
                                st.caption(results.get("english_question", "—"))
                            with col2:
                                st.markdown("**English answer**")
                                st.success(results.get("english_answer", "—"))
                                st.markdown(f"**Answer in {selected_lang.strip()}**")
                                st.info(results.get("regional_answer", "—"))

    else:
        st.info("👆 Record your question above, then click 'Get Answer'.")

    # ── Footer ───────────────────────────────
    st.divider()
    st.markdown("""
    <div style="text-align:center; color: #888; font-size: 0.8rem; padding-bottom: 1rem;">
        Built for daily-wage workers across India 🇮🇳<br>
        Free to use · Voice-first · Regional language support
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
