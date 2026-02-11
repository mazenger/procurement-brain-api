# Procurement Brain

**AI-Powered Decision Intelligence Platform for Procurement**

Procurement Brain transforms procurement from reactive execution into proactive strategy by synthesizing market intelligence with internal operational reality and user-provided context.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Data Models](#data-models)
- [Usage Examples](#usage-examples)
- [Development](#development)

---

## Overview

### Mission
Enable procurement leaders to make confident, defensible **buy / wait / re-source** decisions by synthesizing market intelligence with internal operational reality and user-defined priorities.

### North Star
Every material purchasing decision has a clear recommendation, quantified risk, documented rationale, and incorporates user-defined priorities.

### Target Users
| Persona | Role | Needs |
|---------|------|-------|
| **Procurement Strategist** | Owns sourcing strategy and supplier risk | Cost savings, continuity, resilience |
| **Category Manager / Buyer** | Executes purchase decisions | Speed, clarity, justification |
| **Supply Chain Executive** | Decision approver | Line-down risk, cash flow, long-term exposure |

---

## Features

### Core Capabilities

1. **Single-Part Decision**
   - Accepts natural language questions
   - Asks clarifying questions to capture missing information
   - Provides BUY/WAIT/RE-SOURCE recommendations

2. **Input Capture Stage**
   - Parses natural language to extract signals (budget, inventory %, forecast changes)
   - Identifies missing information and generates clarifying questions
   - Stores user context for personalized recommendations

3. **Scenario Simulation Engine**
   - Generates three scenarios: BUY, WAIT, RE-SOURCE
   - Calculates expected cost, stockout probability, cash impact
   - Selects best scenario based on user preferences

4. **Risk Scoring Engine**
   - Lifecycle risk (EOL, obsolescence)
   - Lead time risk
   - Inventory risk
   - Forecast/demand risk
   - Composite weighted scoring with user-adjustable weights

5. **LLM Reasoning Layer**
   - Generates natural language explanations
   - Answers follow-up questions
   - Cites inputs including user-defined constraints

6. **Decision Audit Trail**
   - Full logging of inputs, scores, rules triggered
   - Session-linked decisions for traceability
   - JSON storage of scenarios and user context

---

## Architecture

```
User submits raw question (natural language)
      │
      ▼
┌──────────────────────┐
│ Input Capture Stage  │ ← Extracts known signals, identifies missing info
│ (Clarifying Questions)│
└─────────────┬────────┘
              │
              ▼
┌───────────────┐
│ Preprocessing │ ← Normalizes data, maps to canonical fields
└──────┬────────┘
       │
       ▼
┌───────────────┐
│ Decision Engine│ ← Considers internal, market, and user input
└──────┬────────┘
       │
┌───────────────┐
│ LLM Reasoning │ ← Generates clear, business-friendly explanation
└──────┬────────┘
       ▼
Action Compass Chat Output (Recommendation + Rationale)
```

### Project Structure

```
procurment/
├── app/
│   ├── api/
│   │   ├── __init__.py
│   │   ├── chat.py           # Chat endpoints (input, analyze)
│   │   └── decision.py       # Decision endpoint
│   ├── models/
│   │   ├── __init__.py
│   │   └── models.py         # SQLAlchemy ORM models
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── schemas.py        # Pydantic request/response schemas
│   ├── services/
│   │   ├── __init__.py
│   │   ├── chat_service.py       # User input storage
│   │   ├── decision_service.py   # Main decision logic
│   │   ├── input_capture_service.py  # NLP signal extraction
│   │   ├── llm_reasoning.py      # LLM integration
│   │   ├── risk_engine.py        # Risk scoring algorithms
│   │   └── scenario_engine.py    # BUY/WAIT/RE-SOURCE simulation
│   ├── .env                 # Environment variables (not committed)
│   ├── config.py             # Database & OpenAI configuration
│   └── main.py               # FastAPI application entry point
├── requirements.txt
└── README.md
```

---

## Installation

### Prerequisites
- Python 3.10+
- Oracle Instant Client (for Oracle database connectivity)
- Access to OpenAI-compatible LLM endpoint

### Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd procurment
   ```

2. **Create virtual environment**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   # or
   source .venv/bin/activate  # Linux/Mac
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables** (see [Configuration](#configuration))

5. **Run the application**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

---

## Configuration

### Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `llm_api_key` | LLM API key | `sk-your-api-key` |
| `llm_base_url` | LLM endpoint base URL | `http://your-llm-endpoint:4000` |
| `ORACLE_USER` | Oracle database username | `your_user` |
| `ORACLE_PASSWORD` | Oracle database password | `your_password` |
| `ORACLE_DSN` | EZCONNECT string | `host:port/service_name` |
| `ORACLE_ENCODING` | Character encoding (optional) | `UTF-8` |

### Environment File

Create `app/.env` with your credentials:
```env
llm_api_key=sk-your-api-key
llm_base_url=http://your-llm-endpoint:4000
ORACLE_USER=your_user
ORACLE_PASSWORD=your_password
ORACLE_DSN=host:port/service_name
```

The LLM client and database connection are configured automatically from these environment variables via `python-dotenv`.

---

## API Reference

### Base URL
```
http://localhost:8000
```

### Endpoints

#### POST `/chat/input`
Store user input and context for a decision session.

**Request Body:**
```json
{
  "session_id": "unique-session-id",
  "question": "Lead times for my critical microcontrollers are creeping up...",
  "budget_limit": 2000000,
  "risk_tolerance": "low",
  "alt_supplier_ok": true,
  "time_horizon_weeks": 12,
  "additional_notes": "Q4 forecast increased 15%"
}
```

**Response:**
```json
{
  "session_id": "unique-session-id",
  "status": "stored",
  "budget": 2000000,
  "risk_tolerance": 0.25,
  "alt_supplier_ok": true,
  "time_horizon_weeks": 12
}
```

---

#### POST `/chat/analyze`
Analyze user input and return clarifying questions if needed.

**Request Body:** Same as `/chat/input`

**Response:**
```json
{
  "session_id": "unique-session-id",
  "has_missing_info": true,
  "missing_fields": [
    {
      "field_name": "risk_tolerance",
      "question": "What is your risk tolerance? (Low / Medium / High)",
      "required": true
    }
  ],
  "extracted_data": {
    "budget_limit": 2000000,
    "inventory_percent": 60,
    "forecast_change": 15,
    "region": "Asia"
  }
}
```

---

#### GET `/decision/{part_number}/{session_id}`
Compute a procurement decision for a specific part.

**Path Parameters:**
- `part_number`: The part identifier (com_id)
- `session_id`: The user session ID

**Response:**
```json
{
  "recommendation": "Buy now to mitigate supply risk",
  "confidence": 0.65,
  "rationale": "**Recommendation: Buy now...** (detailed markdown explanation)",
  "scenarios": [
    {
      "scenario": "BUY",
      "expected_cost": 2000000,
      "stockout_probability": 0.05,
      "cash_impact": -2000000,
      "risk_score": 0.2
    },
    {
      "scenario": "WAIT",
      "expected_cost": 2200000,
      "stockout_probability": 0.45,
      "cash_impact": 0,
      "risk_score": 0.6
    },
    {
      "scenario": "RE_SOURCE",
      "expected_cost": 2415000,
      "stockout_probability": 0.25,
      "cash_impact": -2415000,
      "risk_score": 0.35
    }
  ],
  "user_context_applied": {
    "budget_limit": 2000000,
    "risk_tolerance": "low",
    "alt_supplier_ok": true,
    "time_horizon_weeks": 12
  }
}
```

---

## Data Models

### PartSnapshot (SE_PARTS)
External part data from SiliconExpert.

| Field | Type | Description |
|-------|------|-------------|
| `com_id` | BigInteger | Primary key |
| `lifecycle_status` | String | Active, At Risk, EOL, etc. |
| `predicted_obsolescence_year` | Integer | Predicted EOL year |
| `lifecycle_risk` | String | Risk level |
| `rohs_risk` | String | RoHS compliance risk |
| `multi_sourcing_risk` | String | Single-source risk |
| `price_trend` | String | rising, stable, falling |
| `leadtime_trend` | String | Lead time direction |
| `inventory_trend` | String | Market inventory trend |
| `geo_risk_grade` | String | Geographic risk grade |

### CUSTOMER_DATA
Customer BOM and inventory data.

| Field | Type | Description |
|-------|------|-------------|
| `bom_id` | String | Composite primary key |
| `com_id` | BigInteger | Composite primary key |
| `se_pn` | String | SE part number |
| `se_man` | String | SE manufacturer |
| `product_line` | String | Product line |
| `real_time_on_hand` | Integer | Real-time on-hand quantity |
| `safety_stock_threshold` | Integer | Safety stock threshold |
| `firm_build_plan` | Integer | Firm build plan quantity |
| `forecast_upside` | Float | Forecast upside |
| `bom_criticality` | String | BOM criticality level |
| `cost_of_carry` | Float | Cost of carry |
| `budget_utilization` | Float | Budget utilization |
| `internal_lead_time` | String | Internal lead time |

### UserInputSession
User session and preferences.

| Field | Type | Description |
|-------|------|-------------|
| `session_id` | String | Primary key |
| `question` | Text | Natural language question |
| `budget` | Float | Budget constraint |
| `risk_tolerance` | Float | 0.25=low, 0.5=medium, 0.75=high |
| `alt_supplier_ok` | Boolean | Accept alternatives? |
| `time_horizon_weeks` | Integer | Decision time horizon |

### Decision
Audit trail for all decisions.

| Field | Type | Description |
|-------|------|-------------|
| `decision_id` | Integer | Primary key |
| `session_id` | String | Link to UserInputSession |
| `part_number` | String | Part identifier |
| `recommendation` | String | Final recommendation |
| `confidence` | Float | Confidence level (0-1) |
| `rationale` | Text | LLM-generated explanation |
| `scores_json` | Text | JSON of risk scores |
| `user_context_json` | Text | JSON of user preferences |
| `scenarios_json` | Text | JSON of scenario results |

---

## Usage Examples

### Example 1: Single-Part Decision Flow

```python
import requests

BASE_URL = "http://localhost:8000"

# Step 1: Analyze the question
analyze_response = requests.post(f"{BASE_URL}/chat/analyze", json={
    "session_id": "session-001",
    "question": "Lead times for my critical microcontrollers are creeping up in Asia, inventory is 60%, and Q4 forecast increased 15%—should I buy $2M worth of stock now or wait?"
})
print(analyze_response.json())

# Step 2: Store input with clarifications
input_response = requests.post(f"{BASE_URL}/chat/input", json={
    "session_id": "session-001",
    "question": "Lead times for my critical microcontrollers are creeping up...",
    "budget_limit": 2000000,
    "risk_tolerance": "low",
    "alt_supplier_ok": True,
    "time_horizon_weeks": 12
})
print(input_response.json())

# Step 3: Get decision
decision_response = requests.get(f"{BASE_URL}/decision/12345/session-001")
print(decision_response.json())
```

### Example 2: Natural Language Question Parsing

The system extracts signals from questions like:
- `"$2M worth"` → `budget_limit: 2000000`
- `"inventory is 60%"` → `inventory_percent: 60`
- `"forecast increased 15%"` → `forecast_change: 15`
- `"in Asia"` → `region: "Asia"`
- `"critical"` → `risk_tolerance_hint: "low"`

---

## Development

### Running Tests
```bash
pytest tests/
```

### Code Style
- Follow PEP 8 guidelines
- Use type hints for all functions
- Document all public functions with docstrings

### Database Migrations
For production, use Alembic instead of `Base.metadata.create_all()`:
```bash
alembic init alembic
alembic revision --autogenerate -m "Initial migration"
alembic upgrade head
```

### Adding New Risk Factors
1. Add scoring function in `app/services/risk_engine.py`
2. Update `composite_risk()` weights
3. Add field to `PartSnapshot` or `CUSTOMER_DATA` model
4. Update `_build_part_data()` or `_build_inventory_data()` in decision_service

---

## License

Proprietary - Arrow Electronics, Inc.

---

## Support

For questions or issues, contact the Procurement Brain development team.
