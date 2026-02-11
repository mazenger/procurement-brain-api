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

Analyze user input to extract signals and identify missing information. Returns clarifying questions that should be asked before making a decision.

#### Request

**Body Parameters:** Same as `/chat/input`

**Example Request:**
```json
{
  "session_id": "sess-2024-002",
  "question": "Should I buy $2M worth of microcontrollers? Inventory is at 60% and lead times are increasing in Asia."
}
```

#### Response

**Success (200 OK):**
```json
{
  "session_id": "sess-2024-002",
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
    "part_category": "microcontroller"
  }
}
```

**Response Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `session_id` | string | Echo of the session ID |
| `has_missing_info` | boolean | True if clarifying questions are needed |
| `missing_fields` | array | List of missing fields with questions |
| `extracted_data` | object | Data extracted from the natural language question |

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

Compute a procurement decision. Provide at least one of `part_number` or `product_line`.

- **part_number** → single-part analysis via SE_PARTS
- **product_line** → analyses ALL parts in that product line from CUSTOMER_DATA
- **Both provided** → `part_number` takes priority; falls back to `product_line` if not found in SE_PARTS

#### Request

**Headers:**
```
Content-Type: application/json
```

**Body Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `session_id` | string | Yes | The user session ID (must exist in USER_INPUT_SESSIONS) |
| `part_number` | string | No* | The part identifier (com_id from SE_PARTS) |
| `product_line` | string | No* | Product line to evaluate from CUSTOMER_DATA |

\* At least one of `part_number` or `product_line` must be provided.

**Example — Single part:**
```json
{
  "session_id": "sess-2024-001",
  "part_number": "12345678"
}
```

**Example — Product line:**
```json
{
  "session_id": "sess-2024-001",
  "product_line": "microcontrollers"
}
```

**Example — Both (part_number takes priority):**
```json
{
  "session_id": "sess-2024-001",
  "part_number": "12345678",
  "product_line": "microcontrollers"
}
```

#### Response

**Success (200 OK):**
```json
{
  "recommendation": "BUY — Replenish inventory across the microcontrollers product line to mitigate rising lead-time risk",
  "confidence": 0.78,
  "rationale": "### Recommendation Summary\n\nAfter analysing all 5 parts in the **microcontrollers** product line...\n\n| Part | Lifecycle | Inventory | Lead-time Trend | BOM Criticality |\n|------|-----------|-----------|-----------------|-----------------|\n| 12345 | Active | 120 / 200 | Rising | High |\n| 12346 | At Risk | 45 / 100 | Rising | Medium |\n...\n\n### Key Risk Factors\n- 3 of 5 parts have on-hand below safety stock\n- Lead-time trends are rising across the board\n\n### Next Steps\n1. Initiate purchase orders for the 3 critical parts\n2. Confirm lead times with suppliers\n3. Re-evaluate in 4 weeks",
  "user_context_applied": {
    "budget_limit": 2000000,
    "risk_tolerance": "low",
    "alt_supplier_ok": true,
    "time_horizon_weeks": 12
  }
}
```

**Response Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `recommendation` | string | LLM-generated recommendation (BUY/WAIT/RE-SOURCE with context) |
| `confidence` | float | Confidence level (0.0 to 1.0) |
| `rationale` | string | LLM-generated markdown explanation with risk factors, analysis, and next steps |
| `user_context_applied` | object | User preferences that influenced the decision |

**Decision Flow:**

All part, inventory, and user-context data is passed directly to the LLM, which evaluates lifecycle risk, lead-time trends, inventory health, forecast outlook, and BOM criticality to determine the best action.

**Error Responses:**

| Status | Description |
|--------|-------------|
| 422 | Validation error — neither `part_number` nor `product_line` provided |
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
