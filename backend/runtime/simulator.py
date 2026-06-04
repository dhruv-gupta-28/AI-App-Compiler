import sqlite3
from typing import Dict, Any
from .database import init_database, get_db_connection


class ExecutionSimulator:

    def simulate(self, schemas: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 7 Execution Simulation.
        Verifies database creation, API integrity, and authentication parameters.
        Returns: {"runtime_valid": bool, "failed_modules": List[str]}
        """
        failed_modules = []

        # 1. Database Creation Simulation
        try:
            db_schema = schemas.get("db_schema", {})
            # Try initializing the SQLite database tables
            init_database(db_schema)
        except Exception as e:
            print(f"[Simulator] Database creation failed: {e}")
            failed_modules.append("DatabaseModule")

        # 2. CRUD Execution Simulation
        if "DatabaseModule" not in failed_modules:
            conn = None
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                # Run a sanity check on generated tables
                tables = db_schema.get("tables", [])
                for table in tables:
                    t_name = table["name"]
                    cursor.execute(f"SELECT * FROM {t_name} LIMIT 1")
                    cursor.fetchall()
            except sqlite3.Error as e:
                print(f"[Simulator] SQLite verification query failed: {e}")
                failed_modules.append("APIModule")
            finally:
                if conn:
                    conn.close()

        # 3. Permissions Integrity Check
        try:
            auth_schema = schemas.get("auth_schema", {})
            api_schema = schemas.get("api_schema", {})
            
            roles = {r["name"].lower() for r in auth_schema.get("roles", [])}
            for ep in api_schema.get("endpoints", []):
                for role in ep.get("allowed_roles", []):
                    if role.lower() not in roles:
                        print(f"[Simulator] Auth matching failed: endpoint references undefined role '{role}'")
                        if "AuthModule" not in failed_modules:
                            failed_modules.append("AuthModule")
        except Exception:
            failed_modules.append("AuthModule")

        runtime_valid = len(failed_modules) == 0

        return {
            "runtime_valid": runtime_valid,
            "failed_modules": failed_modules
        }
