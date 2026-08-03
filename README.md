# 🎓 English Academy - Enterprise EdTech Platform

[![FastAPI](https://img.shields.io/badge/FastAPI-0.100.0+-009688.svg?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB.svg?style=flat&logo=python)](https://www.python.org)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-D71F00.svg?style=flat&logo=sqlite)](https://www.sqlalchemy.org)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**English Academy** is a minimalist, modern, adult-oriented language learning platform designed for academic vocabulary mastery (B1, B2, C1 levels). Built with **FastAPI**, **SQLAlchemy**, and a high-performance **Vanilla JavaScript Single-Page Application (SPA)** architecture, it delivers a sleek SaaS user interface inspired by **Vercel**, **Linear**, and **Notion**.

---

## ✨ Key Features

### 1. 🎓 4-Stage 20-Word Interactive Workout Engine
Every lesson features a structured 4-stage pedagogical framework for 20 target vocabulary words:
- **Stage 1: Word Study** — Phonetic transcription and text-to-speech (TTS) audio pronunciation.
- **Stage 2: Flip Cards** — Active recall flashcards with 3D flip animation.
- **Stage 3: Multiple Choice** — Rapid vocabulary translation selection.
- **Stage 4: Spelling Input** — Precise spelling verification.
- **Stage 5: Audio Listening** — Speech recognition and auditory matching.
- **Final Exam** — Weighted evaluation with Gold, Silver, and Bronze medal awards.

### 2. 🧠 Leitner Spaced Repetition System (SRS)
- **Dedicated SRS Hub** (`/api/adaptive/grouped-tests`) with 20-word test card grouping.
- **90-Day Adaptive Intervals**: 1 day $\to$ 3 days $\to$ 7 days $\to$ 14 days $\to$ 30 days $\to$ 90 days.
- **Dynamic Mastery**: Mistake counters (`error_count`) decrement on correct answers. When `error_count == 0` and stage $\ge$ 6, words are automatically marked as `mastered` and removed from the active queue.

### 3. ☁️ Real-Time Cloud Save Engine
- Mid-workout state (current stage, step, sub-index, correct/incorrect counters, and lives) automatically syncs to SQLite DB after every action (`POST /api/workout/cloud-save`).
- Seamless multi-device session resume banner on the Dashboard (`▶ Продолжить урок`).

### 4. 🎨 Extended Cosmetics Shop & Avatar Renderer
- Purchase and equip **Avatars**, **Borders**, **Badges**, and **Pets**.
- Full multi-location cosmetic frame rendering across the Top Navigation, Profile Card, Leaderboard, and Social Friends List.

### 5. 🎯 Placement Test Engine
- Evaluates B1 and B2 proficiency across 10 adaptive test questions.
- Automatically unlocks appropriate course levels (B1, B2, or C1) based on performance scores.

---

## 🛠️ Technology Stack

- **Backend**: Python 3.11+, FastAPI, Uvicorn, SQLAlchemy ORM, SQLite DB (`app.db`), Passlib (Bcrypt), PyJWT.
- **Frontend**: Vanilla ES6+ JavaScript SPA, Modern CSS3 (CSS Variables, Flexbox/Grid, Dark Mode), Web Audio API, Web Speech API (TTS), Canvas Confetti.
- **Security**: Strict HTTP Security Headers (`X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection`), CORS controls, JWT Access & Refresh token rotation.

---

## 🚀 Quick Start & Installation Guide

### Prerequisites
- **Python 3.11+** installed on your system.

### 1. Clone Repository
```bash
git clone https://github.com/your-username/english-academy.git
cd english-academy
```

### 2. Create Virtual Environment & Install Dependencies
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Launch Development Server
```bash
uvicorn main:app --reload --port 8000
```

### 4. Access Platform
Open your browser and navigate to:
**[http://127.0.0.1:8000](http://127.0.0.1:8000)**

---

## 🔑 Super Admin Credentials

The system automatically seeds a Super Admin account on startup:

- **Username**: `meir`
- **Password**: `mikomiko10`
- **Privileges**: Infinite Lives (99999), 999,999 Gems, All Course Levels Unlocked, All Cosmetics Unlocked.

---

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.
