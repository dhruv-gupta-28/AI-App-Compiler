from pipeline.intent_extractor import IntentExtractor
from pipeline.system_designer import SystemDesigner

extractor = IntentExtractor()
designer = SystemDesigner()

intent = extractor.extract(
    "Build a CRM with login, contacts, dashboard and role-based access"
)

design = designer.design(intent)

print(design)