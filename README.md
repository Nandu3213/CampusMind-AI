# CampusMind AI

A **Retrieval-Augmented Generation (RAG)** application for uploading college PDFs and asking natural-language questions. Answers use retrieved passages and include source filenames and page citations; when retrieval finds no sufficiently relevant passage, the app abstains.

Python 3.11+ · Streamlit · LangChain · FastEmbed · ChromaDB · pypdf · Google Gemini

## ✨ Features

- **📤 Multi-PDF Upload** — Upload and process multiple college documents at once
- **📄 PDF Extraction** — Page-wise text extraction with source and page metadata using `pypdf`
- **✂️ Intelligent Chunking** — Semantic-aware text splitting for better retrieval
- **🧠 Local Embeddings** — FastEmbed/ONNX using `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions, CPU)
- **💾 Persistent Storage** — ChromaDB vector store survives app restarts
- **🔍 Semantic Search** — Return relevant passages and abstain when matches are too weak
- **🤖 AI Answers** — Gemini-powered responses with source citations
- **📚 Source Citations** — See exactly which document and page each answer comes from
- **💬 Saved Conversations** — Keep questions, answers, and source citations in My Workspace
- **🗂️ My Workspace** — Search, filter, sort, rename, reopen, export, and delete saved documents and study outputs
- **📥 Local PDF Copies** — Workspace-managed copies of uploaded PDFs are content-addressed and verified before download
- **📝 AI Quiz Generator** — Create 5-, 10-, or 15-question quizzes grounded in one selected PDF, answer one question at a time, and review saved scores
- **📊 Study Progress** — See persistent Workspace document, saved-answer, note, quiz-score, and recent-activity statistics
- **🃏 AI Flashcards** — Generate cited cards from one selected PDF, flip to reveal answers, and persist known/revision status
- **🚫 Honest Responses** — Tells you when the uploaded documents do not provide enough information

### My Workspace data

Workspace metadata, saved questions, generated study materials, and conversations are stored locally in `data/workspace.sqlite3`. Workspace-managed PDF copies are stored under `data/workspace_documents/` using SHA-256 content IDs. These files are separate from the ChromaDB collection in `data/chroma_db/`; deleting a saved Workspace item does not remove ChromaDB records. Removing a source from Subject Library updates its Workspace status but does not delete the Workspace PDF copy.

The Workspace database is created on first use. Existing unrecognized SQLite files are left untouched and produce a safe storage error rather than being overwritten.

Workspace schema version 2 adds quiz-attempt and flashcard-deck/card tables. Existing version-1 Workspace records are retained during the versioned migration. Completed quizzes, scores, generated decks, and card review statuses remain available after app restarts. These features use the existing document-scoped RAG retrieval and Gemini configuration; generated study items require document/page citations that match the retrieved passages.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Streamlit UI                          │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ PDF      │  │ Chat         │  │ Source           │  │
│  │ Upload   │  │ Interface    │  │ Citations        │  │
│  └────┬─────┘  └──────┬───────┘  └──────────────────┘  │
│       │               │                                 │
├───────┼───────────────┼─────────────────────────────────┤
│       ▼               ▼                                 │
│  ┌─────────┐    ┌───────────┐    ┌──────────────────┐   │
│  │ PDF     │    │ Vector    │───▶│ Gemini LLM       │   │
│  │ (pypdf) │    │ Store     │    │ (LangChain)      │   │
│  └────┬────┘    │ (ChromaDB)│    └──────────────────┘   │
│       ▼         └───────────┘                           │
│  ┌─────────┐         ▲                                  │
│  │ Text    │         │                                  │
│  │ Chunker ├─────────┘                                  │
│  └─────────┘   FastEmbed / ONNX                         │
└─────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
college_knowledge_assistant/
├── app.py                      # Streamlit entry point
├── config.py                   # Central configuration
├── requirements.txt            # Dependencies
├── .env.example                # API key template
├── README.md
├── modules/
│   ├── pdf_extractor.py        # PDF text extraction (pypdf)
│   ├── text_chunker.py         # Document chunking (LangChain)
│   ├── embeddings.py           # Embedding generation (FastEmbed / ONNX)
│   ├── vector_store.py         # ChromaDB storage & retrieval
│   ├── llm_chain.py            # Gemini LLM integration
│   ├── study_tools.py          # Document-scoped retrieval for quiz and flashcard generation
│   ├── chat_manager.py         # In-session conversation history
│   ├── workspace_store.py      # Versioned Workspace items, quiz attempts, and flashcards
│   └── workspace_files.py      # Content-addressed Workspace PDF files
├── ui/
│   ├── sidebar.py              # Upload & document management
│   ├── chat_interface.py       # Chat display & input
│   ├── workspace.py            # Saved items and conversation management
│   ├── quiz_generator.py       # Interactive quiz and attempt review
│   ├── study_progress.py       # Persistent study statistics
│   ├── flashcards.py           # Flashcard decks and review actions
│   └── components.py           # Shared UI components
├── tests/
│   ├── test_pdf_extractor.py
│   ├── test_text_chunker.py
│   ├── test_embeddings.py
│   ├── test_vector_store.py
│   ├── test_llm_chain.py
│   ├── test_chat_interface.py
│   ├── test_sidebar_uploads.py
│   ├── test_chat_manager.py
│   ├── test_study_tools.py
│   ├── test_study_tool_ui.py
│   └── test_workspace_*.py
├── data/
│   ├── chroma_db/              # Persistent vector store
│   ├── workspace.sqlite3       # Created on first Workspace use
│   └── workspace_documents/    # Created when PDFs are uploaded
└── logs/
    └── app.log                 # Application logs
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11 or higher
- A Google Gemini API key ([get one free](https://aistudio.google.com/))

### Installation

1. **Clone or navigate to the project:**
   ```powershell
   Set-Location college_knowledge_assistant
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv .venv
   ```

3. **Install dependencies:**
   ```bash
   # Windows PowerShell
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

4. **Set up your API key:**
   ```bash
   # Windows PowerShell
   Copy-Item .env.example .env
   # Edit .env locally and replace the safe GOOGLE_API_KEY placeholder.
   # macOS/Linux: cp .env.example .env
   ```

5. **Run the app:**
   ```bash
   python -m streamlit run app.py
   ```

6. **Open your browser** at `http://localhost:8501`

The first PDF upload may take longer while FastEmbed downloads its model. Workspace storage is local to this project and is not synchronized or backed up automatically.

### Running Tests

```bash
# Run the full test suite
python -m pytest -v

# Run a specific test file
python -m pytest tests/test_pdf_extractor.py -v

# Check installed dependency consistency
python -m pip check
```

These are the project commands; fresh-install compatibility has not been independently verified in a separate clean environment.

## ⚙️ Configuration

All settings can be customized via environment variables in `.env`:

| Variable | Default | Description |
|---|---|---|
| `GOOGLE_API_KEY` | *(required)* | Your Gemini API key |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | FastEmbed model identifier (ONNX, 384 dimensions) |
| `LLM_MODEL_NAME` | `gemini-3.8-flash` | Gemini model configured in `config.py` |
| `LLM_TEMPERATURE` | `0.3` | LLM creativity (0.0–1.0) |
| `RETRIEVAL_TOP_K` | `5` | Number of chunks retrieved |
| `MAX_HISTORY_TURNS` | `10` | Conversation turns sent to LLM |
| `CHROMA_COLLECTION_NAME` | `college_docs` | ChromaDB collection |

## 🧪 Tech Stack

| Component | Technology | Why |
|---|---|---|
| Frontend | Streamlit | Rapid Python UI, great for data apps |
| PDF Parsing | pypdf | Pure-Python PDF parsing and page text extraction |
| Text Splitting | LangChain | Semantic-aware recursive splitting |
| Embeddings | FastEmbed / ONNX Runtime | Local CPU embeddings without importing PyTorch |
| Vector Store | ChromaDB | Persistent, no server needed |
| LLM | Google Gemini (`gemini-3.8-flash` by default) | Configurable through `LLM_MODEL_NAME` |
| Orchestration | LangChain | Unified interface for RAG pipeline |

## 📝 License

No `LICENSE` file is currently included, and this project does not specify licensing terms. The project owner must choose and add a license before redistribution; no license is implied here.
