from pipeline.intent_extractor import IntentExtractor

extractor = IntentExtractor()

result = extractor.extract(
    "Build a CRM with login, contacts, dashboard and role-based access"
)

print(result)