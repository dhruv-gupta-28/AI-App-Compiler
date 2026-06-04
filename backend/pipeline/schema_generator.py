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
1. ui_schema: Define pages, route, layout, allowed_roles, and components (forms, tables, stats cards, charts, buttons). Make sure form components list form fields in their `props`, and table components list columns in their `props`.
2. api_schema: Define API endpoints with path, method, description, request_body, response_body, auth_required, allowed_roles, operation, target_table, and logic.
3. db_schema: Define database tables and columns mapping to SQLite types (TEXT, INTEGER, REAL, BOOLEAN, DATETIME). Setup primary keys and foreign keys.
4. auth_schema: Define roles and resources/actions permissions.

Ensure cross-layer consistency:
- If a UI component calls an api_endpoint (e.g. "/api/contacts" with method "POST"), that exact path and method MUST exist in the api_schema.
- If an API endpoint operates on target_table, that exact table name MUST exist in the db_schema, and the request/response bodies must use keys that correspond to columns of that table.
- All roles referenced in UI pages and API endpoints allowed_roles MUST be defined in the auth_schema.

System Design:
{json.dumps(system_design, indent=2)}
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