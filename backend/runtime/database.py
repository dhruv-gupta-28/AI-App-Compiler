import os
import sqlite3
import datetime
from typing import Dict, Any, List

DB_PATH = os.path.join(os.path.dirname(__file__), "app.db")


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database(db_schema: Dict[str, Any]):
    """
    Dynamically creates tables in SQLite based on the db_schema,
    and seeds mock data for instant preview.
    """
    # 1. Drop existing database/tables
    if os.path.exists(DB_PATH):
        try:
            os.remove(DB_PATH)
        except PermissionError:
            # Database might be locked, let's connect and drop tables
            conn = get_db_connection()
            cursor = conn.cursor()
            # Disable foreign keys temporarily to drop tables
            cursor.execute("PRAGMA foreign_keys = OFF")
            rows = cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            for r in rows:
                if not r[0].startswith("sqlite_"):
                    cursor.execute(f"DROP TABLE IF EXISTS {r[0]}")
            conn.commit()
            conn.close()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = OFF")

    # 2. Build and run CREATE TABLE statements
    tables = db_schema.get("tables", [])
    created_tables = []

    for table in tables:
        table_name = table["name"]
        columns = table.get("columns", [])

        col_defs = []
        fk_defs = []

        for col in columns:
            name = col["name"]
            c_type = col["type"].upper()

            # Map types
            if c_type in ["TEXT", "VARCHAR", "STRING"]:
                sql_type = "TEXT"
            elif c_type in ["INTEGER", "INT"]:
                sql_type = "INTEGER"
            elif c_type in ["REAL", "FLOAT", "DOUBLE"]:
                sql_type = "REAL"
            elif c_type in ["BOOLEAN", "BOOL"]:
                sql_type = "INTEGER"  # SQLite stores boolean as integer
            elif c_type in ["DATETIME", "TIMESTAMP"]:
                sql_type = "TEXT"
            else:
                sql_type = "TEXT"

            col_str = f"{name} {sql_type}"

            if col.get("is_primary_key", False):
                col_str += " PRIMARY KEY"
                # If key is INTEGER, let's enable AUTOINCREMENT
                if sql_type == "INTEGER":
                    col_str += " AUTOINCREMENT"

            if col.get("is_unique", False) and not col.get("is_primary_key", False):
                col_str += " UNIQUE"

            if not col.get("is_nullable", True) and not col.get("is_primary_key", False):
                col_str += " NOT NULL"

            col_defs.append(col_str)

            if col.get("is_foreign_key", False) and col.get("references_table"):
                ref_table = col["references_table"]
                fk_defs.append(f"FOREIGN KEY ({name}) REFERENCES {ref_table} (id) ON DELETE SET NULL")

        # Combine
        all_defs = col_defs + fk_defs
        sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join(all_defs)})"
        cursor.execute(sql)
        created_tables.append(table_name)

    conn.commit()

    # 3. Seed dynamic Mock Data
    seed_mock_data(conn, tables)

    conn.close()
    print(f"[Runtime DB] Dynamic database initialized with tables: {created_tables}")


def map_seed_value(val: Any, col_type: str) -> Any:
    if not isinstance(val, str):
        return val
    col_type_upper = col_type.upper()
    if "INTEGER" in col_type_upper or "INT" in col_type_upper:
        if val == "role-admin": return 1
        if val == "role-user": return 2
        if val == "role-manager": return 3
        if val.startswith("usr-"):
            try: return int(val.split("-")[1])
            except: pass
        if val.startswith("rec-"):
            try: return int(val.split("-")[1])
            except: pass
        if val.startswith("ref-"):
            try: return int(val.split("-")[1])
            except: pass
        # Fallback to extraction of any digits
        digits = "".join([c for c in val if c.isdigit()])
        if digits:
            try: return int(digits)
            except: pass
        return 1
    return val


def seed_mock_data(conn, tables: List[Dict[str, Any]]):
    cursor = conn.cursor()

    # Define standard seed rows for typical schemas (User, Role, and custom entities)
    role_ids = ["role-admin", "role-user", "role-manager"]
    user_ids = ["usr-1", "usr-2", "usr-3"]

    # Check if Role or User tables are present, and seed them
    role_table = next((t for t in tables if t["name"].lower() == "role"), None)
    user_table = next((t for t in tables if t["name"].lower() == "user"), None)

    if role_table:
        roles_to_seed = [
            {"id": "role-admin", "name": "Admin", "description": "Full Access"},
            {"id": "role-user", "name": "User", "description": "Standard Access"},
            {"id": "role-manager", "name": "Manager", "description": "Management Access"}
        ]
        for r in roles_to_seed:
            row = {}
            for col in role_table["columns"]:
                c_name = col["name"]
                c_name_lower = c_name.lower()
                if c_name_lower in r:
                    row[c_name] = map_seed_value(r[c_name_lower], col["type"])
            if row:
                fields = ", ".join(row.keys())
                placeholders = ", ".join([f":{k}" for k in row.keys()])
                cursor.execute(f"INSERT OR IGNORE INTO {role_table['name']} ({fields}) VALUES ({placeholders})", row)

    if user_table:
        users_to_seed = [
            {"id": "usr-1", "username": "admin", "password_hash": "admin123", "email": "admin@example.com", "role_id": "role-admin", "created_at": str(datetime.datetime.now())},
            {"id": "usr-2", "username": "sales_guy", "password_hash": "sales123", "email": "sales@example.com", "role_id": "role-user", "created_at": str(datetime.datetime.now())},
            {"id": "usr-3", "username": "manager_jane", "password_hash": "jane123", "email": "jane@example.com", "role_id": "role-manager", "created_at": str(datetime.datetime.now())}
        ]
        for u in users_to_seed:
            row = {}
            for col in user_table["columns"]:
                c_name = col["name"]
                c_name_lower = c_name.lower()
                if c_name_lower in u:
                    row[c_name] = map_seed_value(u[c_name_lower], col["type"])
                elif c_name_lower == "password" or c_name_lower == "password_hash":
                    row[c_name] = "hashed_pw_123"
            if row:
                fields = ", ".join(row.keys())
                placeholders = ", ".join([f":{k}" for k in row.keys()])
                cursor.execute(f"INSERT OR IGNORE INTO {user_table['name']} ({fields}) VALUES ({placeholders})", row)

    # Now seed other application tables with 3 rows of context-aware mock data
    for table in tables:
        t_name = table["name"]
        t_name_lower = t_name.lower()
        if t_name_lower in ["user", "role", "auth"]:
            continue

        cols = table["columns"]
        has_id = any(c["name"].lower() == "id" for c in cols)
        if not has_id:
            continue

        # Generate 3 mock records
        mock_records = []
        for i in range(1, 4):
            record = {}
            for col in cols:
                c_name = col["name"]
                c_name_lower = c_name.lower()
                c_type = col["type"].upper()

                if col.get("is_primary_key", False):
                    if c_type in ["INTEGER", "INT"]:
                        # Auto incrementing, let SQLite handle it
                        continue
                    else:
                        record[c_name] = f"rec-{i}"
                elif col.get("is_foreign_key", False):
                    # Link to Users or Role if applicable
                    ref = col.get("references_table", "").lower()
                    if ref == "user":
                        record[c_name] = map_seed_value(f"usr-{i}", col["type"])
                    elif ref == "role":
                        record[c_name] = map_seed_value("role-user", col["type"])
                    else:
                        record[c_name] = map_seed_value(f"ref-{i}", col["type"])
                else:
                    # Generate semantic mock text
                    if c_name_lower in ["first_name", "firstname"]:
                        record[c_name] = ["Alice", "Bob", "Charlie"][i-1]
                    elif c_name_lower in ["last_name", "lastname"]:
                        record[c_name] = ["Smith", "Jones", "Brown"][i-1]
                    elif c_name_lower in ["email", "mail"]:
                        record[c_name] = ["alice@example.com", "bob@example.com", "charlie@example.com"][i-1]
                    elif c_name_lower in ["phone", "tel"]:
                        record[c_name] = [f"555-010{i}", f"555-020{i}", f"555-030{i}"][i-1]
                    elif c_name_lower in ["company", "organization"]:
                        record[c_name] = ["Acme Corp", "Beta LLC", "Gamma Inc"][i-1]
                    elif c_name_lower in ["title", "name", "subject"]:
                        record[c_name] = [f"Product Deal {i}", f"Project Beta {i}", f"Support Request {i}"][i-1]
                    elif c_name_lower in ["status", "state"]:
                        record[c_name] = ["Open", "In Progress", "Closed"][i-1]
                    elif c_name_lower in ["description", "notes", "body"]:
                        record[c_name] = f"Sample description notes for record {i}"
                    elif c_name_lower in ["amount", "value", "price"]:
                        record[c_name] = float(i * 1250)
                    elif c_name_lower in ["created_at", "updated_at", "date"]:
                        record[c_name] = str(datetime.datetime.now() - datetime.timedelta(days=i))
                    else:
                        # Fallback base on type
                        if c_type in ["INTEGER", "INT"]:
                            record[c_name] = i
                        elif c_type in ["REAL", "FLOAT", "DOUBLE"]:
                            record[c_name] = float(i * 1.5)
                        elif c_type in ["BOOLEAN", "BOOL"]:
                            record[c_name] = 1 if i % 2 == 0 else 0
                        else:
                            record[c_name] = f"Val-{i}"
            mock_records.append(record)

        # Insert
        for rec in mock_records:
            if not rec:
                continue
            fields = ", ".join(rec.keys())
            placeholders = ", ".join([f":{k}" for k in rec.keys()])
            sql = f"INSERT OR IGNORE INTO {t_name} ({fields}) VALUES ({placeholders})"
            cursor.execute(sql, rec)

    conn.commit()
