# =============================================================================
# MCP Server — Model Context Protocol Database Gateway
# =============================================================================
#
# PURPOSE:
#   This MCP server decouples the LLM from direct database access. Instead of
#   embedding SQL knowledge in the agent's prompt (which risks injection and
#   hallucination), the agent calls structured MCP tools with typed parameters.
#
# SECURITY MODEL:
#   1. READ-ONLY CONNECTION: SQLite is opened with `?mode=ro` URI parameter,
#      which makes the connection physically read-only at the driver level.
#      Even if a malicious query bypasses the text filter, the DB driver will
#      reject writes.
#   2. PARAMETERIZED QUERIES: `get_ipo_details` uses parameterized SQL (`?`)
#      to prevent SQL injection — the ticker value is never interpolated into
#      the query string.
#   3. SELECT-ONLY FILTER: `query_db` performs a prefix check to reject
#      non-SELECT statements as a defense-in-depth measure.
#
# PROTOCOL:
#   Built with FastMCP, which implements the Model Context Protocol standard.
#   The agent discovers available tools via MCP's tool listing endpoint and
#   calls them with structured JSON arguments — no free-text SQL in prompts.
# =============================================================================

import os
import sqlite3
import json
from mcp.server.fastmcp import FastMCP

# Create the MCP server named "IPO Database Server"
mcp = FastMCP("IPO Database Server")

# Resolve the database path relative to this script's location.
# This ensures the server works regardless of the working directory.
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "ipo_data.db")

def get_connection():
    """Open a READ-ONLY connection to the IPO database.
    
    Uses SQLite URI mode with ?mode=ro to enforce read-only access at the
    driver level. This is a defense-in-depth measure — even if the query
    filter in query_db is bypassed, the connection itself cannot write.
    """
    db_abs_path = os.path.abspath(DB_PATH).replace("\\", "/")
    db_uri = f"file:{db_abs_path}?mode=ro"
    return sqlite3.connect(db_uri, uri=True)

@mcp.tool()
def get_ipo_details(ticker: str) -> str:
    """
    Fetch complete details of an IPO by its ticker symbol (e.g., SWIGGY, HYUNDAI, NYKAA, HONASA).
    
    Args:
        ticker: The uppercase ticker symbol of the company.
    """
    try:
        conn = get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT ticker, company_name, retail_quota_percentage, total_retail_shares, lot_size, subscription_multiple FROM ipos WHERE UPPER(ticker) = ?",
            (ticker.strip().upper(),)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row is None:
            return json.dumps({"status": "error", "message": f"IPO ticker '{ticker}' not found."})
            
        return json.dumps({"status": "success", "data": dict(row)}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})

@mcp.tool()
def query_db(sql_query: str) -> str:
    """
    Execute an arbitrary read-only SQL SELECT query on the IPO database.
    
    This tool provides flexible query access for the agent when the structured
    get_ipo_details tool doesn't cover the needed query pattern. Security is
    enforced at two levels: (1) prefix check rejects non-SELECT statements,
    (2) the underlying connection is opened in read-only mode.
    
    Args:
        sql_query: The SQL query starting with SELECT.
    """
    clean_query = sql_query.strip().lower()
    # Defense-in-depth: reject anything that doesn't start with SELECT/WITH.
    # The read-only connection (mode=ro) provides the real safety net.
    if not (clean_query.startswith("select") or clean_query.startswith("with")):
        return json.dumps({"status": "error", "message": "Only SELECT queries are allowed."})
        
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(sql_query)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        conn.close()
        
        results = [dict(zip(columns, row)) for row in rows]
        return json.dumps({"status": "success", "data": results}, indent=2)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})

if __name__ == "__main__":
    mcp.run()
