import os
import json
from dotenv import load_dotenv
from google import genai
from pydantic import ValidationError
from schemas.contracts import SystemDesignSchema

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


class SystemDesigner:

    def design(self, intent_data):
        prompt = f"""
You are a Software Architect.

Convert the provided intent data into a System Design configuration.
You must generate:
1. entities: relational database models (with fields and relationship settings like type="relation" and related_to="TargetEntityName").
2. roles: user authorization roles list.
3. flows: step-by-step user operational workflows.
4. modules: logical code boundaries or functional areas (e.g. "AuthModule", "ContactModule", "BillingModule").
5. permissions: access permissions list linking resources and actions.

Intent Data:
{json.dumps(intent_data, indent=2)}
"""
        try:
            from pipeline.utils import generate_content_with_retry
            response = generate_content_with_retry(
                client=client,
                model="gemini-2.5-flash",
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": SystemDesignSchema,
                    "temperature": 0.0
                }
            )

            text = response.text.strip()
            data = json.loads(text)
            validated = SystemDesignSchema.model_validate(data)
            return validated.model_dump()

        except ValidationError as e:
            return {
                "error": "Schema Validation Failed",
                "details": e.errors(),
                "raw_output": response.text if 'response' in locals() else None
            }
        except Exception as e:
            return {
                "error": "System Design Generation Failed",
                "details": str(e),
                "raw_output": response.text if 'response' in locals() else None
            }