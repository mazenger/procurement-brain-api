# Procurement Brain - API Reference

Complete API documentation for the Procurement Brain decision intelligence platform.

---

## Base Information

- **Base URL**: `http://localhost:8000`
- **Content-Type**: `application/json`
- **Authentication**: None (add authentication middleware for production)

---

## Endpoints Overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat/input` | Store user input and context |
| POST | `/chat/analyze` | Analyze input and get clarifying questions |
| POST | `/decision/` | Get procurement decision |

---

## Chat Endpoints

### POST `/chat/input`

Store the incoming chat input as a UserInputSession. This endpoint accepts natural language questions along with optional user context parameters.

#### Request

**Headers:**
```
Content-Type: application/json
```

**Body Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session_id` | string | Yes | Unique identifier for the user session |
| `question` | string | Yes | Natural language procurement question |
| `part_number` | string | No | Part number / MPN to evaluate |
| `product_line` | string | No | Product line or product family |
| `budget_limit` | float | No | Maximum budget in dollars |
| `risk_tolerance` | enum | No | User risk tolerance: `low`, `medium`, `high` |
| `alt_supplier_ok` | boolean | No | Whether alternative suppliers are acceptable |
| `time_horizon_weeks` | integer | No | Time horizon for the decision in weeks |
| `additional_notes` | string | No | Any additional context from user |

**Example Request:**
```json
{
  "session_id": "sess-2024-001",
  "question": "Lead times for my critical microcontrollers are creeping up in Asia, inventory is 60%, and Q4 forecast increased 15%—should I buy $2M worth of stock now or wait?",
}
```

#### Response

**Success (201 Created):**
```json
{
  "session_id": "sess-2024-001",
  "status": "stored",
  "part_number": null,
  "product_line": "microcontrollers",
  "budget": 2000000,
  "risk_tolerance": 0.25,
  "alt_supplier_ok": true,
  "time_horizon_weeks": 12
}
```

**Notes:**
- `risk_tolerance` is converted to a float: `low`=0.25, `medium`=0.5, `high`=0.75
- If session_id already exists, the record is updated with new values

---

### POST `/chat/analyze`

Analyze a previously stored session. Reads the question and context from the session created by `/chat/input`, extracts signals via the LLM, identifies missing information, **persists extracted data** (e.g. `part_number`, `product_line`) back into the session, and returns clarifying questions.

#### Request

**Body Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session_id` | string | Yes | Session ID from a prior `/chat/input` call |

**Example Request:**
```json
{
  "session_id": "sess-2024-001"
}
```

#### Response

**Success (200 OK):**
```json
{
  "session_id": "sess-2024-001",
  "has_missing_info": true,
  "missing_fields": [
    {
      "field_name": "risk_tolerance",
      "question": "What is your risk tolerance? (Low / Medium / High)",
      "required": true
    },
    {
      "field_name": "alt_supplier_ok",
      "question": "Are alternative suppliers acceptable for this part?",
      "required": false
    },
    {
      "field_name": "time_horizon_weeks",
      "question": "What is your time horizon? (Immediate / Short-term / Long-term)",
      "required": false
    }
  ],
  "extracted_data": {
    "budget_limit": 2000000,
    "inventory_percent": 60,
    "lead_time_concern": true,
    "region": "Asia",
    "part_category": "microcontroller",
    "product_line": "microcontrollers"
  }
}
```

**Error (404 Not Found):**
```json
{
  "detail": "Session 'sess-missing' not found. Call /chat/input first."
}
```

**Response Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `session_id` | string | Echo of the session ID |
| `has_missing_info` | boolean | True if clarifying questions are needed |
| `missing_fields` | array | List of missing fields with questions |
| `extracted_data` | object | Data extracted from the natural language question |

**Side-effects:** Extracted `part_number`, `product_line`, `budget_limit`, `risk_tolerance`, `alt_supplier_ok`, and `time_horizon_weeks` are persisted back into the `USER_INPUT_SESSIONS` row so the `/decision/` endpoint can read them automatically.

**Extracted Data Fields:**

The system uses LLM-based extraction (with regex fallback) to identify:
- `part_number` - Part number or MPN mentioned
- `product_line` - Product line or product family
- `budget_limit` - Dollar amounts (e.g., "$2M", "$500k")
- `inventory_percent` - Inventory levels (e.g., "inventory is 60%")
- `forecast_change` - Forecast changes (e.g., "forecast increased 15%")
- `lead_time_concern` - Lead time issues mentioned
- `time_horizon` - Time urgency keywords
- `risk_tolerance` - Risk-related keywords
- `alt_supplier_ok` - Whether alternative suppliers are acceptable
- `part_category` - Part type mentioned
- `region` - Geographic region mentioned

---

## Decision Endpoint

### POST `/decision/`

Compute procurement decisions. Reads `part_number` / `product_line` from the session (set by `/chat/analyze`). You can also pass them explicitly as overrides.

- **part_number** → single-part decision (returns 1 result)
- **product_line** → one decision **per part** in that product line
- **Both provided** → `part_number` takes priority; falls back to `product_line` if not found in SE_PARTS
- **Neither provided** → values are read from the session automatically

#### Request

**Headers:**
```
Content-Type: application/json
```

**Body Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session_id` | string | Yes | Session ID (part_number/product_line read from session if not overridden) |
| `part_number` | string | No | Optional override: part identifier (com_id from SE_PARTS) |
| `product_line` | string | No | Optional override: product line to evaluate from CUSTOMER_DATA |

**Example — Session only (reads part_number/product_line from /chat/analyze):**
```json
{
  "session_id": "sess-2024-001"
}
```

**Example — Explicit single part override:**
```json
{
  "session_id": "sess-2024-001",
  "part_number": "12345678"
}
```

**Example — Explicit product line override:**
```json
{
  "session_id": "sess-2024-001",
  "product_line": "microcontrollers"
}
```

#### Response

**Success (200 OK) — Single part:**
```json
{
  "session_id": "sess-2024-001",
  "total_parts": 1,
  "decisions": [
    {
      "part_number": "12345678",
      "recommendation": "BUY — Replenish inventory to mitigate rising lead-time risk",
      "confidence": 0.82,
      "rationale": "### Recommendation Summary\n\nPart 12345678 shows rising lead times...",
      "actionable_advice": [
        {
          "action": "BUY",
          "title": "Immediate Buy ($250k)",
          "detail": "Purchase 5,000 units at $50/unit from primary supplier within 2 weeks..."
        },
        {
          "action": "WAIT",
          "title": "Wait 14 days",
          "detail": "Monitor lead-time trends for 2 weeks. If lead times stabilize..."
        },
        {
          "action": "RE-SOURCE",
          "title": "Re-source: Alt supplier available",
          "detail": "Qualified alt supplier can deliver 3,000 units at $52/unit in 10 days..."
        }
      ],
      "user_context_applied": {
        "budget_limit": 2000000,
        "risk_tolerance": "low",
        "alt_supplier_ok": true,
        "time_horizon_weeks": 12
      }
    }
  ]
}
```

**Success (200 OK) — Product line (multiple parts):**
```json
{
  "session_id": "sess-2024-001",
  "total_parts": 3,
  "decisions": [
    {
      "part_number": "STM32F407VGT6",
      "recommendation": "BUY — secure supply before lead-time extends further",
      "confidence": 0.82,
      "rationale": "...",
      "actionable_advice": [...],
      "user_context_applied": {...}
    },
    {
      "part_number": "STM32F103C8T6",
      "recommendation": "WAIT — pricing expected to drop",
      "confidence": 0.71,
      "rationale": "...",
      "actionable_advice": [...],
      "user_context_applied": {...}
    },
    {
      "part_number": "STM32L476RGT6",
      "recommendation": "RE-SOURCE — alternative available at lower cost",
      "confidence": 0.65,
      "rationale": "...",
      "actionable_advice": [...],
      "user_context_applied": {...}
    }
  ]
}
```

**Response Fields (outer):**

| Field | Type | Description |
|-------|------|-------------|
| `session_id` | string | Echo of the session ID |
| `total_parts` | integer | Number of parts analysed |
| `decisions` | array | List of per-part decision objects |

**Response Fields (per decision):**

| Field | Type | Description |
|-------|------|-------------|
| `part_number` | string | Part number / identifier this decision applies to |
| `recommendation` | string | LLM-generated recommendation (BUY/WAIT/RE-SOURCE with context) |
| `confidence` | float | Confidence level (0.0 to 1.0) |
| `rationale` | string | LLM-generated markdown explanation with risk factors and next steps |
| `actionable_advice` | array | Detailed advice for all 3 actions (BUY, WAIT, RE-SOURCE) |
| `user_context_applied` | object | User preferences that influenced the decision |

**Actionable Advice Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `action` | string | One of: BUY, WAIT, RE-SOURCE |
| `title` | string | Short title with key figure, e.g. "Immediate Buy ($800k)" |
| `detail` | string | Specific advice with dollar amounts, quantities, timelines |

**Decision Flow:**

For each part, part data (SE_PARTS), inventory data (CUSTOMER_DATA), and user context are passed directly to the LLM, which evaluates lifecycle risk, lead-time trends, inventory health, forecast outlook, and BOM criticality to determine the best action. Each part gets its own LLM call and its own row in the DECISIONS table.

**Error Responses:**

| Status | Description |
|--------|-------------|
| 500 | Internal server error (e.g., database connection issue, LLM failure) |

---

## Error Handling

All endpoints return errors in the following format:

```json
{
  "detail": "Error message describing what went wrong"
}
```

**Common HTTP Status Codes:**

| Code | Description |
|------|-------------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request - Invalid input |
| 404 | Not Found - Resource doesn't exist |
| 500 | Internal Server Error |

---

## Rate Limiting

No rate limiting is currently implemented. For production deployment, consider adding rate limiting middleware.

---

## CORS

CORS is configured to allow all origins (`*`). For production, restrict to specific domains:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-domain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## OpenAPI Documentation

FastAPI automatically generates OpenAPI documentation:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI JSON**: `http://localhost:8000/openapi.json`
