# RAG Study Assistant

A complete Streamlit RAG study app for uploaded PDFs. It extracts text with page numbers, embeds chunks into FAISS, retrieves grounded context, and generates answers with citations. It also includes summaries, quizzes, flashcards, concept explanations, exam prep, analytics, and chat history.

## Features

- **AI Study Chat** — grounded answers with source citations and page numbers.
- **My Documents** — PDF upload, processing, preview, compare, and delete.
- **PDF Summarizer** — short/detailed summaries, key points, revision notes, chapter view, PDF export.
- **Quiz Generator** — MCQ, True/False, and short-answer questions with grading and export.
- **Flashcards** — generated cards, flip UI, known/review tracking.
- **Concept Explainer** — simple, detailed, or exam-focused explanations from retrieved context.
- **Exam Preparation** — important questions, mock tests, and revision plan.
- **Study Analytics** — document, question, quiz, and activity metrics.
- **Chat History** — search, reload, export, clear, and delete conversations.
- **Settings** — edit `.env` from the UI, with a one-click safe retrieval preset.

## Quick start (Windows + VS Code)

1. Open VS Code in the project folder:

   ```powershell
   cd "D:\RAG_Study_Assistant"
   ```

2. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If activation is blocked, run:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Put your API key in `.env` (already present locally). Do not commit or share this file.

   ```env
   LLM_PROVIDER=groq
   GROQ_API_KEY=your_key_here
   GROQ_MODEL=openai/gpt-oss-20b
   EMBEDDING_PROVIDER=sentence_transformers
   SIMILARITY_THRESHOLD=0.08
   MAX_TOKENS=3000
   ```

5. Start the app:

   ```powershell
   streamlit run app.py
   ```

6. Open the URL printed in the terminal, usually <http://localhost:8501>.

## Project structure

```text
RAG_Study_Assistant/
├─ app.py                     Streamlit entrypoint and navigation
├─ config.py                  Env loading, settings, Windows-safe .env updates
├─ requirements.txt
├─ .env                       Local secrets and settings (not committed)
├─ .env.example               Safe template
├─ backend/
│  ├─ pdf_loader.py           PDF text extraction with page metadata
│  ├─ text_splitter.py        Page-aware chunking
│  ├─ embeddings.py           Local sentence-transformers / OpenAI embeddings
│  ├─ vector_store.py         FAISS index and metadata
│  ├─ retriever.py            Similarity search and source formatting
│  ├─ llm.py                  OpenAI-compatible chat, streaming, JSON helpers
│  ├─ rag_pipeline.py         Grounded prompt and not-found behavior
│  ├─ chatbot.py              Chat orchestration and suggestions
│  ├─ study_service.py        Application service wiring DB + RAG
│  ├─ summarizer.py           Summaries, key points, revision notes, PDF export
│  ├─ quiz_generator.py       Quiz creation and grading
│  └─ flashcard_generator.py  Flashcard creation
├─ database/
│  └─ db_manager.py           SQLite persistence
├─ frontend/
│  ├─ dashboard.py
│  ├─ chat.py
│  ├─ documents.py
│  ├─ summarizer.py
│  ├─ quiz.py
│  ├─ flashcards.py
│  ├─ concept_explainer.py
│  ├─ exam_prep.py
│  ├─ analytics.py
│  ├─ history.py
│  ├─ settings.py
│  ├─ ui.py                   Shared UI helpers
│  └─ styles.css
├─ assets/
└─ data/
   ├─ uploads/                Uploaded PDFs
   ├─ vector_db/              FAISS index and metadata
   └─ study_assistant.db      SQLite database
```

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `auto` | `groq`, `openai`, `custom`, `auto`, or `none` |
| `GROQ_API_KEY` | empty | Groq API key |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Groq chat model |
| `OPENAI_API_KEY` | empty | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI chat model |
| `CUSTOM_LLM_BASE_URL` | empty | OpenAI-compatible custom endpoint |
| `CUSTOM_LLM_MODEL` | empty | Custom endpoint model |
| `EMBEDDING_PROVIDER` | `sentence_transformers` | `sentence_transformers`, `openai`, `hash`, or `auto` |
| `SENTENCE_TRANSFORMER_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Local embedding model |
| `CHUNK_SIZE` | `900` | Characters per chunk |
| `CHUNK_OVERLAP` | `150` | Overlap between chunks |
| `TOP_K` | `6` | Retrieved chunks |
| `SIMILARITY_THRESHOLD` | `0.08` | Minimum cosine score |
| `TEMPERATURE` | `0.2` | Generation temperature |
| `MAX_TOKENS` | `3000` | Output token budget |
| `MAX_FILE_SIZE_MB` | `25` | Upload limit |
| `OCR_ENABLED` | `false` | OCR for scanned pages |
| `OCR_LANGUAGE` | `eng` | Tesseract language |
| `THEME` | `light` | `light` or `dark` |

## Troubleshooting chat

- **"I couldn't find that information"** — lower `SIMILARITY_THRESHOLD` to `0.05`–`0.10`, or click **Settings → Apply safe retrieval defaults**.
- **Empty answer** — increase `MAX_TOKENS` to `3000` or higher. Reasoning models such as `openai/gpt-oss-20b` can spend tokens before producing visible text.
- **Settings changes not taking effect** — stop and restart Streamlit, then refresh the browser.
- **No results after changing embeddings or chunk size** — delete `data/vector_db/*` and reprocess documents.
- **Windows `.env` permission error** — this version uses an in-place Windows-safe update. Restart VS Code/Streamlit if an older process is still running.

## Security

`.env` contains secrets. It is ignored by Git via `.gitignore`. Use `.env.example` when sharing the project. The local ZIP is for your own drive; do not upload or share it with the key included.
