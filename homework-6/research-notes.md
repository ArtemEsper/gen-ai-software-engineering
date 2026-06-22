# Context7 Research Notes

These notes document the two Context7 MCP queries made during Agent 2 (code
generation) to look up library documentation for the Python stack used in this
project.

---

## Research Query 1 — Python Decimal Module

### Search Query

`Python decimal module monetary arithmetic ROUND_HALF_UP`

### Context7 Library ID

`/python/cpython`

### Key Findings

The `decimal` module provides exact decimal floating-point arithmetic, avoiding
the representation errors inherent in binary floats:

```python
# Binary float problem:
round(.70 * 1.05, 2)                            # → 0.73  (wrong!)

# Decimal fix:
round(Decimal('0.70') * Decimal('1.05'), 2)     # → Decimal('0.74')  (correct)
```

The `Context` object controls precision and rounding globally:

```python
from decimal import Decimal, getcontext, ROUND_HALF_EVEN, InvalidOperation

getcontext().prec = 28               # default precision
getcontext().rounding = ROUND_HALF_EVEN

# Available rounding modes:
# ROUND_UP, ROUND_DOWN, ROUND_HALF_UP, ROUND_HALF_EVEN,
# ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_DOWN, ROUND_05UP
```

Default traps (raised as exceptions): `Overflow`, `DivisionByZero`,
`InvalidOperation`. The `InvalidOperation` trap fires on unparseable values
such as `"NaN"` or `"not-a-number"`.

### Applied Insight

All three agent modules parse amounts with `Decimal(str(amount))` rather than
`float(amount)`. Amount comparisons (e.g. `amount > Decimal("10000")`) are
performed entirely in Decimal arithmetic. The validator catches
`InvalidOperation` to reject malformed or NaN amounts cleanly.

---

## Research Query 2 — FastMCP Resources and Tools

### Search Query

`FastMCP Python MCP server tools resources`

### Context7 Library ID

`/prefecthq/fastmcp`

### Key Findings

**`@mcp.tool`** — no URI required; schema is auto-generated from Python type
annotations; docstring becomes the tool description:

```python
@mcp.tool
def analyze_text(text: str, max_tokens: int = 100) -> dict:
    """Analyze the provided text."""
    ...

# With explicit metadata:
@mcp.tool(
    name="find_products",
    description="Search the product catalog.",
    tags={"catalog", "search"},
)
def search_products_impl(query: str, category: str | None = None) -> list[dict]:
    ...
```

**`@mcp.resource`** — URI is required; no input parameters; returns string or
JSON:

```python
@mcp.resource("resource://greeting")
def get_greeting() -> str:
    """Provides a simple greeting."""
    return "Hello from FastMCP!"

# With explicit metadata:
@mcp.resource(
    uri="data://app-status",
    name="ApplicationStatus",
    mime_type="application/json",
)
def get_application_status() -> str:
    return json.dumps({"status": "ok"})
```

Key difference: `@mcp.tool` is called by the LLM on demand with typed
parameters; `@mcp.resource` exposes read-only data at a fixed URI with no
input parameters.

### Applied Insight

`mcp/server.py` uses `FastMCP("pipeline-status")` with two `@mcp.tool()`
decorators (`get_transaction_status`, `list_pipeline_results`) and one
`@mcp.resource("pipeline://summary")` for a human-readable text summary.
Return types are plain Python dicts and strings — FastMCP serialises them
automatically without a custom `ToolResult` wrapper.
