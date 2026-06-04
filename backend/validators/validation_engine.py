from typing import Dict, Any, List
from pydantic import ValidationError
from schemas.contracts import GeneratedSchemas
from validators.consistency import validate_schemas


class ValidationEngine:

    def validate(self, schemas: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 5 Validation Engine.
        Returns: {"status": "success" | "failed", "errors": List[str], "warnings": List[str]}
        """
        errors = []
        warnings = []

        # 1. Syntactic & Pydantic Schema Validation
        try:
            GeneratedSchemas.model_validate(schemas)
        except ValidationError as e:
            for err in e.errors():
                loc_path = " -> ".join([str(loc) for loc in err["loc"]])
                errors.append(f"[SCHEMA] Field at '{loc_path}' failed validation: {err['msg']}")

        # 2. Semantic Cross-Layer Consistency Validation
        try:
            consistency_errors = validate_schemas(schemas)
            for err in consistency_errors:
                msg = f"[{err['category'].upper()}] - {err['message']}"
                if err["severity"] == "error":
                    errors.append(msg)
                else:
                    warnings.append(msg)
        except Exception as e:
            errors.append(f"[SYSTEM] Unexpected consistency validation error: {str(e)}")

        status = "failed" if errors else "success"

        return {
            "status": status,
            "errors": errors,
            "warnings": warnings
        }
