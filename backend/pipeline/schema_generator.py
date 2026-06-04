import os
import json
from dotenv import load_dotenv
from google import genai
from pydantic import ValidationError
from schemas.contracts import GeneratedSchemas

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


class SchemaGenerator:

    def generate(self, system_design):
        prompt = f"""
You are a Senior Software Architect.

Convert the provided system design configuration into a complete and strict set of application schemas:
1. ui_schema: Define pages (with routes, allowed_roles, and component blocks), components (global components list), and navigation (string list of page routes in ordering). Every page component must have a unique `id`.
2. api_schema: Define API endpoints with path, method, description, request_body, response_body, auth_required, allowed_roles, operation, target_table, and logic description.
3. db_schema: Define SQLite relational database tables and columns mapping to type (TEXT, INTEGER, REAL, BOOLEAN, DATETIME). Ensure foreign keys are specified.
4. auth_schema: Define roles list and global permissions list.
5. business_rules: Define premium access rules (feature gating), ownership rules (entities tracking user creator/owner fields), and workflow constraints.

Ensure cross-layer consistency:
- If a UI component calls an api_endpoint, that exact path and method MUST exist in the api_schema.
- If an API endpoint operates on target_table, that exact table name MUST exist in the db_schema, and the request/response bodies must use keys that are columns of that table.
- All roles referenced in UI pages and API endpoints allowed_roles MUST be defined in the auth_schema roles.

System Design:
{json.dumps(system_design, indent=2)}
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
            return validated.model_dump()

        except ValidationError as e:
            return {
                "error": "Schema Validation Failed",
                "details": e.errors(),
                "raw_output": response.text if 'response' in locals() else None
            }
        except Exception as e:
            return {
                "error": "Schema Generation Failed",
                "details": str(e),
                "raw_output": response.text if 'response' in locals() else None
            }