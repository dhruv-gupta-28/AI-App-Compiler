from pipeline.intent_extractor import IntentExtractor
from pipeline.system_designer import SystemDesigner
from pipeline.schema_generator import SchemaGenerator

extractor = IntentExtractor()
designer = SystemDesigner()
generator = SchemaGenerator()

intent = extractor.extract(
    "Build a CRM with login, contacts, dashboard and role-based access"
)

design = designer.design(intent)

schemas = generator.generate(design)

print("\nFINAL OUTPUT:\n")
print(schemas)