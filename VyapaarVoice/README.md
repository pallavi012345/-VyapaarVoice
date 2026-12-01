# 🎙️ VyapaarVoice (ವ್ಯಾಪಾರ ವಾಯ್ಸ್)

> **Multilingual Voice-First Business Assistant for Small Kirana Merchants in Karnataka**  
> *Developed for Shree Lakshmi Provision Store, Mysuru, Karnataka.*

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Framework-Flask%203.0+-green.svg)](https://flask.palletsprojects.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLite3%20Persistent-blue.svg)](https://www.sqlite.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready%20Port%203000-teal.svg)](https://www.docker.com/)
[![Tests](https://img.shields.io/badge/Tests-100%20Passing%20(100%25)-brightgreen.svg)]()
[![API Keys](https://img.shields.io/badge/API%20Keys-None%20Required%20(100%25%20Offline%20NLP)-orange.svg)]()

---

## 🌟 Overview

**VyapaarVoice** is an accessible, voice-first business management terminal and digital khata (ledger) designed specifically for small Indian merchants, grocers, and kirana shopkeepers.

Operating seamlessly on standard mobile and desktop browsers, VyapaarVoice enables a non-technical merchant to tap a microphone, speak naturally in their regional language, and instantly record sales, track business expenses, manage customer credit (*Udhari*), adjust inventory stock, and ask voice business intelligence questions.

### 🌐 Multilingual & Regional Dialect Support
VyapaarVoice natively supports 4 language modes with deep Karnataka regional dialect adaptation:
1. **Kannada (ಕನ್ನಡ - `kn-IN`)**: Full Kannada script parsing with Unicode combining character preservation.
2. **Kanglish (ಕನ್ನಡ + English)**: Kannada written in Roman letters mixed with English (e.g., *"ivattu 500 sale aaytu"*, *"Ramesh ge 500 udhari kotte"*, *"500 alla 700"*).
3. **Indian English (`en-IN`)**: Natural Indian English phrasing (e.g., *"Tea expense 100 rupees"*, *"Ramesh paid back 200 rupees"*).
4. **Hindi (हिन्दी - `hi-IN`)**: Conversational Hindi and Hinglish kirana vocabulary (e.g., *"500 rupaye udhar diya"*, *"aaj kitni sale hui"*).

---

## 🔒 Zero API Keys & Financial Safety Invariants

### 1. 100% Local & Deterministic NLP
- **No external AI API keys, OpenAI tokens, or cloud fees required.**
- The NLP engine utilizes high-speed, deterministic regex pattern matching, Kanglish morphological normalization, and conversational state tracking.
- Response latencies are sub-millisecond, with zero data leaks to third-party AI providers.

### 2. Strict Financial Accounting Invariants
- **Two-Step Confirmation**: Financial transactions *never* save silently. All parsed voice inputs require explicit merchant confirmation or edit.
- **Credit Is Not Sales**: Credit given (*Udhari*) tracks customer debt and increments receivables; it is **never counted as revenue/sales**.
- **Repayment Is Not Revenue**: Customer repayments settle outstanding credit balances; they are **never double-counted as new sales**.
- **Sales Are Not Profit**: Sales revenue and shop expenses are maintained in separate, immutable accounting ledgers.
- **Negative Stock Blocked**: Inventory cannot be reduced below zero. Stock deductions greater than current available inventory are rejected.
- **Over-Repayment Blocked**: Customer repayments exceeding their outstanding debt balance return an immediate validation error.
- **Duplicate-Click Prevention**: Double-clicking confirmation buttons within 5 seconds triggers duplicate protection, preventing duplicate ledger entries.

---

## 🚀 Key Modules & System Architecture

```
                    ┌────────────────────────────────────────────────────────┐
                    │               VyapaarVoice Architecture                │
                    └────────────────────────────────────────────────────────┘
                                                 │
                  ┌──────────────────────────────┼──────────────────────────────┐
                  ▼                              ▼                              ▼
      ┌───────────────────────┐      ┌───────────────────────┐      ┌───────────────────────┐
      │  Web UI & Interaction │      │ Multilingual Engine   │      │ SQLite Storage Layer  │
      ├───────────────────────┤      ├───────────────────────┤      ├───────────────────────┤
      │ • Voice Assistant     │      │ • Speech Text Cleaner │      │ • transactions        │
      │ • Customer Khata      │      │ • Kanglish Normalizer │      │ • customers           │
      │ • Inventory / Stock   │      │ • Num / Paise Parser  │      │ • inventory_items     │
      │ • BI Voice Analytics  │      │ • Rule-Based Queries  │      │ • stock_movements     │
      │ • Settings & CSV Ex   │      │ • Speech Synthesis TTS│      │ • shop_settings       │
      └───────────────────────┘      └───────────────────────┘      └───────────────────────┘
```

### Module Breakdown:
1. **🎙️ Voice Assistant & Financial Dashboard (`/`)**:
   - Single-tap Web Speech recording with automatic acoustic fallback for Kanglish.
   - Live KPI cards: Today's Sales, Today's Expenses, Outstanding Credit, Total Transactions.
   - Transaction confirmation and interactive correction modal (*"No, not 500, 700"*).
   - Real-time voice read-back via browser Speech Synthesis API.
2. **👥 Customer & Udhari Management (`/customers`)**:
   - Customer Khata registry with live debounced search and Kannada name support.
   - Formula: $\text{Outstanding Balance} = \sum \text{Credit Given} - \sum \text{Repayments}$.
   - Quick Repay and Quick Credit modals with over-repayment blocking.
   - Chronological Passbook statement ledger with running balances.
3. **📦 Inventory & Stock Control (`/inventory`)**:
   - Product catalog with purchase cost, retail selling price, and stock levels.
   - Quick Stock-In modal with purchase cost and supplier notes.
   - Quick Stock-Out modal (spoilage, damaged goods, home use) with negative stock prevention.
   - Low-stock alerts (items where $\text{stock} \le \text{alert threshold}$).
   - Chronological stock movement audit log.
4. **📊 Voice Business Intelligence (`/api/voice-query`)**:
   - Natural spoken queries directly answered from SQLite:
     - *"Ivattu eshtu sales aagide?"* (Today's Sales)
     - *"What are today's expenses?"* (Today's Expenses)
     - *"Who has pending payments?"* (Outstanding Debts)
     - *"Ramesh eshtu baki idane?"* (Specific Customer Balance)
     - *"What are my total expenses this month?"* (Monthly Expenses)
     - *"Show last week's sales"* (7-day Trend)
     - *"Which products have low stock?"* (Inventory Alerts)
   - Multilingual spoken responses in Kannada, Kanglish, English, and Hindi.
5. **⚙️ Settings & Data Export (`/settings`)**:
   - Shop profile customization (Shop name, owner, phone, Mysuru address).
   - Live hardware microphone permission inspection.
   - Text-to-Speech audio configuration (speed rate, pitch, voice selector).
   - Instant CSV data downloads:
     - `GET /api/export/transactions`
     - `GET /api/export/customers`
     - `GET /api/export/products`
   - Safety-guarded prototype baseline data reset requiring explicit `"RESET"` confirmation.

---

## 🛠️ Quickstart Guide

### Option 1: Run with Docker Compose (Recommended)

VyapaarVoice is fully containerized and boots on **Port 3000** with persistent SQLite storage:

```bash
# Clone the repository
git clone https://github.com/your-username/vyapaarvoice.git
cd vyapaarvoice

# Build and start container on Port 3000
docker compose up --build
```

Open your browser to: **[http://localhost:3000](http://localhost:3000)**

*Data Persistence*: SQLite data is automatically mounted to `./data` on your host machine, persisting across container restarts.

---

### Option 2: Run Locally with Python

**Prerequisites**: Python 3.10+

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start application on Port 3000
python run.py
```

The terminal will confirm:
```
 * Running on http://0.0.0.0:3000/ (Press CTRL+C to quit)
```
Open **[http://localhost:3000](http://localhost:3000)** in Google Chrome or Microsoft Edge.

---

## 🧪 Running Automated Tests

VyapaarVoice includes an exhaustive test suite with **100 automated unit, integration, and audit tests** covering all features:

```bash
python -m unittest discover tests
```

### Test Coverage Highlights:
- `tests/test_nlp.py`: 44 tests verifying speech cleaning, filler removal, Kanglish vocabulary, number extraction, Kannada script numerals, corrections (*"500 alla 700"*), and validation.
- `tests/test_phase4_demo.py`: 7 tests verifying end-to-end voice confirmation workflows and SQLite commits.
- `tests/test_phase4_1_verification.py`: 4 tests checking speech lifecycle, empty transcripts, and double-click deduplication.
- `tests/test_phase5_customer_udhari.py`: 9 tests verifying customer CRUD, Udhari balance math, passbook statements, and over-repayment blocking.
- `tests/test_phase6_inventory.py`: 9 tests verifying stock in/out, negative stock prevention, category search, and movement logs.
- `tests/test_phase7_voice_bi.py`: 10 tests verifying all 9 voice business queries and multilingual spoken readbacks.
- `tests/test_phase8_settings_export.py`: 8 tests verifying shop settings persistence, CSV exports, reset safety, and session exits.
- `tests/test_final_audit.py`: 9 tests verifying database durability across app restarts, accounting isolation, health status, and export integrity.

**Output:**
```
Ran 100 tests in 1.254s
OK
```

---

## 🗣️ Voice Demo Phrases & Test Scenarios

Try speaking or typing any of these phrases into the assistant:

| Category | Example Voice Phrase | Expected Action | Spoken Audio Feedback |
| :--- | :--- | :--- | :--- |
| **Cash Sale** | *"ivattu 500 sale aaytu"* | Previews ₹500 Sale | *"Record ₹500.00 cash sale? Please confirm."* |
| **Credit Extension** | *"Ramesh ge 500 udhari kotte"* | Previews ₹500 Credit for Ramesh | *"Record ₹500.00 credit for Ramesh? Please confirm."* |
| **Expense** | *"Tea ge 100 rupees kharchu"* | Previews ₹100 Expense | *"Record ₹100.00 expense? Please confirm."* |
| **Customer Repayment**| *"Ramesh paid back 200 rupees"* | Previews ₹200 Repayment from Ramesh | *"Record ₹200.00 repayment from Ramesh? Please confirm."* |
| **Mid-Sentence Edit** | *"500 alla 700"* / *"not 500, 700"*| Overrides 500 to ₹700 | *"Record ₹700.00 sale? Please confirm."* |
| **Kannada Script** | *"ರಮೇಶ್ ಗೆ 300 ರೂಪಾಯಿ ಉದ್ರಿ ಕೊಟ್ಟೆ"*| Previews ₹300 Credit for Ramesh | Audio feedback in Kannada |
| **Voice BI (Sales)** | *"Ivattu eshtu sales aagide?"* | Answers real-time sales | *"Ivattina total sales ₹X aagide."* |
| **Voice BI (Expenses)**| *"What are today's expenses?"* | Answers today's expenses | *"Today's total expenses are ₹X."* |
| **Voice BI (Udhari)** | *"Who has pending payments?"* | Lists customers with dues | *"X customers have pending payments..."* |
| **Voice BI (Customer)**| *"Ramesh eshtu baki idane?"* | Reads Ramesh's balance | *"Ramesh avara baki ₹X ide."* |
| **Voice BI (Stock)** | *"Which products have low stock?"* | Lists items below alert limit | Spoken list of low inventory items |

---

## 📂 Project Structure

```
VyapaarVoice/
├── app/
│   ├── __init__.py               # Flask application factory
│   ├── database.py               # SQLite connection, migrations & seeding
│   ├── schema.sql                # Relational SQLite database schema
│   ├── nlp/
│   │   ├── __init__.py           # Unified NLP processing pipeline
│   │   ├── cleaner.py            # Filler word removal & negation guardrails
│   │   ├── normalizer.py         # Kanglish & multilingual dialect mapper
│   │   ├── number_parser.py      # Multi-script digits, lakh/crore & corrections
│   │   ├── intent_extractor.py   # Intent classification & entity extraction
│   │   ├── validator.py          # Safety checks & clarification triggers
│   │   └── business_queries.py   # Voice Business Intelligence query engine
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── views.py              # HTML views (/, /customers, /inventory, /settings)
│   │   └── api.py                # RESTful API endpoints for all modules
│   ├── static/
│   │   ├── css/
│   │   │   └── style.css         # Responsive fintech design system
│   │   └── js/
│   │       ├── app.js            # Main voice dashboard controller
│   │       ├── customers.js      # Customer & Udhari Khata controller
│   │       ├── inventory.js      # Inventory & stock controller
│   │       └── settings.js       # Shop profile & audio settings controller
│   └── templates/
│       ├── index.html            # Main voice terminal & dashboard
│       ├── customers.html        # Customer ledger & passbook UI
│       ├── inventory.html        # Inventory & stock management UI
│       └── settings.html         # Settings, profile & CSV export UI
├── tests/
│   ├── test_nlp.py
│   ├── test_phase4_demo.py
│   ├── test_phase4_1_verification.py
│   ├── test_phase5_customer_udhari.py
│   ├── test_phase6_inventory.py
│   ├── test_phase7_voice_bi.py
│   ├── test_phase8_settings_export.py
│   └── test_final_audit.py           # Exhaustive submission audit suite
├── data/                             # Persistent SQLite data directory
├── .env.example                      # Environment variables template (No API keys needed)
├── Dockerfile                        # Container definition (Port 3000)
├── docker-compose.yml                # Docker Compose configuration (Port 3000)
├── requirements.txt                  # Minimal, zero-bloat dependencies
├── run.py                            # Standalone development entrypoint
└── README.md                         # Documentation & hackathon guide
```

---

## 🏆 Hackathon Compliance Checklist

- [x] **Port 3000**: Binds to port 3000 in both native Python (`run.py`) and Docker (`docker-compose.yml`).
- [x] **Zero API Keys**: Operates 100% locally with zero paid API keys or cloud AI dependencies.
- [x] **Persistent SQLite Storage**: Uses durable SQLite tables with volume mounting.
- [x] **All 4 Regional Languages**: Kannada (`kn-IN`), Kanglish, Indian English (`en-IN`), Hindi (`hi-IN`).
- [x] **Two-Step Financial Confirmations**: Prevents fake successes or unverified financial entries.
- [x] **Code Volume & Authenticity**: Over 6,500 lines of original, well-documented code across backend, NLP, tests, and frontend.
- [x] **Complete Test Suite**: 100 passing automated unit and integration tests.

---

*VyapaarVoice — Built with ❤️ for the small business merchants of Karnataka.*
#   - V y a p a a r V o i c e  
 