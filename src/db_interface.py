import os
import re
import sqlite3
from typing import List, Dict, Any

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|GRANT|REVOKE|EXEC|EXECUTE)\b",
    re.IGNORECASE,
)

def validate_read_only_sql(query: str) -> str:
    cleaned = query.strip().rstrip(";").strip()
    if not cleaned:
        raise ValueError("SECURITY BLOCK: Empty SQL query rejected.")
    if ";" in cleaned:
        raise ValueError("SECURITY BLOCK: Stacked/multi-statement SQL queries are forbidden.")
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        raise ValueError(f"SECURITY BLOCK: Only SELECT queries are permitted. Rejected: {cleaned[:60]}")
    match = FORBIDDEN_SQL_PATTERN.search(cleaned)
    if match:
        raise ValueError(f"SECURITY BLOCK: Forbidden write/DDL keyword '{match.group(1).upper()}' detected.")
    return cleaned

def _get_sqlite_fallback_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE users (
            user_id TEXT PRIMARY KEY, full_name TEXT, email TEXT,
            department TEXT, account_status TEXT, mfa_enrolled INTEGER
        );
        CREATE TABLE assets (
            asset_tag TEXT PRIMARY KEY, user_id TEXT, device_model TEXT,
            os_version TEXT, warranty_expiry TEXT
        );
        CREATE TABLE tickets (
            ticket_id TEXT PRIMARY KEY, user_id TEXT, category TEXT,
            subject TEXT, status TEXT, priority TEXT
        );
        INSERT INTO users VALUES
        ('USR-1001', 'Alice Tan', 'alice.tan@corp.example.com', 'Finance', 'LOCKED', 1),
        ('USR-1002', 'Marcus Lee', 'marcus.lee@corp.example.com', 'Engineering', 'ACTIVE', 1),
        ('USR-1003', 'Priya Nair', 'priya.nair@corp.example.com', 'HR', 'ACTIVE', 0);
        INSERT INTO assets VALUES
        ('AST-501', 'USR-1001', 'ThinkPad X1 Carbon Gen 11', 'Windows 11 Pro 23H2', '2026-11-30'),
        ('AST-502', 'USR-1002', 'MacBook Pro 14 M3', 'macOS Sonoma 14.5', '2027-03-15'),
        ('AST-503', 'USR-1003', 'Dell Latitude 7440', 'Windows 11 Pro 23H2', '2025-08-20');
        INSERT INTO tickets VALUES
        ('TKT-9001', 'USR-1001', 'Identity & Access', 'VPN Error 789 & AD Account Locked after password rotation', 'OPEN', 'HIGH'),
        ('TKT-9002', 'USR-1002', 'Hardware', 'Docker Desktop WSL2 high memory consumption on laptop', 'IN_PROGRESS', 'MEDIUM'),
        ('TKT-9003', 'USR-1003', 'Security', 'MFA token re-enrollment required on new phone', 'OPEN', 'HIGH');
        """
    )
    conn.commit()
    return conn

def execute_safe_select(query: str) -> List[Dict[str, Any]]:
    safe_sql = validate_read_only_sql(query)
    try:
        import mysql.connector
        conn = mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "localhost"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
            user=os.getenv("MYSQL_USER", "support_ro"),
            password=os.getenv("MYSQL_PASSWORD", "support_ro_pass"),
            database=os.getenv("MYSQL_DATABASE", "it_support_db"),
            connection_timeout=2,
        )
        cursor = conn.cursor(dictionary=True)
        cursor.execute(safe_sql)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return rows
    except Exception:
        conn = _get_sqlite_fallback_connection()
        cursor = conn.cursor()
        cursor.execute(safe_sql)
        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return rows
