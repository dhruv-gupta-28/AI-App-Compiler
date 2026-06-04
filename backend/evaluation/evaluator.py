import os
import sys
import json
import time
from typing import List, Dict, Any

# Ensure backend path is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from pipeline.intent_extractor import IntentExtractor
from pipeline.system_designer import SystemDesigner
from pipeline.schema_generator import SchemaGenerator
from validators.consistency import check_cross_layer_consistency
from validators.validation_engine import ValidationEngine
from repair.engine import RepairEngine
from runtime.simulator import ExecutionSimulator

# Token Pricing for gemini-3.5-flash
# Input: $0.075 per 1M tokens ($0.000000075 per token)
# Output: $0.30 per 1M tokens ($0.0000003 per token)
PRICE_INPUT_TOKEN = 0.075 / 1000000
PRICE_OUTPUT_TOKEN = 0.30 / 1000000
CHAR_TO_TOKEN = 0.25

EVAL_DATASET = [
    # --- 10 Production Prompts ---
    {
        "id": "prod-1",
        "category": "production",
        "prompt": "Build a CRM with login, contacts, dashboard, role-based access, and premium plan with payments. Admins can see analytics."
    },
    {
        "id": "prod-2",
        "category": "production",
        "prompt": "Build a Task Management App with boards, tasks, descriptions, assignments, due dates, statuses (Todo, Doing, Done), and Team Lead role that can assign tasks."
    },
    {
        "id": "prod-3",
        "category": "production",
        "prompt": "Build an E-Commerce system with products (name, price, stock, description), customer roles, orders, cart details, and merchant admin dashboard."
    },
    {
        "id": "prod-4",
        "category": "production",
        "prompt": "Build a Help Desk System with tickets (title, status, priority, category), customer login to create tickets, support agent role to resolve tickets, and admin analytics dashboard."
    },
    {
        "id": "prod-5",
        "category": "production",
        "prompt": "Build a School Management Portal with student details, course enrollment, class assignments, teacher role to upload grades, and student role to view report cards."
    },
    {
        "id": "prod-6",
        "category": "production",
        "prompt": "Build a Book Library Manager with book details, authors, inventory availability, member accounts to borrow/return books, and librarian role to manage records."
    },
    {
        "id": "prod-7",
        "category": "production",
        "prompt": "Build a Fitness Tracker App with workouts, logs, routines, goals, and premium plan with premium analytics reports."
    },
    {
        "id": "prod-8",
        "category": "production",
        "prompt": "Build an Inventory Management System with items, warehouses, stock adjustments, supplier detail, and supervisor approval role for adjustments > $1000."
    },
    {
        "id": "prod-9",
        "category": "production",
        "prompt": "Build a Real Estate Listing site with properties (address, price, bedrooms), agent role to upload listings, and client role to view list and contact agents."
    },
    {
        "id": "prod-10",
        "category": "production",
        "prompt": "Build a Restaurant Table Booking system with table layout, reservations, time slots, customer contacts, and host role to confirm bookings."
    },

    # --- 10 Edge Cases (Vague, Conflicting, Incomplete) ---
    {
        "id": "edge-vague-1",
        "category": "vague",
        "prompt": "Create a database app."
    },
    {
        "id": "edge-vague-2",
        "category": "vague",
        "prompt": "Build a simple website."
    },
    {
        "id": "edge-vague-3",
        "category": "vague",
        "prompt": "Make something like facebook."
    },
    {
        "id": "edge-incomplete-1",
        "category": "incomplete",
        "prompt": "Build a project manager."
    },
    {
        "id": "edge-incomplete-2",
        "category": "incomplete",
        "prompt": "Build a payment system."
    },
    {
        "id": "edge-incomplete-3",
        "category": "incomplete",
        "prompt": "I need an app for my library."
    },
    {
        "id": "edge-conflict-1",
        "category": "conflicting",
        "prompt": "Build a secure notes app where all pages are read-only but any guest can edit or delete files."
    },
    {
        "id": "edge-conflict-2",
        "category": "conflicting",
        "prompt": "Build a school database where students are administrators and teachers have no permissions at all to log grades."
    },
    {
        "id": "edge-conflict-3",
        "category": "conflicting",
        "prompt": "Build an API system that does not allow any routes but lets users register contacts."
    },
    {
        "id": "edge-conflict-4",
        "category": "conflicting",
        "prompt": "Build a premium payment app that is completely free and requires no login or payments but gates premium dashboard for admins."
    }
]


class BenchmarkEvaluator:

    def __init__(self):
        self.extractor = IntentExtractor()
        self.designer = SystemDesigner()
        self.generator = SchemaGenerator()
        self.val_engine = ValidationEngine()
        self.repair_engine = RepairEngine()
        self.simulator = ExecutionSimulator()

    def run_compilation(self, user_prompt: str) -> Dict[str, Any]:
        """
        Runs the full compiler pipeline and returns the output along with tracking metadata.
        """
        t_start = time.time()
        repair_count = 0
        repair_used = False
        status = "success"
        failure_type = None
        error_list = []
        token_cost = 0.0

        # Estimated character counts for cost tracking
        input_chars = len(user_prompt)
        output_chars = 0

        # 1. Intent Extraction
        intent_res = self.extractor.extract(user_prompt)
        if "error" in intent_res:
            return {
                "success": False,
                "latency_ms": int((time.time() - t_start) * 1000),
                "validation_failures": 1,
                "repair_count": 0,
                "runtime_failures": 0,
                "status": "failed",
                "failure_type": "intent_extraction_failed",
                "errors": [intent_res["error"]],
                "cost": 0.0,
                "repair_used": False
            }
        output_chars += len(json.dumps(intent_res))

        # 2. System Design Layer
        design_res = self.designer.design(intent_res)
        if "error" in design_res:
            return {
                "success": False,
                "latency_ms": int((time.time() - t_start) * 1000),
                "validation_failures": 1,
                "repair_count": 0,
                "runtime_failures": 0,
                "status": "failed",
                "failure_type": "system_design_failed",
                "errors": [design_res["error"]],
                "cost": 0.0,
                "repair_used": False
            }
        input_chars += len(json.dumps(intent_res))
        output_chars += len(json.dumps(design_res))

        # 3. Schema Generation
        schemas_res = self.generator.generate(design_res)
        if "error" in schemas_res:
            return {
                "success": False,
                "latency_ms": int((time.time() - t_start) * 1000),
                "validation_failures": 1,
                "repair_count": 0,
                "runtime_failures": 0,
                "status": "failed",
                "failure_type": "schema_generation_failed",
                "errors": [schemas_res["error"]],
                "cost": 0.0,
                "repair_used": False
            }
        input_chars += len(json.dumps(design_res))
        output_chars += len(json.dumps(schemas_res))

        # 4 & 5. Consistency Validation Engine
        validation_report = self.val_engine.validate(schemas_res)
        validation_failures_initial = len(validation_report.get("errors", []))

        final_schemas = schemas_res
        
        # Stage 6: Targeted Repair Engine
        if validation_report["status"] == "failed":
            repair_used = True
            input_chars += len(json.dumps(intent_res)) + len(json.dumps(design_res)) + len(json.dumps(schemas_res))
            
            repair_res = self.repair_engine.repair(intent_res, design_res, schemas_res, validation_report)
            repair_count = len(repair_res["repair_actions"])
            final_schemas = repair_res["repaired_schemas"]
            
            # Revalidate
            validation_report = self.val_engine.validate(final_schemas)
            output_chars += len(json.dumps(final_schemas))
            
            if not repair_res["repaired"]:
                status = "failed"
                failure_type = "repair_failed"
            else:
                status = "repaired"

        # Stage 7: Execution Simulation
        simulation_report = self.simulator.simulate(final_schemas)
        runtime_failures = len(simulation_report.get("failed_modules", []))
        
        if not simulation_report["runtime_valid"]:
            status = "failed"
            failure_type = "simulation_failed"

        success = (status in ["success", "repaired"]) and simulation_report["runtime_valid"]

        # Cost calculation
        input_tokens = input_chars * CHAR_TO_TOKEN
        output_tokens = output_chars * CHAR_TO_TOKEN
        token_cost = (input_tokens * PRICE_INPUT_TOKEN) + (output_tokens * PRICE_OUTPUT_TOKEN)

        latency_ms = int((time.time() - t_start) * 1000)

        return {
            "success": success,
            "latency_ms": latency_ms,
            "validation_failures": validation_failures_initial,
            "repair_count": repair_count,
            "runtime_failures": runtime_failures,
            "status": status,
            "repair_used": repair_used,
            "failure_type": failure_type,
            "errors": validation_report.get("errors", []),
            "cost": token_cost,
            "schemas": final_schemas
        }

    def evaluate_suite(self, limit: int = 20) -> Dict[str, Any]:
        """
        Runs the benchmark tests on the EVAL_DATASET.
        """
        results = []
        metrics = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "total_latency_ms": 0,
            "total_retries": 0,
            "total_cost": 0.0,
            "repair_triggers": 0,
            "total_validation_failures": 0,
            "total_runtime_failures": 0
        }

        dataset_to_run = EVAL_DATASET[:limit]

        for item in dataset_to_run:
            print(f"\n[Benchmarking] Running Prompt {item['id']} ({item['category']})...")
            comp_res = self.run_compilation(item["prompt"])

            metrics["total"] += 1
            if comp_res["success"]:
                metrics["success"] += 1
            else:
                metrics["failed"] += 1

            metrics["total_latency_ms"] += comp_res["latency_ms"]
            metrics["total_retries"] += comp_res["repair_count"]
            metrics["total_cost"] += comp_res["cost"]
            metrics["total_validation_failures"] += comp_res["validation_failures"]
            metrics["total_runtime_failures"] += comp_res["runtime_failures"]
            
            if comp_res["repair_used"]:
                metrics["repair_triggers"] += 1

            item_result = {
                "id": item["id"],
                "category": item["category"],
                "prompt": item["prompt"],
                "success": comp_res["success"],
                "status": comp_res["status"],
                "latency_ms": comp_res["latency_ms"],
                "validation_failures": comp_res["validation_failures"],
                "repair_count": comp_res["repair_count"],
                "runtime_failures": comp_res["runtime_failures"],
                "cost": comp_res["cost"],
                "failure_type": comp_res["failure_type"]
            }
            results.append(item_result)

        # Averages
        metrics["avg_latency_ms"] = metrics["total_latency_ms"] / metrics["total"] if metrics["total"] > 0 else 0
        metrics["avg_retries"] = metrics["total_retries"] / metrics["total"] if metrics["total"] > 0 else 0
        metrics["success_rate"] = (metrics["success"] / metrics["total"]) * 100 if metrics["total"] > 0 else 0

        report = {
            "timestamp": str(time.time()),
            "summary_metrics": metrics,
            "detailed_results": results
        }

        # Save report
        os.makedirs(os.path.join(os.path.dirname(__file__), "../../metrics"), exist_ok=True)
        report_path = os.path.join(os.path.dirname(__file__), "../../metrics/evaluation_report.json")
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)

        print("\n=== BENCHMARK COMPLETED ===")
        print(f"Success Rate: {metrics['success_rate']:.1f}%")
        print(f"Average Latency: {metrics['avg_latency_ms'] / 1000.0:.2f} seconds")
        print(f"Total Token Costs: ${metrics['total_cost']:.5f}")
        print(f"Report written to: {report_path}")

        return report


if __name__ == "__main__":
    evaluator = BenchmarkEvaluator()
    # For a quick test run, let's limit to first 3 items or run all
    evaluator.evaluate_suite(limit=3)
