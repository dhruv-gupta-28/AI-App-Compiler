from pydantic import BaseModel, Field
from typing import List, Optional

# Stage 1: Intent Schema
class IntentSchema(BaseModel):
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

# Stage 2: System Design Schema
class FieldSchema(BaseModel):
    name: str
    type: str  # text, integer, boolean, float, date, relation
    is_nullable: bool = True
    is_required: bool = False
    is_unique: bool = False
    related_to: Optional[str] = None  # name of the target entity if relation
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

class SystemDesignSchema(BaseModel):
    entities: List[EntitySchema]
    roles: List[str]
    flows: List[FlowSchema]
    modules: List[str] = Field(default_factory=list)
    permissions: List[PermissionSchema] = Field(default_factory=list)

# Stage 3 & 4: Technical Schemas
class FormFieldSchema(BaseModel):
    name: str
    label: str
    type: str  # text, number, email, date, checkbox, select
    required: bool = True
    options: List[str] = Field(default_factory=list) # Options if type is select

class UIComponentSchema(BaseModel):
    id: Optional[str] = None
    type: str  # table, form, stats_card, chart, button
    title: str
    entity: Optional[str] = None  # DB table/entity it is linked to
    api_endpoint: Optional[str] = None  # API endpoint it calls
    fields: List[FormFieldSchema] = Field(default_factory=list)  # Used for form components
    columns: List[str] = Field(default_factory=list)  # Used for table components
    metric_field: Optional[str] = None  # Used for stats_card components
    chart_type: Optional[str] = None  # bar, line, pie (used for chart components)

class UIPageSchema(BaseModel):
    name: str
    route: str
    layout: str = "sidebar"  # sidebar, centered, fullwidth
    allowed_roles: List[str] = Field(default_factory=list)  # empty means public
    components: List[UIComponentSchema]

class UISchema(BaseModel):
    pages: List[UIPageSchema]
    components: List[UIComponentSchema] = Field(default_factory=list)
    navigation: List[str] = Field(default_factory=list)

class BodyFieldSchema(BaseModel):
    name: str
    type: str  # text, integer, boolean, float, datetime

class APIEndpointSchema(BaseModel):
    path: str
    method: str  # GET, POST, PUT, DELETE
    description: str
    request_body: List[BodyFieldSchema] = Field(default_factory=list)
    response_body: List[BodyFieldSchema] = Field(default_factory=list)
    auth_required: bool = True
    allowed_roles: List[str] = Field(default_factory=list)
    operation: str  # list, create, read, update, delete, custom
    target_table: Optional[str] = None  # The database table this endpoint operates on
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

class DBSchema(BaseModel):
    tables: List[DBTableSchema]

class RoleSchema(BaseModel):
    name: str
    permissions: List[PermissionSchema]

class AuthSchema(BaseModel):
    roles: List[RoleSchema]
    permissions: List[PermissionSchema] = Field(default_factory=list)

class GeneratedSchemas(BaseModel):
    ui_schema: UISchema
    api_schema: APISchema
    db_schema: DBSchema
    auth_schema: AuthSchema