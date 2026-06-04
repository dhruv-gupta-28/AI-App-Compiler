import re
from typing import List, Dict, Any


def normalize_path(path: str) -> str:
    """
    Normalizes a path by replacing URL parameters like {id} with {param}.
    """
    return re.sub(r'\{[^}]+\}', '{param}', path).lower().rstrip('/')


def validate_schemas(schemas: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Validates cross-layer consistency of compiled schemas.
    Returns list of dicts with keys: category, message, severity ('error' or 'warning').
    """
    errors = []

    ui_schema = schemas.get("ui_schema", {})
    api_schema = schemas.get("api_schema", {})
    db_schema = schemas.get("db_schema", {})
    auth_schema = schemas.get("auth_schema", {})

    # 1. Build Indexing Tables
    db_tables = {t["name"].lower(): t for t in db_schema.get("tables", [])}

    api_endpoints = {}
    for ep in api_schema.get("endpoints", []):
        method = ep.get("method", "GET").upper()
        path = ep.get("path", "")
        norm_path = normalize_path(path)
        api_endpoints[(norm_path, method)] = ep

    auth_roles = {r["name"].lower(): r for r in auth_schema.get("roles", [])}

    # 2. Database Integrity Checks
    for table_name, table in db_tables.items():
        columns = table.get("columns", [])
        has_pk = any(col.get("is_primary_key", False) for col in columns)
        if not has_pk:
            errors.append({
                "category": "db",
                "message": f"Table '{table['name']}' has no primary key defined.",
                "severity": "error"
            })

        for col in columns:
            if col.get("is_foreign_key", False):
                ref_table = col.get("references_table")
                if not ref_table:
                    errors.append({
                        "category": "db",
                        "message": f"Column '{col['name']}' in table '{table['name']}' is marked as foreign key but references_table is empty.",
                        "severity": "error"
                    })
                elif ref_table.lower() not in db_tables:
                    errors.append({
                        "category": "db",
                        "message": f"Column '{col['name']}' in table '{table['name']}' references non-existent table '{ref_table}'.",
                        "severity": "error"
                    })

    # 3. API to DB Checks
    for ep in api_schema.get("endpoints", []):
        target_table = ep.get("target_table")

        if target_table:
            target_table_lower = target_table.lower()
            if target_table_lower not in db_tables:
                errors.append({
                    "category": "api_db",
                    "message": f"API endpoint '{ep['method']} {ep['path']}' targets non-existent database table '{target_table}'.",
                    "severity": "error"
                })
            else:
                table = db_tables[target_table_lower]
                col_names = {c["name"].lower() for c in table.get("columns", [])}

                # Verify request body elements exist in target database columns
                if ep.get("method", "GET").upper() in ["POST", "PUT"]:
                    req_body = ep.get("request_body", [])
                    for field_obj in req_body:
                        field = field_obj.get("name")
                        if field and field.lower() not in col_names and field.lower() not in ["id", "password"]:
                            errors.append({
                                "category": "api_db",
                                "message": f"API request body for '{ep['method']} {ep['path']}' contains field '{field}' which is not a column in database table '{target_table}'.",
                                "severity": "warning"
                            })

    # 4. UI to API Checks
    for page in ui_schema.get("pages", []):
        page_name = page.get("name", "Unnamed Page")
        allowed_roles = page.get("allowed_roles", [])

        # Check page allowed roles
        for role in allowed_roles:
            if role.lower() not in auth_roles:
                errors.append({
                    "category": "auth",
                    "message": f"Page '{page_name}' allows role '{role}', but this role is not defined in the auth_schema.",
                    "severity": "error"
                })

        for comp in page.get("components", []):
            comp_id = comp.get("id", "unnamed_comp")
            api_endpoint = comp.get("api_endpoint")

            if api_endpoint:
                norm_comp_path = normalize_path(api_endpoint)

                # Determine expected methods
                comp_type = comp.get("type", "").lower()
                expected_methods = ["GET"]
                if comp_type == "form":
                    expected_methods = ["POST", "PUT"]
                elif comp_type == "button":
                    expected_methods = ["POST", "PUT", "DELETE", "GET"]

                # Find endpoint
                matched_ep = None
                for m in expected_methods:
                    if (norm_comp_path, m) in api_endpoints:
                        matched_ep = api_endpoints[(norm_comp_path, m)]
                        break

                if not matched_ep:
                    any_method_eps = [m for (p, m) in api_endpoints.keys() if p == norm_comp_path]
                    if any_method_eps:
                        errors.append({
                            "category": "ui_api",
                            "message": f"UI Component '{comp_id}' on page '{page_name}' calls endpoint '{api_endpoint}' but with unexpected method. Expected one of {expected_methods}, found API endpoint with {any_method_eps}.",
                            "severity": "error"
                        })
                    else:
                        errors.append({
                            "category": "ui_api",
                            "message": f"UI Component '{comp_id}' on page '{page_name}' references non-existent API endpoint '{api_endpoint}'.",
                            "severity": "error"
                        })
                else:
                    # Parameter/Fields check for form component
                    if comp_type == "form":
                        fields = comp.get("fields", [])
                        req_body = {f.get("name").lower() for f in matched_ep.get("request_body", []) if f.get("name")}

                        for f in fields:
                            f_name = f.get("name") if isinstance(f, dict) else f
                            if f_name and f_name.lower() not in req_body:
                                errors.append({
                                    "category": "ui_api",
                                    "message": f"Form component '{comp_id}' contains field '{f_name}', but API endpoint '{matched_ep['method']} {matched_ep['path']}' does not expect it in request_body.",
                                    "severity": "warning"
                                })

    # 5. Auth Role Checks in API
    for ep in api_schema.get("endpoints", []):
        allowed_roles = ep.get("allowed_roles", [])
        for role in allowed_roles:
            if role.lower() not in auth_roles:
                errors.append({
                    "category": "auth",
                    "message": f"API endpoint '{ep['method']} {ep['path']}' references allowed role '{role}', but this role is not defined in the auth_schema.",
                    "severity": "error"
                })

    # 6. Business Rules Consistency Checks
    business_rules = schemas.get("business_rules", {})
    if isinstance(business_rules, dict):
        for rule in business_rules.get("premium_access_rules", []):
            for role in rule.get("allowed_roles", []):
                if role.lower() not in auth_roles:
                    errors.append({
                        "category": "business_rules",
                        "message": f"Premium access rule for feature '{rule.get('feature_name')}' references allowed role '{role}', but this role is not defined in the auth_schema.",
                        "severity": "error"
                    })

        for rule in business_rules.get("ownership_rules", []):
            entity = rule.get("entity")
            if entity and entity.lower() not in db_tables:
                errors.append({
                    "category": "business_rules",
                    "message": f"Ownership rule targets entity '{entity}', but this table does not exist in the db_schema.",
                    "severity": "error"
                })

    return errors


def check_cross_layer_consistency(schemas: Dict[str, Any]) -> Dict[str, Any]:
    """
    Stage 4 Cross-Layer Consistency Engine report.
    Returns: {"valid": bool, "issues": List[str]}
    """
    errors = validate_schemas(schemas)
    critical_errors = [e for e in errors if e["severity"] == "error"]
    
    issues = []
    for err in errors:
        issues.append(f"[{err['category'].upper()}] ({err['severity'].upper()}) - {err['message']}")
        
    return {
        "valid": len(critical_errors) == 0,
        "issues": issues
    }
