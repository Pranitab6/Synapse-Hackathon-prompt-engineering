# SYNAPSE — AI-Powered Study Management & Learning Platform

SYNAPSE is a unified Python & Streamlit study ecosystem built with pure native Streamlit components, SQLite persistence, document/transcript extraction, ReportLab PDF generation, and configurable AI integration (Google Gemini or OpenAI, plus a transparent local Demo Mode).

---

## Project Structure

```text
synapse/
├── app.py                     # Main Streamlit entrypoint and navigation
├── config.py                  # Paths, constants, upload limits, pastel theme presets
├── database.py                # SQLite schema, CRUD operations, export/import, demo seed
├── requirements.txt           # Python dependencies
├── .env.example               # Environment variable template
├── .streamlit/
│   └── config.toml            # Native pastel Streamlit theme
├── modules/
│   ├── dashboard.py           # Dynamic analytics dashboard
│   ├── subjects.py            # Subjects, units, topics, subtopics & central resource hub
│   ├── timer.py               # Timestamp-accurate Study Timer & separate Break Timer
│   ├── ai_assistant.py        # Multi-source ingestion, Notes Generator, Study Chat
│   ├── flashcards.py          # AI & custom flashcards with mastery tracking
│   ├── quizzes.py             # MCQ quiz generator, runner, history & weak topics
│   ├── exam_studio.py         # Exam Patterns, PYQs & cross-year analysis, Sample Paper Generator
│   ├── mock_exam.py           # Timed Mock Exam runner, Answer Keys, grading & post-exam analytics
│   ├── techniques.py          # 8 evidence-based study techniques & subject recommendations
│   ├── settings.py            # Theme presets, goals, breaks, reminders, AI config, backup/reset
│   ├── analytics.py           # Live analytics aggregation engine
│   └── ui_helpers.py          # Shared native Streamlit UI helpers
├── services/
│   ├── ai_service.py          # Gemini / OpenAI integration + clearly labelled Demo Mode
│   ├── file_processing.py     # Validation, safe upload storage, PDF/DOCX/PPTX/Image OCR extraction
│   ├── youtube_service.py     # YouTube URL parser and transcript fetcher
│   └── pdf_generator.py       # ReportLab PDF export for sample papers, answer keys, and notes
├── data/                      # SQLite database (`synapse.db`)
├── uploads/                   # Uploaded documents, exam patterns, and PYQs
└── tests/                     # Automated pytest suite
```

---

## Setup Instructions

1. **Create and activate a Python 3 virtual environment** (from the `synapse/` directory):

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables (optional for Live AI):**
   ```bash
   copy .env.example .env   # Windows
   # or: cp .env.example .env
   ```
   Edit `.env` to add your API key (see **AI API Configuration** below).

---

## Running the Application

From inside the `synapse/` directory:

```bash
streamlit run app.py
```

Or using the virtual environment directly from the parent folder:

```powershell
.\synapse\.venv\Scripts\streamlit.exe run synapse\app.py
```

On first launch, SYNAPSE automatically initializes `data/synapse.db` and seeds realistic sample data so you can explore every module immediately. You can clear or reload sample data anytime in **Settings -> Data Export, Import & Reset**.

---

## Running Automated Tests

```bash
pytest
```

---

## AI API Configuration

SYNAPSE never hardcodes API keys. Configure one of the following in `.env` (or as environment variables, or as a session-only key in **Settings -> AI API Configuration**):

### Option A: Google Gemini (Recommended)
1. Obtain a key from Google AI Studio.
2. In `.env`:
   ```env
   SYNAPSE_AI_PROVIDER=gemini
   GEMINI_API_KEY=your_gemini_api_key_here
   SYNAPSE_GEMINI_MODEL=gemini-2.5-flash
   ```

### Option B: OpenAI
1. Obtain a key from OpenAI Platform.
2. In `.env`:
   ```env
   SYNAPSE_AI_PROVIDER=openai
   OPENAI_API_KEY=your_openai_api_key_here
   SYNAPSE_OPENAI_MODEL=gpt-4o-mini
   ```

If `SYNAPSE_AI_PROVIDER=auto`, SYNAPSE uses Gemini if `GEMINI_API_KEY` is set, otherwise OpenAI if `OPENAI_API_KEY` is set, otherwise **Demo Mode**.

---

## External Service Requirements & Feature Breakdown

### Features That Work 100% Locally (No External Services Needed)
- **Dashboard & Analytics**: All overall/subject metrics, charts, and weak-topic tracking from SQLite.
- **Subjects & Syllabus**: Full CRUD for subjects, units, topics, subtopics, completion tracking, and central resource view.
- **Study & Break Timers**: Timestamp-accurate study/break tracking and session histories.
- **Document Extraction (Digital Text)**: PDF (`pypdf`), `.docx` (`python-docx`), `.pptx` (`python-pptx`), and pasted text.
- **Study Techniques**: Complete 8-technique library, subject assignments, and local rule-based recommendations.
- **Mock Examinations & PDF Exports**: Timed exam runner, objective auto-grading, manual descriptive grading, and ReportLab PDF downloads.
- **Settings & Backups**: Theme switching, study goals, JSON export/import, and workspace reset.
- **Demo Mode**: When no AI API key is configured, SYNAPSE runs in clearly labelled Demo Mode with deterministic local extraction/templates so all workflows remain testable without faking AI calls.

### Features That Depend on External Services / Binaries
| Feature | External Requirement | Fallback Behavior if Unavailable |
|---|---|---|
| Live AI Notes, Flashcards, MCQ Quizzes, Study Chat, Sample Paper Generation, Pattern/PYQ Extraction & Descriptive Feedback | **Gemini API** (`GEMINI_API_KEY`) or **OpenAI API** (`OPENAI_API_KEY`) + Internet | Clearly switches to **Demo Mode** with local deterministic/template output and pre-seeded sample data. |
| YouTube Lecture Transcripts | **YouTube Transcript API** + Internet access to YouTube | Shows error reason and accepts manually pasted transcripts/summaries. |
| Local Image / Scanned PDF OCR | **Tesseract OCR** binary installed on OS (`tesseract` on PATH or `TESSERACT_CMD` in `.env`) | Falls back to **AI Vision OCR** if a live AI API key is configured, or prompts for manual text entry/correction. |
