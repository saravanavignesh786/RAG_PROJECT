# RAG Study Assistant 📚

## About the Project

RAG Study Assistant is an AI-powered learning application that helps students study using their PDF documents.

You can upload your study materials, ask questions, get answers, create summaries, generate quizzes, and make flashcards.

The application uses **Retrieval-Augmented Generation (RAG)** to find relevant information from your uploaded PDFs and generate answers based on that information.

The main goal of this project is to make studying easier, faster, and more effective.

## Main Features

- **AI Study Chat:** Ask questions about your uploaded PDFs and get answers with page references.
- **My Documents:** Upload, view, and manage your PDF files.
- **PDF Summarizer:** Convert long documents into short summaries and important notes.
- **Quiz Generator:** Create quizzes to test your understanding.
- **Flashcards:** Create flashcards to remember important topics.
- **Concept Explainer:** Understand difficult topics through simple explanations.
- **Exam Preparation:** Generate important questions and practice tests.
- **Study Analytics:** Track your study activities and progress.
- **Chat History:** View and manage your previous conversations.
- **Settings:** Manage AI model and application settings.

## Technologies Used

- Python
- Streamlit
- FAISS
- SQLite
- Sentence Transformers
- Groq API
- LangChain-style RAG workflow

## How It Works

1. Upload a PDF document.
2. The application extracts text from the PDF.
3. The extracted text is divided into smaller sections.
4. Each section is converted into numerical representations called embeddings.
5. FAISS stores and searches these embeddings.
6. When you ask a question, the system finds the most relevant sections.
7. The AI generates an answer using the retrieved information.

## Project Structure

```text
RAG_Study_Assistant/
│
├── app.py
├── config.py
├── requirements.txt
├── README.md
│
├── backend/
│   ├── pdf_loader.py
│   ├── embeddings.py
│   ├── vector_store.py
│   ├── retriever.py
│   ├── rag_pipeline.py
│   ├── chatbot.py
│   ├── llm.py
│   ├── summarizer.py
│   ├── quiz_generator.py
│   └── flashcard_generator.py
│
├── frontend/
│   ├── dashboard.py
│   ├── chat.py
│   ├── documents.py
│   ├── summarizer.py
│   ├── quiz.py
│   ├── flashcards.py
│   ├── concept_explainer.py
│   ├── exam_prep.py
│   ├── analytics.py
│   ├── history.py
│   └── styles.css
│
├── database/
│   └── db_manager.py
│
├── assets/
└── data/
```

## Installation and Setup

### Step 1: Clone the Repository

```bash
git clone https://github.com/saravanavignesh786/RAG_PROJECT.git
```

### Step 2: Open the Project Folder

```bash
cd RAG_PROJECT
```

### Step 3: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 4: Activate the Virtual Environment

For Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 5: Install Required Packages

```bash
pip install -r requirements.txt
```

### Step 6: Configure the API Key

Create a `.env` file in the project folder and add your Groq API key.

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
```

Replace `your_api_key_here` with your actual API key.

**Important:** Never upload your `.env` file or API key to GitHub.

### Step 7: Run the Application

```bash
streamlit run app.py
```

Open the local URL displayed in your terminal, usually:

```text
http://localhost:8501
```

## Future Improvements

- Improve AI answer accuracy.
- Add support for more document formats.
- Improve the user interface.
- Add more learning and practice features.
- Improve document search and retrieval.

## Author

**Saravana Vignesh**

GitHub: https://github.com/saravanavignesh786

## Project Purpose

This project was developed to explore how AI, Python, and RAG technology can be used to build a smart learning assistant that helps students understand their study materials.

