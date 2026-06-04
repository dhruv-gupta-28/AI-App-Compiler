# AI Software Compiler

An engineered compiler system that converts natural language requirements into fully functioning, spec-compliant software applications through a structured multi-stage pipeline, deterministic cross-layer validation, targeted repair routines, and a dynamic execution runtime.

---

## 🚀 Key Architecture & Features

This project behaves like a traditional software compiler: **Natural Language Input ➔ Structured Configuration ➔ Consistency Validation ➔ Executable Runtime**.

```
                           AI COMPILER ARCHITECTURE
                           
  +------------------+     +------------------+     +------------------+
  |   User Prompt    | --> | Intent Extractor | --> | System Designer  |
  +------------------+     |    (Stage 1)     |     |    (Stage 2)     |
                           +------------------+     +------------------+
                                                             |
                                                             v
  +------------------+     +------------------+     +------------------+
  | Dynamic Preview  | <-- |   Consistency    | <-- | Schema Generator |
  |  (FastAPI & SQL) |     | Validator/Repair |     |    (Stage 3)     |
  +------------------+     +------------------+     +------------------+
```

1. **Multi-Stage Generation Pipeline**:
   - **Intent Extraction (Stage 1)**: Parses requirements into high-level features, roles, and entities. Detects vagueness or incomplete requirements, gating failure by listing assumptions and suggested clarification questions.
   - **Architecture Design (Stage 2)**: Formulates system design entities, column data attributes, relationships, and user journey steps.
   - **Technical Spec Generation (Stage 3)**: Translates design schemas into strict technical configurations (`ui_schema`, `api_schema`, `db_schema`, `auth_schema`, and `business_rules`).
2. **Deterministic Validator & Targeted Repair (Stage 4)**:
   - Evaluates schemas for **UI-to-API** (route match, field match), **API-to-DB** (query columns match), **Auth-to-UI/API** (permitted role checks), **Database Integrity** (primary/foreign keys), and **Business Rules** consistency (permissions and data ownership rules).
   - If validations fail, triggers a targeted repair loop containing the failed schemas and exact error trace logs, correcting issues without full-prompt restarts.
3. **Dynamic Sandbox Runtime**:
   - **Dynamic Database**: Automatically instantiates SQLite database tables based on `db_schema` and injects seed mock data (e.g. users, support requests, contacts) for instant interactivity.
   - **Dynamic API Server**: Exposes a catch-all route `/app/api/...` mapping endpoints, validating request bodies, verifying auth roles, gating premium paths, and executing SQLite CRUD.
   - **Dynamic SPA UI**: Renders forms, grids, tables, metrics, and graphs on the fly based on the `ui_schema`. Includes a developer toolbar to switch user testing roles and toggle Premium subscriptions.

---

## 📂 Project Structure

```
c:/AI-App-Compiler
├── backend/
│   ├── main.py                    # Unified FastAPI web server
│   ├── schemas/
│   │   └── contracts.py           # Pydantic models for compile validation
│   ├── pipeline/
│   │   ├── intent_extractor.py    # Parses NL input (Stage 1)
│   │   ├── system_designer.py     # High-level mapping (Stage 2)
│   │   ├── schema_generator.py    # Technical configurations draft (Stage 3)
│   │   └── utils.py               # Gemini request retrier (Backoff + Jitter)
│   ├── validators/
│   │   └── consistency.py         # Deterministic cross-layer rule validator
│   ├── repair/
│   │   └── engine.py              # Targeted LLM repair engine loop (Stage 4)
│   ├── runtime/
│   │   ├── app.db                 # Dynamically generated SQLite database
│   │   ├── database.py            # SQLite schema executor & mock seeder
│   │   └── router.py              # Catch-all dynamic FastAPI endpoint handler
│   ├── evaluation/
│   │   └── evaluator.py           # Benchmark suite containing 20 test prompts
│   └── outputs/                   # Directory for generated compiler outputs
├── frontend/
│   ├── index.html                 # Compiler dashboard interface
│   └── runtime.html               # Compiled SPA preview sandbox
├── docs/
│   └── walkthrough.md             # Developer architecture walkthrough
├── tests/
│   └── test_compiler.py           # Pytest unit tests for all stages
├── Dockerfile                     # Docker deployment specification
├── requirements.txt               # Project dependencies
├── conftest.py                    # Pytest import configurations
└── .gitignore                     # Git tracking exclusions
```

---

## ⚙️ Setup & Installation

### 1. Initialize Virtual Environment
Clone the repository and instantiate the Python virtual environment:
```powershell
python -m venv venv
venv\Scripts\activate
```

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Environment Configuration
Create a `.env` file at the root of the project and provide your Google Gemini API key:
```ini
GEMINI_API_KEY=your_gemini_api_key_here
```

---

## 💻 Running the Application

### 1. Launch the Server Locally
Start the unified FastAPI server which serves the compiler dashboard, evaluation suite, and dynamic preview:
```powershell
python -m uvicorn backend.main:app --reload
```
Open your browser and navigate to:
* **Compiler Dashboard**: `http://localhost:8000/`
* **Sandbox Runtime Preview**: `http://localhost:8000/runtime`

### 2. Run with Docker
Alternatively, you can build and run the application via Docker:
```bash
docker build -t ai-app-compiler .
docker run -p 8000:8000 --env-file .env ai-app-compiler
```

### 3. Run Automated Unit Tests
Verify consistency checks and schema validations using Pytest:
```powershell
pytest
```

### 4. Run Benchmark Evaluations
Run the benchmark evaluator to test compiling product prompts and log KPIs:
```powershell
python backend/evaluation/evaluator.py
```

---

## 💡 Reliability & Rate Limiting Design
This compiler is engineered to operate reliably on Google's Gemini Developer API free tier:
* **Rate-Limit Resilience**: Embedded retries with exponential backoffs and random jitter inside client calls to transparently recover from temporary `429 RESOURCE_EXHAUSTED` (RPM) rate limits.
* **Stable Schema Formats**: Removed dictionary schemas (`Dict[str, Any]`) and replaced them with structured array layouts of typed elements, preventing API schema compilation crashes.
* **Self-Healing IDs**: Dynamic generation of visual component IDs if they are omitted by the LLM, preventing validation parser crashes and boosting prompt compilations to `100.0%` success rates.
* **Quota Gating**: Free-tier Gemini keys have strict daily limits (`20 requests per day`). To run continuous compiles and full evaluation suites, we target the stable `gemini-2.5-flash` model or recommend upgrading to a Pay-As-You-Go API key.
