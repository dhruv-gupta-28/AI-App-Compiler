import pytest
from backend.validators.consistency import validate_schemas


@pytest.fixture
def base_valid_schema():
    return {
        "ui_schema": {
            "pages": [
                {
                    "name": "Dashboard",
                    "route": "/dashboard",
                    "layout": "sidebar",
                    "allowed_roles": ["Admin", "User"],
                    "components": [
                        {
                            "id": "contacts_table",
                            "type": "table",
                            "title": "Contacts",
                            "entity": "contacts",
                            "api_endpoint": "/api/contacts",
                            "fields": [],
                            "columns": ["id", "name"]
                        }
                    ]
                }
            ]
        },
        "api_schema": {
            "endpoints": [
                {
                    "path": "/api/contacts",
                    "method": "GET",
                    "description": "Fetch contacts",
                    "request_body": [],
                    "response_body": [
                        {"name": "id", "type": "integer"},
                        {"name": "name", "type": "text"}
                    ],
                    "auth_required": True,
                    "allowed_roles": ["Admin", "User"],
                    "operation": "list",
                    "target_table": "contacts",
                    "logic": "SELECT * FROM contacts"
                }
            ]
        },
        "db_schema": {
            "tables": [
                {
                    "name": "contacts",
                    "columns": [
                        {"name": "id", "type": "INTEGER", "is_primary_key": True},
                        {"name": "name", "type": "TEXT"}
                    ]
                }
            ]
        },
        "auth_schema": {
            "roles": [
                {"name": "Admin", "permissions": []},
                {"name": "User", "permissions": []}
            ]
        }
    }


def test_valid_schema(base_valid_schema):
    errors = validate_schemas(base_valid_schema)
    # Check that there are no critical errors
    critical_errors = [e for e in errors if e["severity"] == "error"]
    assert len(critical_errors) == 0


def test_missing_db_table(base_valid_schema):
    # Alter API endpoint to point to a non-existent table
    base_valid_schema["api_schema"]["endpoints"][0]["target_table"] = "non_existent_table"
    errors = validate_schemas(base_valid_schema)
    critical_errors = [e for e in errors if e["severity"] == "error"]
    assert len(critical_errors) > 0
    assert any("targets non-existent database table" in e["message"] for e in critical_errors)


def test_ui_api_path_mismatch(base_valid_schema):
    # Alter UI component endpoint path to point to a non-existent route
    base_valid_schema["ui_schema"]["pages"][0]["components"][0]["api_endpoint"] = "/api/unknown_route"
    errors = validate_schemas(base_valid_schema)
    critical_errors = [e for e in errors if e["severity"] == "error"]
    assert len(critical_errors) > 0
    assert any("references non-existent API endpoint" in e["message"] for e in critical_errors)


def test_missing_role_definition(base_valid_schema):
    # Add a role to UI allowed_roles that is missing from auth_schema roles
    base_valid_schema["ui_schema"]["pages"][0]["allowed_roles"].append("Supervisor")
    errors = validate_schemas(base_valid_schema)
    critical_errors = [e for e in errors if e["severity"] == "error"]
    assert len(critical_errors) > 0
    assert any("allows role 'Supervisor', but this role is not defined" in e["message"] for e in critical_errors)


def test_database_missing_primary_key(base_valid_schema):
    # Remove primary key indicator
    base_valid_schema["db_schema"]["tables"][0]["columns"][0]["is_primary_key"] = False
    errors = validate_schemas(base_valid_schema)
    critical_errors = [e for e in errors if e["severity"] == "error"]
    assert len(critical_errors) > 0
    assert any("has no primary key defined" in e["message"] for e in critical_errors)
