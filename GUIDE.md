# Labour Shield — Complete Build Guide
### From Zero to Deployed App (Beginner-Friendly)

---

## What You're Building

An AI voice assistant for daily-wage workers that:
1. Listens to them speak in Tamil / Hindi / Telugu (etc.)
2. Transcribes their speech
3. Translates to English
4. Gets an answer from a free AI
5. Translates back to their language
6. Speaks the answer aloud

**Cost: ₹0 forever** on free tiers. No credit card needed.

---

## PHASE 1 — Install Everything on Your Computer

### Step 1.1 — Install Python

1. Go to **https://python.org/downloads**
2. Download Python **3.10** or higher
3. During install, **tick the box** that says "Add Python to PATH"
4. Open a terminal (search "Command Prompt" on Windows, "Terminal" on Mac/Linux)
5. Type this to confirm it worked:
   ```
   python --version
   ```
   You should see something like `Python 3.11.4`

---

### Step 1.2 — Install Git

1. Go to **https://git-scm.com/downloads**
2. Download and install for your operating system
3. Confirm it works:
   ```
   git --version
   ```

---

### Step 1.3 — Create a project folder

In your terminal, run these commands one by one:

```bash
mkdir labour-shield
cd labour-shield
```

This creates a folder called `labour-shield` and enters it.

---

### Step 1.4 — Create a virtual environment

A virtual environment keeps this project's packages separate from everything else on your computer.

```bash
python -m venv venv
```

Now **activate** it:

- **Windows:**
  ```
  venv\Scripts\activate
  ```
- **Mac / Linux:**
  ```
  source venv/bin/activate
  ```

You'll see `(venv)` appear at the start of your terminal line. That means it's active.

---

### Step 1.5 — Install all required packages

Copy the `requirements.txt` file into your `labour-shield` folder, then run:

```bash
pip install -r requirements.txt
```

This will take **5–10 minutes** — it's downloading AI models. Let it finish completely.

> **If you get errors on Windows:** Run the terminal as Administrator (right-click → Run as Administrator)

> **If torch gives errors:** Install it separately first:
> `pip install torch --index-url https://download.pytorch.org/whl/cpu`
> Then re-run the requirements install.

---

## PHASE 2 — Get Your Free API Key

### Step 2.1 — Get Groq API Key (the AI brain — completely free)

1. Go to **https://console.groq.com**
2. Click "Sign Up" — use Google or email
3. After signing in, click **"API Keys"** in the left menu
4. Click **"Create API Key"**
5. Name it anything (e.g. "labour-shield")
6. **Copy the key** — it looks like `gsk_abc123...`
7. Save it somewhere safe (Notepad, Notes app) — you only see it once

> The free tier gives you **6,000 tokens per minute** — enough for hundreds of questions per day.

---

## PHASE 3 — Set Up Your Project Files

### Step 3.1 — Copy all project files

Make sure your `labour-shield` folder has these files:
```
labour-shield/
├── app.py
├── requirements.txt
├── .gitignore
└── .streamlit/
    ├── config.toml
    └── secrets.toml
```

Copy each file from this guide into those exact locations.

---

### Step 3.2 — Add your API key for local testing

Open `.streamlit/secrets.toml` and uncomment the last line:

```toml
GROQ_API_KEY = "gsk_your_actual_key_here"
```

Replace `gsk_your_actual_key_here` with the key you copied from Groq.

> **Important:** This file is in `.gitignore` so it will never be uploaded to GitHub.
> On Streamlit Cloud, you'll add the key through the web dashboard instead.

---

## PHASE 4 — Run the App Locally

### Step 4.1 — Start the app

In your terminal (make sure you're in the `labour-shield` folder with venv active):

```bash
streamlit run app.py
```

Your browser should open automatically to `http://localhost:8501`

If it doesn't open, copy that URL and paste it into your browser.

---

### Step 4.2 — Test the app

1. In the app, **select a language** (e.g. Tamil)
2. Click the **microphone button** to record
3. Speak a test question like: *"My employer hasn't paid me for 2 months"*
4. Click **"Get Answer"**
5. Wait ~10–30 seconds the first time (models are loading)
6. You should hear the answer spoken in your chosen language

> **First run is slow** because it downloads AI translation models (~200MB). After that it's fast.

---

### Step 4.3 — Troubleshoot common errors

| Error | Fix |
|-------|-----|
| `ModuleNotFoundError: No module named 'faster_whisper'` | Run: `pip install faster-whisper` |
| `ModuleNotFoundError: No module named 'groq'` | Run: `pip install groq` |
| `Invalid API key` | Check your Groq key in secrets.toml |
| `No audio recorded` | Allow microphone permissions in your browser |
| `Translation model not found` | The Helsinki-NLP model for that language may not exist. The app will fall back to googletrans automatically. |
| `torch not found` | Run: `pip install torch --index-url https://download.pytorch.org/whl/cpu` |

---

## PHASE 5 — Deploy to the Internet (Free)

This makes your app accessible to anyone via a URL you can share on WhatsApp.

### Step 5.1 — Create a GitHub account

1. Go to **https://github.com**
2. Click "Sign Up"
3. Complete registration

---

### Step 5.2 — Create a new repository

1. On GitHub, click the **"+"** button (top right) → "New repository"
2. Name it `labour-shield`
3. Set it to **Public**
4. Do NOT add README or .gitignore (you already have them)
5. Click **"Create repository"**

---

### Step 5.3 — Push your code to GitHub

In your terminal, run these commands one by one:

```bash
git init
git add .
git commit -m "Initial commit - Labour Shield app"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/labour-shield.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your actual GitHub username.

> When asked for password, GitHub now requires a "Personal Access Token" instead.
> Go to GitHub → Settings → Developer Settings → Personal Access Tokens → Generate new token.
> Use that token as your password.

---

### Step 5.4 — Deploy on Streamlit Community Cloud

1. Go to **https://share.streamlit.io**
2. Sign in with your GitHub account
3. Click **"New app"**
4. Fill in:
   - **Repository:** `YOUR_USERNAME/labour-shield`
   - **Branch:** `main`
   - **Main file path:** `app.py`
5. Click **"Advanced settings"**
6. Under **"Secrets"**, paste:
   ```toml
   GROQ_API_KEY = "gsk_your_actual_key_here"
   ```
7. Click **"Deploy"**

Deployment takes **3–5 minutes**. After that, you get a public URL like:
`https://labour-shield-abc123.streamlit.app`

**Share this URL on WhatsApp with workers!**

---

## PHASE 6 — Customise for Your Needs

### Add more languages

In `app.py`, find the `LANGUAGES` dictionary and add entries:

```python
"Gujarati (ગુજરાતી)": {"stt": "gu", "nmt": "gu", "tts": "gu"},
"Punjabi  (ਪੰਜਾਬੀ)":  {"stt": "pa", "nmt": "pa", "tts": "pa"},
```

### Change what the AI knows

Find `SYSTEM_PROMPT` in `app.py` and edit it. For example, if workers ask mostly about wages:

```python
SYSTEM_PROMPT = """You are a legal aid advisor for daily-wage workers in India.
Focus especially on: Minimum Wages Act, Payment of Wages Act, MGNREGA rights,
construction worker welfare boards, and reporting wage theft to labour inspectors.
Keep answers under 5 sentences. Be practical and specific."""
```

### Improve TTS voice quality (optional, free tier)

Sign up at **https://elevenlabs.io** (10,000 characters/month free).
Replace the `text_to_speech()` function with the ElevenLabs SDK.

---

## PHASE 7 — Architecture Summary

```
Worker speaks
     │
     ▼
[Streamlit UI] ──── audio bytes
     │
     ▼
[faster-whisper] ── Speech-to-Text ──► Regional text
     │
     ▼
[Helsinki-NLP] ──── Translate ────────► English text
     │
     ▼
[Groq / Llama3] ─── LLM answer ───────► English answer
     │
     ▼
[Helsinki-NLP] ──── Translate back ───► Regional text
     │
     ▼
[gTTS] ─────────── Text-to-Speech ────► Audio file
     │
     ▼
[st.audio()] ────── Plays to worker
```

---

## Free Tier Limits Summary

| Service | Free Limit | Enough for? |
|---------|-----------|-------------|
| Groq API | 6,000 tokens/min, 500k tokens/day | ~300 questions/day |
| Streamlit Cloud | Unlimited apps, 1GB RAM | Full deployment |
| gTTS | Unlimited | Unlimited |
| faster-whisper | Runs locally, no limit | Unlimited |
| Helsinki-NLP | Runs locally, no limit | Unlimited |

---

## Need Help?

- **Streamlit docs:** https://docs.streamlit.io
- **Groq docs:** https://console.groq.com/docs
- **HuggingFace models:** https://huggingface.co/Helsinki-NLP
- **faster-whisper:** https://github.com/SYSTRAN/faster-whisper
