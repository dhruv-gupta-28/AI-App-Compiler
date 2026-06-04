from pydantic import BaseModel, Field
from typing import List, Optional, Any

# Pydantic models for Stage 1 & 2
class Intent(BaseModel):
    app_name: str
    app_description: str
    app_type: str
    features: List[str]
    roles: List[str]
    entities: List[str]
    business_requirements: List[str]
    constraints: List[str]
    integrations: List[str]
    clarification_needed: bool
    assumptions: List[str]
    clarifications_needed: List[str]

class FieldSchema(BaseModel):
    name: str
    type: str  # text, integer, boolean, float, date, relation
    is_nullable: bool = True
    is_required: bool = False
    is_unique: bool = False
    related_to: Optional[str] = None
    description: str = ""

class EntitySchema(BaseModel):
    name: str
    fields: List[FieldSchema]

class FlowSchema(BaseModel):
    name: str
    description: str
    steps: List[str]
    involved_roles: List[str]

class PermissionSchema(BaseModel):
    resource: str
    actions: List[str]  # create, read, update, delete, execute

class SystemDesign(BaseModel):
    entities: List[EntitySchema]
    roles: List[str]
    flows: List[FlowSchema]
    modules: List[str] = Field(default_factory=list)
    permissions: List[PermissionSchema] = Field(default_factory=list)

# Stage 3 Technical Schemas
class FormFieldSchema(BaseModel):
    name: str
    label: str
    type: str  # text, number, email, date, checkbox, select
    required: bool = True
    options: List[str] = Field(default_factory=list)

class UIComponentSchema(BaseModel):
    id: Optional[str] = None
    type: str  # table, form, stats_card, chart, button
    title: str
    entity: Optional[str] = None
    api_endpoint: Optional[str] = None
    fields: List[FormFieldSchema] = Field(default_factory=list)
    columns: List[str] = Field(default_factory=list)
    metric_field: Optional[str] = None
    chart_type: Optional[str] = None

class UIPageSchema(BaseModel):
    name: str
    route: str
    layout: str = "sidebar"
    allowed_roles: List[str] = Field(default_factory=list)
    components: List[UIComponentSchema]

class UISchema(BaseModel):
    pages: List[UIPageSchema]
    components: List[UIComponentSchema] = Field(default_factory=list)
    navigation: List[str] = Field(default_factory=list)

class BodyFieldSchema(BaseModel):
    name: str
    type: str

class APIEndpointSchema(BaseModel):
    path: str
    method: str  # GET, POST, PUT, DELETE
    description: str
    request_body: List[BodyFieldSchema] = Field(default_factory=list)
    response_body: List[BodyFieldSchema] = Field(default_factory=list)
    auth_required: bool = True
    allowed_roles: List[str] = Field(default_factory=list)
    operation: str
    target_table: Optional[str] = None
    logic: str = ""

class APISchema(BaseModel):
    endpoints: List[APIEndpointSchema]

class DBColumnSchema(BaseModel):
    name: str
    type: str  # TEXT, INTEGER, REAL, BOOLEAN, DATETIME
    is_primary_key: bool = False
    is_foreign_key: bool = False
    references_table: Optional[str] = None
    is_nullable: bool = True
    is_unique: bool = False

class DBTableSchema(BaseModel):
    name: str
    columns: List[DBColumnSchema]

class DatabaseSchema(BaseModel):
    tables: List[DBTableSchema]

class RoleSchema(BaseModel):
    name: str
    permissions: List[PermissionSchema]

class AuthSchema(BaseModel):
    roles: List[RoleSchema]
    permissions: List[PermissionSchema] = Field(default_factory=list)

class PremiumGatingRule(BaseModel):
    feature_name: str
    allowed_roles: List[str]
    requires_premium: bool = True

class OwnershipRule(BaseModel):
    entity: str
    owner_field: str = "owner_id"
    enforce_ownership: bool = True

class WorkflowConstraint(BaseModel):
    flow_name: str
    constraint_description: str

class BusinessRules(BaseModel):
    premium_access_rules: List[PremiumGatingRule] = Field(default_factory=list)
    ownership_rules: List[OwnershipRule] = Field(default_factory=list)
    workflow_constraints: List[WorkflowConstraint] = Field(default_factory=list)

# Combined outputs
class GeneratedSchemas(BaseModel):
    ui_schema: UISchema
    api_schema: APISchema
    db_schema: DatabaseSchema
    auth_schema: AuthSchema
    business_rules: BusinessRules

class ValidationReport(BaseModel):
    status: str  # success | failed
    errors: List[str]
    warnings: List[str]

class RepairReport(BaseModel):
    repair_actions: List[str]
    repaired: bool
    repaired_schemas: GeneratedSchemas