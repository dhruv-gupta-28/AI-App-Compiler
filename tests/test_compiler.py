import pytest
import os
import json
import sqlite3
from unittest.mock import MagicMock, patch
from pydantic import ValidationError

from backend.schemas.contracts import (
    Intent, SystemDesign, GeneratedSchemas, UISchema, APISchema,
    DatabaseSchema, AuthSchema, BusinessRules, ValidationReport, RepairReport
)
from backend.pipeline.intent_extractor import IntentExtractor
from backend.pipeline.system_designer import SystemDesigner
from backend.pipeline.schema_generator import SchemaGenerator
from backend.validators.consistency import validate_schemas
from backend.validators.validation_engine import ValidationEngine
from backend.repair.engine import RepairEngine
from backend.runtime.database import init_database, get_db_connection
from backend.runtime.simulator import ExecutionSimulator
from backend.evaluation.evaluator import BenchmarkEvaluator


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
            ],
            "components": [],
            "navigation": ["/dashboard"]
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
        },
        "business_rules": {
            "premium_access_rules": [],
            "ownership_rules": [],
            "workflow_constraints": []
        }
    }


# 1. Test Stage 1: Intent Extraction (Mocked API)
@patch("pipeline.utils.generate_content_with_retry")
def test_intent_extraction(mock_generate):
    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "app_name": "CRM",
        "app_description": "Business CRM",
        "app_type": "SaaS App",
        "features": ["Login", "Contacts"],
        "roles": ["Admin", "User"],
        "entities": ["Contact"],
        "business_requirements": [],
        "constraints": [],
        "integrations": [],
        "clarification_needed": False,
        "assumptions": [],
        "clarifications_needed": []
    })
    mock_generate.return_value = mock_response

    extractor = IntentExtractor()
    result = extractor.extract("Build a CRM")
    
    assert result["app_name"] == "CRM"
    assert "Login" in result["features"]
    assert "Admin" in result["roles"]


# 2. Test Stage 2: System Design (Mocked API)
@patch("pipeline.utils.generate_content_with_retry")
def test_system_design(mock_generate):
    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "entities": [
            {
                "name": "Contact",
                "fields": [
                    {"name": "id", "type": "integer", "is_nullable": False, "is_required": True},
                    {"name": "name", "type": "text", "is_nullable": False, "is_required": True}
                ]
            }
        ],
        "roles": ["Admin", "User"],
        "flows": [],
        "modules": ["ContactsModule"],
        "permissions": []
    })
    mock_generate.return_value = mock_response

    designer = SystemDesigner()
    result = designer.design({"app_name": "CRM"})
    
    assert len(result["entities"]) == 1
    assert result["entities"][0]["name"] == "Contact"
    assert "ContactsModule" in result["modules"]


# 3. Test Stage 3: Schema Generation (Mocked API)
@patch("pipeline.utils.generate_content_with_retry")
def test_schema_generation(mock_generate, base_valid_schema):
    mock_response = MagicMock()
    mock_response.text = json.dumps(base_valid_schema)
    mock_generate.return_value = mock_response

    generator = SchemaGenerator()
    result = generator.generate({"entities": []})
    
    assert "ui_schema" in result
    assert "api_schema" in result
    assert "db_schema" in result
    assert "business_rules" in result


# 4. Test Validation Engine & Consistency Rules
def test_validation_engine_valid(base_valid_schema):
    engine = ValidationEngine()
    report = engine.validate(base_valid_schema)
    assert report["status"] == "success"
    assert len(report["errors"]) == 0


def test_validation_engine_missing_db_table(base_valid_schema):
    base_valid_schema["api_schema"]["endpoints"][0]["target_table"] = "non_existent_table"
    engine = ValidationEngine()
    report = engine.validate(base_valid_schema)
    assert report["status"] == "failed"
    assert any("targets non-existent database table" in err for err in report["errors"])


def test_validation_engine_business_rules_invalid(base_valid_schema):
    # Map a premium rule to a non-existent role
    base_valid_schema["business_rules"]["premium_access_rules"].append({
        "feature_name": "analytics",
        "allowed_roles": ["Owner"],
        "requires_premium": True
    })
    engine = ValidationEngine()
    report = engine.validate(base_valid_schema)
    assert report["status"] == "failed"
    assert any("references allowed role 'Owner', but this role is not defined" in err for err in report["errors"])


# 5. Test Stage 6: Targeted Repair Engine (Mocked API)
@patch("pipeline.utils.generate_content_with_retry")
def test_repair_engine(mock_generate, base_valid_schema):
    import copy
    # Alter schema to trigger failure
    broken_schemas = copy.deepcopy(base_valid_schema)
    broken_schemas["api_schema"]["endpoints"][0]["target_table"] = "missing_table"
    
    mock_response = MagicMock()
    mock_response.text = json.dumps(base_valid_schema) # Return corrected schema
    mock_generate.return_value = mock_response

    validation_report = {
        "status": "failed",
        "errors": ["[API_DB] API endpoint targets non-existent database table 'missing_table'"],
        "warnings": []
    }

    repairer = RepairEngine()
    repair_res = repairer.repair(
        intent_data={},
        system_design={},
        schemas=broken_schemas,
        validation_report=validation_report
    )

    assert repair_res["repaired"] is True
    # The repaired table should match our valid schemas mock response
    assert repair_res["repaired_schemas"]["api_schema"]["endpoints"][0]["target_table"] == "contacts"


# 6. Test Stage 7 & Runtime Execution: DB Creation & Simulator
def test_runtime_execution_db(base_valid_schema):
    # Dynamic table setup
    init_database(base_valid_schema["db_schema"])
    
    # Assert table exists and seeds populated
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cursor.fetchall()]
    assert "contacts" in tables
    
    # Query seeded rows
    cursor.execute("SELECT * FROM contacts")
    rows = cursor.fetchall()
    assert len(rows) == 3
    assert rows[0]["name"] == "Product Deal 1"
    conn.close()


def test_execution_simulator(base_valid_schema):
    simulator = ExecutionSimulator()
    sim_report = simulator.simulate(base_valid_schema)
    assert sim_report["runtime_valid"] is True
    assert len(sim_report["failed_modules"]) == 0


# 7. Test Evaluation Suite (Mocked compilation calls)
@patch("backend.evaluation.evaluator.BenchmarkEvaluator.run_compilation")
def test_evaluation_suite(mock_run):
    mock_run.return_value = {
        "success": True,
        "latency_ms": 120,
        "validation_failures": 0,
        "repair_count": 0,
        "runtime_failures": 0,
        "status": "success",
        "repair_used": False,
        "failure_type": None,
        "errors": [],
        "cost": 0.0001,
        "schemas": {}
    }

    evaluator = BenchmarkEvaluator()
    report = evaluator.evaluate_suite(limit=2)
    
    assert report["summary_metrics"]["total"] == 2
    assert report["summary_metrics"]["success"] == 2
    assert report["summary_metrics"]["success_rate"] == 100.0
