import os
import sys
import json
import time
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

# Ensure backend directory is in the import path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Imports from compiler pipeline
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

app = FastAPI(title="AI Software Compiler Dashboard")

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


class CompileRequest(BaseModel):
    prompt: str


@app.get("/")
def read_root():
    """Serves the main Compiler Dashboard."""
    path = os.path.join(FRONTEND_DIR, "index.html")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Compiler Dashboard HTML not found.")
    return FileResponse(path)


@app.get("/runtime")
def read_runtime():
    """Serves the dynamic application preview."""
    path = os.path.join(FRONTEND_DIR, "runtime.html")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Runtime Preview HTML not found.")
    return FileResponse(path)


@app.post("/api/compile")
async def compile_application(req: CompileRequest):
    """
    Executes the multi-stage compiler pipeline:
    Intent (Stage 1) -> System Design (Stage 2) -> Schema Generation (Stage 3) -> 
    Consistency Engine (Stage 4) -> Validation Engine (Stage 5) -> Repair Engine (Stage 6) -> 
    Execution Simulator (Stage 7) -> Runtime Database Creation.
    """
    t_start = time.time()
    user_prompt = req.prompt.strip()

    if not user_prompt:
        raise HTTPException(status_code=400, detail="User prompt cannot be empty.")

    print(f"\n[Compiler] Starting compilation for prompt: '{user_prompt}'")

    # Stage 1: Intent Extraction
    t1 = time.time()
    intent = extractor.extract(user_prompt)
    if "error" in intent:
        return JSONResponse(status_code=500, content={
            "success": False,
            "stage": "intent",
            "message": intent["error"],
            "details": intent.get("details", "")
        })
    latency_intent = time.time() - t1
    print(f"[Compiler] Intent Extraction completed in {latency_intent:.2f}s")

    # Failure Handling Checks
    clarification_needed = intent.get("clarification_needed", False)

    # Stage 2: System Design
    t2 = time.time()
    design = designer.design(intent)
    if "error" in design:
        return JSONResponse(status_code=500, content={
            "success": False,
            "stage": "design",
            "message": design["error"],
            "details": design.get("details", "")
        })
    latency_design = time.time() - t2
    print(f"[Compiler] System Design completed in {latency_design:.2f}s")

    # Stage 3: Schema Generation
    t3 = time.time()
    schemas = generator.generate(design)
    if "error" in schemas:
        return JSONResponse(status_code=500, content={
            "success": False,
            "stage": "schema",
            "message": schemas["error"],
            "details": schemas.get("details", "")
        })
    latency_schema = time.time() - t3
    print(f"[Compiler] Schema Generation completed in {latency_schema:.2f}s")

    # Stage 4 & 5: Consistency Checking & Pydantic Validation Engine
    consistency_report = check_cross_layer_consistency(schemas)
    validation_report = validation_engine.validate(schemas)

    # Stage 6: Targeted Repair Engine
    repair_report = {
        "repair_actions": ["No repairs required. Schemas valid on first pass."],
        "repaired": False
    }
    final_schemas = schemas

    if validation_report["status"] == "failed":
        print(f"[Compiler] Validation failed. Triggering Stage 6 Repair Engine...")
        repair_res = repair_engine.repair(intent, design, schemas, validation_report)
        final_schemas = repair_res["repaired_schemas"]
        repair_report = {
            "repair_actions": repair_res["repair_actions"],
            "repaired": repair_res["repaired"]
        }
        
        # Re-run validation on repaired outputs
        validation_report = validation_engine.validate(final_schemas)
        consistency_report = check_cross_layer_consistency(final_schemas)

    # Stage 7: Execution Simulation
    simulation_report = simulator.simulate(final_schemas)
    
    # If simulation fails, trigger repair engine targeted at simulation issues
    if not simulation_report["runtime_valid"]:
        print("[Compiler] Runtime simulation failed! Re-triggering repair engine for simulation modules...")
        sim_errors = [f"[RUNTIME] Failed module: {mod}" for mod in simulation_report["failed_modules"]]
        sim_validation = {"status": "failed", "errors": sim_errors, "warnings": []}
        
        repair_res = repair_engine.repair(intent, design, final_schemas, sim_validation)
        final_schemas = repair_res["repaired_schemas"]
        repair_report["repair_actions"].extend(repair_res["repair_actions"])
        repair_report["repaired"] = repair_report["repaired"] or repair_res["repaired"]
        
        # Re-simulate after repair
        simulation_report = simulator.simulate(final_schemas)
        validation_report = validation_engine.validate(final_schemas)
        consistency_report = check_cross_layer_consistency(final_schemas)

    # Compile Success outcome
    success = (validation_report["status"] == "success") and simulation_report["runtime_valid"]

    # Cost Estimation ($0.075 / 1M input tokens, $0.30 / 1M output tokens)
    input_chars = len(user_prompt) + len(json.dumps(intent)) + len(json.dumps(design))
    output_chars = len(json.dumps(intent)) + len(json.dumps(design)) + len(json.dumps(final_schemas))
    input_tokens = input_chars * 0.25
    output_tokens = output_chars * 0.25
    token_cost = (input_tokens * (0.075 / 1000000)) + (output_tokens * (0.30 / 1000000))

    compilation_latency = time.time() - t_start

    # Save active compiled config & instantiate database
    if success:
        # Save to disk
        os.makedirs(os.path.dirname(ACTIVE_CONFIG_PATH), exist_ok=True)
        with open(ACTIVE_CONFIG_PATH, "w") as f:
            json.dump(final_schemas, f, indent=2)

        # Set active config in API router
        set_active_config(final_schemas)
        # Setup Dynamic SQLite database structures
        init_database(final_schemas["db_schema"])

    return {
        "success": success,
        "latency": compilation_latency,
        "cost": token_cost,
        "clarification_needed": clarification_needed,
        "intent": intent,
        "system_design": design,
        "schemas": final_schemas,
        "consistency_report": consistency_report,
        "validation_report": validation_report,
        "repair_report": repair_report,
        "simulation_report": simulation_report
    }


@app.get("/api/active_config")
def get_active_config():
    """Returns the active compiled configuration."""
    if not os.path.exists(ACTIVE_CONFIG_PATH):
        raise HTTPException(status_code=404, detail="No application compilation config found.")
    try:
        with open(ACTIVE_CONFIG_PATH, "r") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read config: {str(e)}")


@app.post("/api/reset_db")
def reset_database():
    """Wipes and re-seeds the dynamic SQLite database."""
    if not os.path.exists(ACTIVE_CONFIG_PATH):
        raise HTTPException(status_code=404, detail="No active app compiled to reset DB.")
    try:
        with open(ACTIVE_CONFIG_PATH, "r") as f:
            cfg = json.load(f)
            init_database(cfg["db_schema"])
            return {"status": "success", "message": "Database reset & re-seeded successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database initialization failed: {str(e)}")


def run_benchmark_task(limit: int):
    """Background task to execute evaluation dataset compiler tests."""
    evaluator.evaluate_suite(limit=limit)


@app.post("/api/evaluate")
def evaluate_compiler(background_tasks: BackgroundTasks, limit: int = 20):
    """Triggers the benchmark suite in the background."""
    background_tasks.add_task(run_benchmark_task, limit)
    return {"status": "started", "message": f"Evaluation benchmark triggered in background for {limit} test prompts."}


@app.get("/api/metrics")
def get_evaluation_metrics():
    """Retrieves the benchmark evaluation report."""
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
            },
            "detailed_results": []
        }
    try:
        with open(report_path, "r") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading evaluation report: {str(e)}")
