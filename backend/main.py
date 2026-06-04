import os
import sys
import json
import time
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional

# Ensure backend directory is in the import path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Imports from compiler pipeline
from schemas.contracts import (
    Intent, SystemDesign, GeneratedSchemas, UISchema, APISchema,
    DatabaseSchema, AuthSchema, BusinessRules, ValidationReport, RepairReport
)
from pipeline.intent_extractor import IntentExtractor
from pipeline.system_designer import SystemDesigner
from pipeline.schema_generator import SchemaGenerator
from validators.consistency import check_cross_layer_consistency
from validators.validation_engine import ValidationEngine
from repair.engine import RepairEngine
from runtime.simulator import ExecutionSimulator

# Imports from execution runtime
from runtime.database import init_database
from runtime.router import router as runtime_router, set_active_config

# Imports from evaluation suite
from evaluation.evaluator import BenchmarkEvaluator

app = FastAPI(title="AI Software Compiler API")

# Add CORS Middleware to support independent frontend hosting
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the dynamic CRUD runtime API routes under prefix /app
app.include_router(runtime_router, prefix="/app")

# File paths
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../frontend"))
ACTIVE_CONFIG_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "runtime/active_app.json"))

# Global compiler references
extractor = IntentExtractor()
designer = SystemDesigner()
generator = SchemaGenerator()
repair_engine = RepairEngine()
validation_engine = ValidationEngine()
simulator = ExecutionSimulator()
evaluator = BenchmarkEvaluator()

# Initialize active app config on startup if it exists
if os.path.exists(ACTIVE_CONFIG_PATH):
    try:
        with open(ACTIVE_CONFIG_PATH, "r") as f:
            cfg = json.load(f)
            set_active_config(cfg)
            print("[Startup] Loaded existing active app configuration.")
    except Exception as e:
        print(f"[Startup] Error loading active configuration: {e}")


# Endpoint definitions

class CompileRequest(BaseModel):
    prompt: str

class ValidateRequest(BaseModel):
    schemas: Dict[str, Any]

class RepairRequest(BaseModel):
    intent: Dict[str, Any]
    design: Dict[str, Any]
    schemas: Dict[str, Any]
    validation_report: Dict[str, Any]

class ExecuteRequest(BaseModel):
    schemas: Dict[str, Any]


@app.get("/", response_class=HTMLResponse)
def read_root():
    """Serves the main Compiler Dashboard UI."""
    path = os.path.join(FRONTEND_DIR, "index.html")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Compiler Dashboard HTML not found.")
    return FileResponse(path)


@app.get("/runtime", response_class=HTMLResponse)
def read_runtime():
    """Serves the dynamic application sandbox preview."""
    path = os.path.join(FRONTEND_DIR, "runtime.html")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Runtime Preview HTML not found.")
    return FileResponse(path)


@app.post("/compile")
def compile_prompt(req: CompileRequest):
    """
    POST /compile
    Executes intent extraction, system design, and schema generation stages.
    """
    user_prompt = req.prompt.strip()
    if not user_prompt:
        raise HTTPException(status_code=400, detail="User prompt cannot be empty.")

    print(f"\n[Compiler API] Compiling prompt: '{user_prompt}'")
    
    # 1. Intent Extraction
    intent = extractor.extract(user_prompt)
    if "error" in intent:
        raise HTTPException(status_code=500, detail=f"Intent Extraction Failed: {intent['error']}")

    # 2. System Design
    design = designer.design(intent)
    if "error" in design:
        raise HTTPException(status_code=500, detail=f"System Design Failed: {design['error']}")

    # 3. Schema Generation
    schemas = generator.generate(design)
    if "error" in schemas:
        raise HTTPException(status_code=500, detail=f"Schema Generation Failed: {schemas['error']}")

    return {
        "intent": intent,
        "system_design": design,
        "schemas": schemas
    }


@app.post("/validate", response_model=ValidationReport)
def validate_schemas(req: ValidateRequest):
    """
    POST /validate
    Runs consistency validator and Pydantic validator on generated schemas.
    """
    report = validation_engine.validate(req.schemas)
    return report


@app.post("/repair", response_model=RepairReport)
def repair_schemas(req: RepairRequest):
    """
    POST /repair
    Executes targeted self-healing repair loop on failing schemas.
    """
    repair_res = repair_engine.repair(
        intent_data=req.intent,
        system_design=req.design,
        schemas=req.schemas,
        validation_report=req.validation_report
    )
    return {
        "repair_actions": repair_res.get("repair_actions", []),
        "repaired": repair_res.get("repaired", False),
        "repaired_schemas": repair_res.get("repaired_schemas", req.schemas)
    }


@app.post("/execute")
def execute_schemas(req: ExecuteRequest):
    """
    POST /execute
    Instantiates database tables, seeds mock rows, and triggers runtime simulator validation.
    """
    schemas = req.schemas
    
    # Run simulation checks
    simulation_report = simulator.simulate(schemas)
    
    if simulation_report["runtime_valid"]:
        # Save config to runtime folder
        os.makedirs(os.path.dirname(ACTIVE_CONFIG_PATH), exist_ok=True)
        with open(ACTIVE_CONFIG_PATH, "w") as f:
            json.dump(schemas, f, indent=2)

        # Set active config in API router
        set_active_config(schemas)
        # Setup SQLite Database structures
        init_database(schemas["db_schema"])

    return simulation_report


@app.get("/metrics")
def get_metrics():
    """
    GET /metrics
    Retrieves the aggregate statistics of the evaluator run.
    """
    report_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../metrics/evaluation_report.json"))
    if not os.path.exists(report_path):
        return {
            "summary_metrics": {
                "total": 0,
                "success": 0,
                "failed": 0,
                "success_rate": 0.0,
                "avg_latency": 0.0,
                "total_cost": 0.0,
                "avg_retries": 0.0
            }
        }
    try:
        with open(report_path, "r") as f:
            data = json.load(f)
            return data.get("summary_metrics", {})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading metrics: {str(e)}")


@app.get("/evaluation")
def get_evaluation():
    """
    GET /evaluation
    Retrieves the complete list of benchmark evaluation items.
    """
    report_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../metrics/evaluation_report.json"))
    if not os.path.exists(report_path):
        return []
    try:
        with open(report_path, "r") as f:
            data = json.load(f)
            return data.get("detailed_results", [])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading evaluation results: {str(e)}")


# Keep existing legacy endpoints for dashboard backward compatibility
@app.post("/api/compile")
def legacy_api_compile(req: CompileRequest):
    # Runs the full compilation including auto-validate and auto-repair
    t_start = time.time()
    user_prompt = req.prompt.strip()

    # Stage 1: Intent
    intent = extractor.extract(user_prompt)
    if "error" in intent:
        return {"success": False, "message": intent["error"]}

    # Stage 2: Design
    design = designer.design(intent)
    if "error" in design:
        return {"success": False, "message": design["error"]}

    # Stage 3: Schema
    schemas = generator.generate(design)
    if "error" in schemas:
        return {"success": False, "message": schemas["error"]}

    # Stage 4 & 5: Validate
    validation_report = validation_engine.validate(schemas)
    repair_report = {"repair_actions": ["No repairs required."], "repaired": False}
    final_schemas = schemas

    # Stage 6: Repair
    if validation_report["status"] == "failed":
        repair_res = repair_engine.repair(intent, design, schemas, validation_report)
        final_schemas = repair_res["repaired_schemas"]
        repair_report = {
            "repair_actions": repair_res["repair_actions"],
            "repaired": repair_res["repaired"]
        }
        validation_report = validation_engine.validate(final_schemas)

    # Stage 7: Execute / Simulate
    simulation_report = simulator.simulate(final_schemas)
    success = (validation_report["status"] == "success") and simulation_report["runtime_valid"]

    if success:
        os.makedirs(os.path.dirname(ACTIVE_CONFIG_PATH), exist_ok=True)
        with open(ACTIVE_CONFIG_PATH, "w") as f:
            json.dump(final_schemas, f, indent=2)
        set_active_config(final_schemas)
        init_database(final_schemas["db_schema"])

    return {
        "success": success,
        "latency": time.time() - t_start,
        "intent": intent,
        "system_design": design,
        "schemas": final_schemas,
        "validation_report": validation_report,
        "repair_report": repair_report,
        "simulation_report": simulation_report
    }


@app.post("/api/evaluate")
def legacy_api_evaluate(background_tasks: BackgroundTasks, limit: int = 20):
    background_tasks.add_task(evaluator.evaluate_suite, limit)
    return {"status": "started", "message": "Evaluation started in background."}


@app.get("/api/metrics")
def legacy_api_metrics():
    return get_metrics()


@app.get("/api/active_config")
def legacy_api_active_config():
    if not os.path.exists(ACTIVE_CONFIG_PATH):
        raise HTTPException(status_code=404, detail="No active configuration.")
    with open(ACTIVE_CONFIG_PATH, "r") as f:
        return json.load(f)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
