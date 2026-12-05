# FactLens

![CI](https://github.com/syedairhakazmi/FactLens/actions/workflows/ci.yml/badge.svg?branch=develop)
![Deploy](https://github.com/syedairhakazmi/FactLens/actions/workflows/cd.yml/badge.svg?branch=main)

A fact-checking system built as a Final Year Project at FAST-NUCES Islamabad. You give it a claim - in English or Urdu - and it runs it through an NLP pipeline to return a verdict, a confidence score, and the evidence it used.

---

## What it does

1. **Detects the input language** - auto-detects Urdu using Unicode ranges
2. **Resolves coreferences** - replaces pronouns with the nouns they refer to (e.g. "He said it" → "Elon Musk said the tweet")
3. **Classifies claims** - separates facts, opinions, questions, and non-checkable fragments
4. **Decomposes compound claims** - splits multi-part sentences into individual checkable claims
5. **Dual-track evidence retrieval** - queries native Urdu corpus (13,500+ passages) using Urdu BM25Plus + dense embeddings for regional claims, with cross-lingual fallback to global English benchmarks (FEVER, SciFact, AVeriTeC)
6. **Verifies each claim** - a DeBERTa-v3 NLI cross-encoder decides Supported / Refuted / Not Enough Evidence
7. **Aggregates verdict** - combines results from all sub-claims into one overall verdict
8. **Returns bilingual output** - if the input was Urdu, verdicts and reasons are shown in Urdu too

---

## Modules

| Module | Folder | What it does |
|---|---|---|
| API | `backend/app/api/` | FastAPI server - handles requests and runs the full pipeline |
| Claims Detector | `backend/app/claims/` | Classifies each sentence as Fact, Opinion, Question, or Non-Checkable |
| Coreference Resolver | `backend/app/coreference/` | Links pronouns to their referents using LingMessCoref |
| Claim Decomposer | `backend/app/decomposition/` | Splits compound sentences into atomic claims |
| Retriever | `backend/app/retrieval/` | BM25Plus + BAAI/bge-base dense embeddings, Urdu preprocessor, and 13,500+ passage Urdu corpus |
| Verifier | `backend/app/verification/` | DeBERTa-v3-large NLI model - gives Supported / Refuted / Not Enough Evidence |
| Translator | `backend/app/translation/` | Detects Urdu script, translates via MyMemory API, maps verdicts to Urdu |

---

## Datasets & Evidence Corpora

### English Benchmarks
- **FEVER / FEVER 2.0** - general domain factual assertions and entity claims
- **SciFact** - scientific abstracts and biomedical claims
- **AVeriTeC** - real-world web claims with multi-hop reasoning

### Native Urdu Corpus (13,500+ passages)
- **Urdu-News-Augmented Dataset** (Dr. Maaz Amjad - BBC Urdu, Jang, Express)
- **UrduFactCheck** (MBZUAI verified fact checks)
- **Urdu-Large-language-dataset** (ULNC regional and national coverage)
- **Ax-to-Grind-Urdu** (cross-lingual verification)

---

## Verdicts

| English | Urdu |
|---|---|
| Supported | تصدیق شدہ |
| Refuted | مسترد شدہ |
| Not Enough Evidence | ناکافی شواہد |
| Mixed | ملا جلا |
| Opinion | رائے |
| Non-Checkable | ناقابل تصدیق |

---

## Project structure

```
factlens/
├── backend/
│   ├── app/
│   │   ├── api/            FastAPI routes and pipeline orchestration
│   │   ├── claims/         Fact vs opinion detector
│   │   ├── coreference/    Coreference resolution
│   │   ├── decomposition/  Claim decomposer
│   │   ├── retrieval/      Hybrid BM25 + embedding search & Urdu preprocessor
│   │   ├── verification/   NLI-based claim verifier
│   │   └── translation/    Urdu detection and translation
│   ├── data/               Multi-benchmark corpora (FEVER, SciFact, AVeriTeC, corpus_urdu)
│   ├── tests/              pytest test suite (118 tests)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   └── App.jsx         Full React UI with bilingual support and RTL layout
│   └── package.json
└── .github/
    └── workflows/
        ├── ci.yml          Runs backend tests + frontend build on every push/PR
        └── cd.yml          Auto-deploys to GitHub Pages when main is updated
```

---

## Hate speech: status

Goal: label a text `hate`, `offensive` or `normal`, name the targeted group, and show the cue words, in English and Urdu.

### Done so far

- **Data prepared in one schema** (`id, text, label, target, lang, script, source, split`), in `backend/data/hate/` (kept out of git):

  | File | Rows | Language | hate / offensive / normal | Splits |
  |---|---|---|---|---|
  | `hatexplain.jsonl` | 19,192 | English | 5,930 / 5,473 / 7,789 | train 15,350, val 1,922, test 1,920 |
  | `hatecheck.jsonl` | 3,728 | English | 2,563 / 0 / 1,165 | test only (functional test suite) |
  | `hs_urdu_clean.jsonl` | 7,770 | Urdu | 3,232 / 3,593 / 945 | train 6,210, val 783, test 777 |

- **Scripts** (run from `backend/`):
  - `scripts/prepare_hate_data.py` cleans and converts the raw datasets (HateXplain, HateCheck, Urdu, Roman Urdu / RUHSOLD) and prints a report.
  - `scripts/check_dataset.py` finds exact and near-duplicate texts and near-duplicates with different labels.
  - `scripts/make_bilingual.py` adds English and Urdu labels and target groups, and optionally machine translations. The original `text` is never changed.
  - `scripts/view_translations.py` makes a translated file readable.
- **API placeholder:** `_run_analysis` ends with a keyword check (`animals`, `vermin`, `subhuman`, ...). It returns the response shape the UI already uses (`classification`, `target`, `cues`, `reason`), so a model can replace it without touching the frontend.

### Still to do

1. Run the near-duplicate check on every file and resolve duplicates that have different labels, so train and test do not leak into each other.
2. Have a native Urdu speaker check the Urdu target-group terms in `make_bilingual.py` and a sample of translations. Machine translations must not be used for evaluation unchecked.
3. Roman Urdu data is not prepared yet (`prepare_hate_data.py` supports RUHSOLD, the raw files are not downloaded). The Roman Urdu sentences users type are currently only converted to English.
4. Train a classifier: start with a multilingual transformer fine-tuned on the train splits (`hatexplain` + `hs_urdu_clean`), report macro-F1 per label and per language on the test splits.
5. Evaluate on HateCheck (it tests specific cases such as negation, slurs quoted in a counter-statement, and group names without hate) and fix the weak functionalities.
6. Find the targeted group (HateXplain and HateCheck carry a `target` column) and the cue words for the result card.
7. Replace the keyword check in `_run_analysis` with the model, run it per sentence instead of on the whole text, and show the result in the case file.
8. Add tests for the new module and a short section in the report on the datasets, labels, limits and the results from steps 4 and 5.

## Running locally

### Backend
```bash
cd backend
pip install -r requirements.txt
pip install pytest
python -m spacy download en_core_web_sm
uvicorn app.api.main:app --reload   # starts the API at http://localhost:8000
```

### Run tests
```bash
cd backend
python -m pytest tests/ -v          # runs all 118 tests
python -m pytest tests/test_urdu_retrieval.py -v   # runs Urdu retrieval tests
```

### Frontend
```bash
cd frontend
npm install
npm run dev       # starts UI at http://localhost:5173
npm run build     # production build
npm run lint      # check for code issues
```

---

## API

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Check if the server is running |
| `/api/analyze` | POST | Run the full fact-check pipeline on a claim |

**Example request:**
```json
POST /api/analyze
{ "text": "The Eiffel Tower was built in 1889." }
```

**Example Urdu request:**
```json
POST /api/analyze
{ "text": "ایفل ٹاور 1889 میں تعمیر کیا گیا تھا۔" }
```

---

## Branches

- `main` - stable, production-ready code
- `develop` - features go here first before going to main
- `feature/<name>` - one branch per feature, merged into develop via PR

---

## CI/CD

Every push or PR to `main` or `develop` runs two checks automatically:

- **Backend Tests** - runs all 118 pytest tests
- **Frontend Build** - runs ESLint and builds the Vite project

Both checks must pass before a PR can be merged.

When code is merged into `main`, the frontend is auto-deployed to GitHub Pages.
