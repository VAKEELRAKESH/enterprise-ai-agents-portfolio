import sqlite3
import os

def init_db():
    db_path = os.path.join(os.path.dirname(__file__), "..", "ipo_data.db")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create the table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ipos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticker TEXT UNIQUE NOT NULL,
        company_name TEXT NOT NULL,
        retail_quota_percentage REAL NOT NULL,
        total_retail_shares INTEGER NOT NULL,
        lot_size INTEGER NOT NULL,
        subscription_multiple REAL NOT NULL
    );
    """)
    
    # Mock data to insert
    mock_ipos = [
        ("SWIGGY", "Swiggy Limited", 10.0, 22000000, 38, 3.4),
        ("HYUNDAI", "Hyundai Motor India Limited", 35.0, 14000000, 7, 0.8),
        ("NYKAA", "FSN E-Commerce Ventures (Nykaa)", 10.0, 5600000, 12, 12.2),
        ("HONASA", "Honasa Consumer Limited (Mamaearth)", 10.0, 2400000, 46, 1.9)
    ]
    
    for ticker, name, quota, shares, lot_size, sub_mult in mock_ipos:
        cursor.execute("""
        INSERT OR REPLACE INTO ipos (ticker, company_name, retail_quota_percentage, total_retail_shares, lot_size, subscription_multiple)
        VALUES (?, ?, ?, ?, ?, ?);
        """, (ticker, name, quota, shares, lot_size, sub_mult))
        
    conn.commit()
    conn.close()
    print("Database initialized successfully.")

if __name__ == "__main__":
    init_db()
