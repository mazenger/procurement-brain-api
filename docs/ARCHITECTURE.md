# Procurement Brain - Architecture Documentation

Technical architecture and design documentation for the Procurement Brain decision intelligence platform.

---

## System Overview

Procurement Brain is a FastAPI-based backend service that provides AI-powered procurement decision recommendations. The system integrates market intelligence data with internal operational data and user preferences to generate actionable buy/wait/re-source recommendations.

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              CLIENT LAYER                                │
│                    (Web UI / API Consumers / Chat Interface)             │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                              API LAYER                                   │
│                         FastAPI Application                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────────┐  │
│  │ /chat/input │  │/chat/analyze│  │ /decision/{part}/{session}      │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           SERVICE LAYER                                  │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────┐   │
│  │ Input Capture    │  │ Decision Engine  │  │ Chat Service         │   │
│  │ Service (LLM)    │  │ (LLM-powered)   │  │                      │   │
│  └──────────────────┘  └──────────────────┘  └──────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                            DATA LAYER                                    │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────┐   │
│  │ Oracle Database  │  │ SQLAlchemy ORM   │  │ OpenAI Client        │   │
│  │ (SE_PARTS, etc.) │  │                  │  │ (LLM API)            │   │
│  └──────────────────┘  └──────────────────┘  └──────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Component Details

### 1. API Layer (`app/api/`)

The API layer handles HTTP requests and responses using FastAPI.

#### `chat.py`
- **POST /chat/input**: Stores user questions and context
- **POST /chat/analyze**: Analyzes input and returns clarifying questions

#### `decision.py`
- **GET /decision/{part_number}/{session_id}**: Computes and returns procurement decision

### 2. Service Layer (`app/services/`)

#### Input Capture Service (`input_capture_service.py`)
Responsible for parsing natural language questions and extracting structured data using the LLM.

**Key Functions:**
- `extract_signals_from_question()`: Uses the LLM to extract:
  - Part number / product line
  - Budget amounts ($2M, $500k)
  - Inventory percentages
  - Forecast changes
  - Time horizon keywords
  - Risk tolerance hints
  - Part categories
  - Geographic regions
  - Falls back to regex-based extraction if the LLM is unavailable

- `identify_missing_fields()`: Determines which required fields are missing (part_number is required)

- `process_input_capture()`: Main entry point combining extraction and missing field identification

#### Decision Service (`decision_service.py`)
Orchestrates the decision-making process.

**Flow:**
1. Load part data from `SE_PARTS`
2. Load inventory data from `CUSTOMER_DATA`
3. Load user session from `USER_INPUT_SESSIONS`
4. Pass all raw data directly to the LLM
5. LLM analyses risk, scenarios, and user context to decide the action
6. Store decision with full audit trail
7. Return decision response

#### LLM Reasoning Layer (`llm_reasoning.py`)
The core decision engine. Receives raw data and returns a structured procurement action.

**Features:**
- Builds a comprehensive prompt with part data, inventory data, and user context
- LLM evaluates lifecycle risk, lead-time trends, inventory health, forecast outlook, and BOM criticality
- Returns a structured JSON decision: `action` (BUY/WAIT/RE-SOURCE), `confidence`, `recommendation`, `rationale`
- Falls back to rule-based decision on failure
- Supports follow-up question answering

### 3. Data Layer

#### Database Models (`app/models/models.py`)

```
┌─────────────────────┐     ┌─────────────────────┐
│    SE_PARTS         │     │   CUSTOMER_DATA     │
│  (PartSnapshot)     │     │  (schema: A156475)  │
├─────────────────────┤     ├─────────────────────┤
│ com_id (PK)         │     │ bom_id (PK)         │
│ lifecycle_status    │     │ com_id (PK)         │
│ lifecycle_risk      │     │ se_pn               │
│ predicted_obs_year  │     │ se_man              │
│ rohs_risk           │     │ product_line        │
│ multi_sourcing_risk │     │ real_time_on_hand   │
│ price_trend         │     │ safety_stock_thresh │
│ leadtime_trend      │     │ firm_build_plan     │
│ inventory_trend     │     │ forecast_upside     │
│ geo_risk_grade      │     │ bom_criticality     │
└─────────────────────┘     │ cost_of_carry       │
                            │ budget_utilization  │
                            │ internal_lead_time  │
                            └─────────────────────┘

┌─────────────────────┐     ┌─────────────────────┐
│ USER_INPUT_SESSIONS │     │     DECISIONS       │
├─────────────────────┤     ├─────────────────────┤
│ session_id (PK)     │◄────│ session_id (FK)     │
│ question            │     │ decision_id (PK)    │
│ budget              │     │ part_number         │
│ risk_tolerance      │     │ recommendation      │
│ alt_supplier_ok     │     │ confidence          │
│ time_horizon_weeks  │     │ rationale           │
│ created_at          │     │ scores_json         │
└─────────────────────┘     │ user_context_json   │
                            │ scenarios_json      │
                            │ created_at          │
                            └─────────────────────┘
```

#### External Integrations

**Oracle Database:**
- Connection via SQLAlchemy + cx_Oracle
- Supports EZCONNECT
- Falls back to SQLite for local development

**OpenAI-Compatible LLM:**
- Configured in `app/config.py`
- Used for natural language generation
- Template fallback on failure

---

## Data Flow

### Decision Request Flow

```
1. User Question
   "Should I buy $2M of microcontrollers? Inventory is 60%..."
                    │
                    ▼
2. Input Capture Stage
   ┌─────────────────────────────────────┐
   │ Extract: budget=$2M, inventory=60%  │
   │ Missing: risk_tolerance, time_horizon│
   └─────────────────────────────────────┘
                    │
                    ▼
3. User Provides Missing Info
   risk_tolerance=low, time_horizon=12 weeks
                    │
                    ▼
4. Store Session
   ┌─────────────────────────────────────┐
   │ USER_INPUT_SESSIONS                 │
   │ session_id, question, budget, etc.  │
   └─────────────────────────────────────┘
                    │
                    ▼
5. Decision Request
   GET /decision/{part_number}/{session_id}
                    │
                    ▼
6. Load Data
   ┌─────────────────────────────────────┐
   │ SE_PARTS: lifecycle, trends, risks  │
   │ CUSTOMER_DATA: on-hand, BOM data    │
   │ USER_INPUT_SESSIONS: preferences    │
   └─────────────────────────────────────┘
                    │
                    ▼
7. LLM Decision
   ┌─────────────────────────────────────┐
   │ All raw data sent to the LLM       │
   │ LLM evaluates risk factors,        │
   │ scenarios, and user preferences    │
   │ Returns: action, confidence,       │
   │          recommendation, rationale │
   └─────────────────────────────────────┘
                    │
                    ▼
8. Store & Return Decision
    ┌─────────────────────────────────────┐
    │ DECISIONS table (audit trail)       │
    │ Return JSON response to client      │
    └─────────────────────────────────────┘
```

---

## Security Considerations

### Current State
- No authentication (development mode)
- CORS allows all origins
- API keys loaded from `.env` file via `python-dotenv`

### Production Recommendations
1. Add JWT or OAuth2 authentication
2. Restrict CORS to specific domains
3. Move `.env` to a secrets manager for production
4. Add rate limiting
5. Enable HTTPS
6. Implement role-based access control
7. Add request logging and monitoring

---

## Scalability

### Current Limitations
- Single-instance deployment
- Synchronous LLM calls
- No caching

### Scaling Strategies
1. **Horizontal Scaling**: Deploy multiple instances behind load balancer
2. **Async Processing**: Use background tasks for LLM calls
3. **Caching**: Redis cache for frequently accessed parts
4. **Database**: Connection pooling, read replicas
5. **LLM**: Batch requests, response caching

---

## Monitoring & Observability

### Recommended Additions
1. **Logging**: Structured logging with correlation IDs
2. **Metrics**: Prometheus metrics for request latency, error rates
3. **Tracing**: OpenTelemetry for distributed tracing
4. **Alerting**: PagerDuty/Slack integration for critical errors

---

## Testing Strategy

### Unit Tests
- Signal extraction from questions
- LLM decision parsing and fallback logic

### Integration Tests
- API endpoint responses
- Database operations
- LLM integration (with mocks)

### End-to-End Tests
- Full decision flow
- Error handling paths

---

## Deployment

### Development
```bash
uvicorn app.main:app --reload --port 8000
```

### Production
```bash
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Docker (Recommended)
```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Future Enhancements

### Phase 2 - Portfolio Intelligence
- Budget optimization across multiple parts
- Cross-part risk correlation
- Multi-part user preferences

### Phase 3 - Autonomous Actions
- Auto-recommend purchase orders
- Supplier negotiation hints
- Full interactive personalization
