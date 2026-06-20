import os
import sqlite3
import json
from mcp.server.fastmcp import FastMCP

# Create the MCP server named "IPO Database Server"
mcp = FastMCP("IPO Database Server")

# Calculate the path to the database
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "ipo_data.db")

def get_connection():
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
    
    Args:
        sql_query: The SQL query starting with SELECT.
    """
    clean_query = sql_query.strip().lower()
    # Simple precaution to verify it starts with select or with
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
