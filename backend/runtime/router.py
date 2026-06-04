import re
import uuid
import datetime
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
from .database import get_db_connection

router = APIRouter()

# Global reference to the active schema, loaded dynamically from the compiler
active_config = {}


def set_active_config(config: dict):
    global active_config
    active_config = config


def match_path(schema_path: str, request_path: str):
    """
    Checks if a request_path matches a schema_path containing dynamic params like {id}.
    Returns a dictionary of path parameters if matched, else None.
    """
    # Normalize paths
    sp = "/" + schema_path.strip("/")
    rp = "/" + request_path.strip("/")

    # Convert "{id}" or "{contact_id}" to regex capturing groups
    pattern = re.sub(r'\{([^}]+)\}', r'(?P<\1>[^/]+)', sp)
    pattern = f"^{pattern}$"

    match = re.match(pattern, rp)
    if match:
        return match.groupdict()
    return None


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def dynamic_api_handler(path: str, request: Request):
    """
    Wildcard route that handles all dynamic CRUD and aggregate requests
    against SQLite based on the active API and Database configuration.
    """
    global active_config
    if not active_config:
        raise HTTPException(status_code=503, detail="No application configuration active.")

    request_path = "/api/" + path.strip("/")
    request_method = request.method.upper()

    api_schema = active_config.get("api_schema", {})
    endpoints = api_schema.get("endpoints", [])

    # 1. Match the Request Path and Method
    matched_endpoint = None
    path_params = {}

    for ep in endpoints:
        if ep["method"].upper() == request_method:
            params = match_path(ep["path"], request_path)
            if params is not None:
                matched_endpoint = ep
                path_params = params
                break

    if not matched_endpoint:
        raise HTTPException(
            status_code=404,
            detail=f"Endpoint '{request_method} {request_path}' not found in active API Schema."
        )

    # 2. Check Auth & Permissions (Mock headers sent by Client Developer Panel)
    role_header = request.headers.get("X-User-Role", "Guest")
    premium_header = request.headers.get("X-User-Premium", "false").lower() == "true"

    if matched_endpoint.get("auth_required", True):
        if role_header == "Guest":
            raise HTTPException(status_code=401, detail="Authentication required. Please select a user role.")

        allowed_roles = matched_endpoint.get("allowed_roles", [])
        if allowed_roles and role_header not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Forbidden: role '{role_header}' has no access to this API resource."
            )

    # 3. Premium Gating Check
    # If the endpoint path has 'premium' or payment keywords, or the operation logic mentions it, enforce premium status
    is_premium_endpoint = (
        "premium" in request_path.lower() or
        "payment" in request_path.lower() or
        "premium" in matched_endpoint.get("logic", "").lower()
    )
    if is_premium_endpoint:
        if not premium_header and role_header != "Admin":
            raise HTTPException(
                status_code=402,
                detail="Payment Required: This feature requires a Premium subscription plan."
            )

    # 4. CRUD execution via SQLite
    target_table = matched_endpoint.get("target_table")
    operation = matched_endpoint.get("operation", "").lower()

    if not target_table:
        # Custom operation endpoint fallback
        return JSONResponse(content={
            "status": "executed",
            "message": f"Successfully simulated custom API action: {matched_endpoint.get('logic', '')}",
            "timestamp": str(datetime.datetime.now())
        })

    # Establish db connection
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        if operation == "list":
            cursor.execute(f"SELECT * FROM {target_table}")
            rows = cursor.fetchall()
            result = [dict(r) for r in rows]
            return JSONResponse(content=result)

        elif operation == "read":
            item_id = path_params.get("id") or next(iter(path_params.values()), None)
            if not item_id:
                raise HTTPException(status_code=400, detail="Missing record primary key identifier in path.")

            cursor.execute(f"SELECT * FROM {target_table} WHERE id = ?", (item_id,))
            row = cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Record with ID '{item_id}' not found in {target_table}.")
            return JSONResponse(content=dict(row))

        elif operation == "create":
            body = await request.json()
            # Clean/validate inputs based on DB columns
            cursor.execute(f"PRAGMA table_info({target_table})")
            columns = {c[1] for c in cursor.fetchall()}

            cleaned_body = {}
            for col in columns:
                if col in body:
                    cleaned_body[col] = body[col]

            # Enforce UUID/ID creation for key if not provided and is TEXT type
            if "id" in columns and "id" not in cleaned_body:
                cursor.execute(f"PRAGMA table_info({target_table})")
                id_type = [c[2] for c in cursor.fetchall() if c[1] == "id"][0].upper()
                if "TEXT" in id_type:
                    cleaned_body["id"] = "rec-" + str(uuid.uuid4())[:8]

            fields = ", ".join(cleaned_body.keys())
            placeholders = ", ".join([f":{k}" for k in cleaned_body.keys()])
            sql = f"INSERT INTO {target_table} ({fields}) VALUES ({placeholders})"

            cursor.execute(sql, cleaned_body)
            conn.commit()

            # Retrieve inserted record
            if "id" in cleaned_body:
                cursor.execute(f"SELECT * FROM {target_table} WHERE id = ?", (cleaned_body["id"],))
            else:
                cursor.execute(f"SELECT * FROM {target_table} WHERE rowid = last_insert_rowid()")

            new_row = cursor.fetchone()
            return JSONResponse(content=dict(new_row) if new_row else cleaned_body, status_code=201)

        elif operation == "update":
            item_id = path_params.get("id") or next(iter(path_params.values()), None)
            if not item_id:
                raise HTTPException(status_code=400, detail="Missing record primary key identifier in path.")

            body = await request.json()
            # Verify record exists
            cursor.execute(f"SELECT * FROM {target_table} WHERE id = ?", (item_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail=f"Record with ID '{item_id}' not found.")

            cursor.execute(f"PRAGMA table_info({target_table})")
            columns = {c[1] for c in cursor.fetchall()}

            cleaned_body = {}
            for col in columns:
                if col in body and col != "id":
                    cleaned_body[col] = body[col]

            set_clauses = ", ".join([f"{k} = :{k}" for k in cleaned_body.keys()])
            sql = f"UPDATE {target_table} SET {set_clauses} WHERE id = :_target_id"

            cursor.execute(sql, {**cleaned_body, "_target_id": item_id})
            conn.commit()

            cursor.execute(f"SELECT * FROM {target_table} WHERE id = ?", (item_id,))
            updated_row = cursor.fetchone()
            return JSONResponse(content=dict(updated_row))

        elif operation == "delete":
            item_id = path_params.get("id") or next(iter(path_params.values()), None)
            if not item_id:
                raise HTTPException(status_code=400, detail="Missing record primary key identifier in path.")

            cursor.execute(f"SELECT * FROM {target_table} WHERE id = ?", (item_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail=f"Record with ID '{item_id}' not found.")

            cursor.execute(f"DELETE FROM {target_table} WHERE id = ?", (item_id,))
            conn.commit()
            return JSONResponse(content={"status": "success", "message": f"Record {item_id} deleted."})

        else:
            # Custom Aggregates / Stats cards logic
            if "count" in request_path.lower():
                cursor.execute(f"SELECT COUNT(*) FROM {target_table}")
                count_val = cursor.fetchone()[0]
                return JSONResponse(content={"count": count_val})

            elif "owner" in request_path.lower() or "group" in request_path.lower():
                # Attempt to query items grouped by foreign key user_id or owner_id
                cursor.execute(f"PRAGMA table_info({target_table})")
                cols = {c[1] for c in cursor.fetchall()}
                group_col = "owner_id" if "owner_id" in cols else ("user_id" if "user_id" in cols else None)

                if group_col:
                    sql = f"SELECT {group_col} as group_name, COUNT(*) as count FROM {target_table} GROUP BY {group_col}"
                    cursor.execute(sql)
                    rows = cursor.fetchall()
                    return JSONResponse(content=[{"group_name": r[0], "count": r[1]} for r in rows])
                else:
                    return JSONResponse(content=[{"group_name": "All Items", "count": 3}])

            # Fallback simulated action
            return JSONResponse(content={
                "status": "completed",
                "message": f"Simulated custom action '{operation}' for table '{target_table}'",
                "details": matched_endpoint.get("logic", "")
            })

    except sqlite3.Error as e:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Database execution error: {str(e)}"
        )
    finally:
        conn.close()
