import os
import json
from dotenv import load_dotenv
from google import genai
from pydantic import ValidationError
from schemas.contracts import IntentSchema

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


class IntentExtractor:

    def extract(self, user_prompt: str):
        prompt = f"""
You are an Intent Extraction Engine. Your task is to analyze the user's software application request and extract structured intent.

If the prompt is vague (e.g. "make a database"), conflicting (e.g. "read-only pages that let anyone edit data"), or incomplete, set "clarification_needed" to true, list the questions that need to be asked under "clarifications_needed", and document any logical assumptions you make to proceed in "assumptions". Otherwise, set "clarification_needed" to false.

Analyze features, user roles, database entities, business requirements (e.g. premium payment gating, analytics), security constraints, and external integrations implied.

User Request:
{user_prompt}
"""
        try:
            from pipeline.utils import generate_content_with_retry
            response = generate_content_with_retry(
                client=client,
                model="gemini-2.5-flash",
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": IntentSchema,
                    "temperature": 0.0
                }
            )

            text = response.text.strip()
            data = json.loads(text)
            validated = IntentSchema.model_validate(data)
            return validated.model_dump()

        except ValidationError as e:
            return {
                "error": "Schema Validation Failed",
                "details": e.errors(),
                "raw_output": response.text if 'response' in locals() else None
            }
        except Exception as e:
            return {
                "error": "Intent Extraction Failed",
                "details": str(e),
                "raw_output": response.text if 'response' in locals() else None
            }