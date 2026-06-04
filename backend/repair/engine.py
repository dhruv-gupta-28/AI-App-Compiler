import os
import json
from dotenv import load_dotenv
from google import genai
from pydantic import ValidationError
from schemas.contracts import GeneratedSchemas
from validators.consistency import validate_schemas

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


class RepairEngine:

    def repair(self, intent_data: dict, system_design: dict, schemas: dict, errors: list, max_attempts: int = 3) -> dict:
        """
        Runs a targeted repair loop to fix consistency mismatches in the schemas.
        """
        current_schemas = schemas
        current_errors = errors

        for attempt in range(1, max_attempts + 1):
            print(f"[Repair Engine] Repair Attempt {attempt}/{max_attempts}...")

            error_details = ""
            for idx, err in enumerate(current_errors):
                error_details += f"{idx+1}. [{err['category'].upper()}] ({err['severity'].upper()}) - {err['message']}\n"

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

Return ONLY the corrected JSON conforming to the GeneratedSchemas contract. Do not include explanations.
"""
            try:
                from pipeline.utils import generate_content_with_retry
                response = generate_content_with_retry(
                    client=client,
                    model="gemini-3.5-flash",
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

                # Re-validate
                new_errors = validate_schemas(repaired_schemas)
                critical_errors = [e for e in new_errors if e["severity"] == "error"]

                if not critical_errors:
                    print(f"[Repair Engine] Successfully repaired schemas on attempt {attempt}!")
                    return {
                        "success": True,
                        "repaired_schemas": repaired_schemas,
                        "attempts": attempt,
                        "errors": new_errors
                    }
                else:
                    current_schemas = repaired_schemas
                    current_errors = new_errors

            except Exception as e:
                print(f"[Repair Engine] Error during repair generation: {str(e)}")

        return {
            "success": False,
            "repaired_schemas": current_schemas,
            "attempts": max_attempts,
            "errors": current_errors
        }
