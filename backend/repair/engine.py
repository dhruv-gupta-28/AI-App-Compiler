import os
import json
from dotenv import load_dotenv
from google import genai
from pydantic import ValidationError
from schemas.contracts import GeneratedSchemas
from validators.validation_engine import ValidationEngine

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


class RepairEngine:

    def __init__(self):
        self.val_engine = ValidationEngine()

    def repair(self, intent_data: dict, system_design: dict, schemas: dict, validation_report: dict, max_attempts: int = 3) -> dict:
        """
        Stage 6 Repair Engine.
        Tries to edit only the failing components in the schemas.
        Returns: {"repaired": bool, "repair_actions": List[str], "repaired_schemas": dict}
        """
        current_schemas = schemas
        errors = validation_report.get("errors", [])
        repair_actions = []

        for attempt in range(1, max_attempts + 1):
            print(f"[Repair Engine] Targeted Repair Loop {attempt}/{max_attempts}...")
            repair_actions.append(f"Initiated Repair Attempt {attempt}.")

            error_details = ""
            for idx, err in enumerate(errors):
                error_details += f"{idx+1}. {err}\n"

            prompt = f"""
You are a Software Schema Repair Engine. Your job is to resolve inconsistencies in the generated application configuration.

We run a suite of consistency rules checking UI to API, API to DB, and Auth roles. The checks failed with these errors:
{error_details}

Here is the original User Intent:
{json.dumps(intent_data, indent=2)}

Here is the high-level System Design:
{json.dumps(system_design, indent=2)}

Here are the CURRENT schemas that contain validation errors:
{json.dumps(current_schemas, indent=2)}

Please modify the CURRENT schemas to resolve ALL the listed validation errors.
Make sure that:
1. If a UI component calls an api_endpoint (e.g. '/api/contacts' with method GET), the API endpoint MUST exist in the api_schema with a matching path and HTTP method.
2. If an API endpoint operates on target_table, the DB schema MUST contain that table, and the API request/response bodies must use keys that are columns of that table.
3. Every DB table MUST have at least one primary key column.
4. All roles referenced in allowed_roles for pages and APIs MUST exist in the auth_schema roles list.
5. Every premium gating and ownership rule defined in business_rules must reference valid features, roles, and database tables.

Return ONLY the corrected JSON conforming to the GeneratedSchemas contract. Do not include explanations.
"""
            try:
                from pipeline.utils import generate_content_with_retry
                response = generate_content_with_retry(
                    client=client,
                    model="gemini-2.5-flash",
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": GeneratedSchemas,
                        "temperature": 0.0
                    }
                )

                text = response.text.strip()
                data = json.loads(text)

                # Auto-assign missing component IDs
                import uuid
                ui_schema = data.get("ui_schema", {})
                pages = ui_schema.get("pages", []) if isinstance(ui_schema, dict) else []
                for page in pages:
                    components = page.get("components", []) if isinstance(page, dict) else []
                    for idx, comp in enumerate(components):
                        if isinstance(comp, dict) and not comp.get("id"):
                            c_type = comp.get("type", "comp")
                            comp["id"] = f"{c_type}_{idx+1}_{str(uuid.uuid4())[:4]}"

                validated = GeneratedSchemas.model_validate(data)
                repaired_schemas = validated.model_dump()

                # Re-validate with the ValidationEngine
                report = self.val_engine.validate(repaired_schemas)
                if report["status"] == "success":
                    repair_actions.append(f"Successfully repaired all schemas on attempt {attempt}.")
                    return {
                        "repaired": True,
                        "repair_actions": repair_actions,
                        "repaired_schemas": repaired_schemas
                    }
                else:
                    current_schemas = repaired_schemas
                    errors = report["errors"]
                    repair_actions.append(f"Attempt {attempt} completed but left {len(errors)} errors.")

            except Exception as e:
                err_msg = f"Attempt {attempt} failed during LLM call: {str(e)}"
                print(f"[Repair Engine] {err_msg}")
                repair_actions.append(err_msg)

        return {
            "repaired": False,
            "repair_actions": repair_actions,
            "repaired_schemas": current_schemas
        }
