# Pydantic — Complete Technical Reference

Pydantic is the most widely used data validation library for Python. It uses Python type annotations to define data schemas and performs validation at runtime, providing clear error messages when validation fails.

## Core Concepts

- **Schema definition via type annotations**: No separate schema language — use Python types
- **Runtime validation**: Data is validated when a model is instantiated
- **Automatic serialization/deserialization**: Convert between Python objects and JSON/dict
- **IDE support**: Full autocomplete and type checking support

## Installation

```bash
pip install pydantic
pip install pydantic-settings  # for settings management
```

## BaseModel

The foundation of Pydantic. All models inherit from `BaseModel`.

```python
from pydantic import BaseModel
from typing import Optional

class User(BaseModel):
    id: int
    name: str
    email: str
    age: Optional[int] = None
    is_active: bool = True

# Instantiation with validation
user = User(id=1, name="Alice", email="alice@example.com", age=30)
print(user.name)      # "Alice"
print(user.is_active) # True (default)
```

### Validation on instantiation

```python
try:
    User(id="not-an-int", name="Bob", email="bob@test.com")
except ValueError as e:
    print(e)  # Pydantic raises a detailed ValidationError
```

## Field Types

Pydantic supports all standard Python types plus many from `typing`:

```python
from typing import List, Dict, Set, Tuple, Optional, Union, Any
from pydantic import BaseModel
from datetime import datetime, date
from uuid import UUID

class ComplexModel(BaseModel):
    string_field: str
    int_field: int
    float_field: float
    bool_field: bool
    list_field: List[str]
    dict_field: Dict[str, int]
    set_field: Set[str]
    optional_field: Optional[str] = None
    union_field: Union[int, str]
    datetime_field: datetime
    date_field: date
    uuid_field: UUID
    any_field: Any
```

## Field — Metadata and Validation Constraints

Use `Field` to add metadata and validation rules:

```python
from pydantic import BaseModel, Field

class Product(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Product name")
    price: float = Field(..., gt=0, description="Price must be positive")
    quantity: int = Field(default=0, ge=0, le=10000)
    tags: List[str] = Field(default_factory=list)
    sku: str = Field(..., pattern=r"^[A-Z]{3}-[0-9]{4}$")
```

### Field parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `default` | Any | Default value |
| `default_factory` | Callable | Factory for mutable defaults |
| `description` | str | Human-readable description |
| `title` | str | Title for JSON Schema |
| `min_length` | int | Minimum string length |
| `max_length` | int | Maximum string length |
| `pattern` | str | Regex pattern for strings |
| `gt` / `ge` | number | Greater than / greater or equal |
| `lt` / `le` | number | Less than / less or equal |
| `alias` | str | JSON key name |
| `exclude` | bool | Exclude from serialization |

## Validators

### field_validator (Pydantic v2)

```python
from pydantic import BaseModel, field_validator

class UserModel(BaseModel):
    name: str
    email: str
    age: int

    @field_validator("name")
    @classmethod
    def name_must_not_be_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Name cannot be empty or whitespace")
        return value.strip()

    @field_validator("email")
    @classmethod
    def email_must_contain_at(cls, value: str) -> str:
        if "@" not in value:
            raise ValueError("Email must contain '@'")
        return value.lower()

    @field_validator("age")
    @classmethod
    def age_must_be_positive(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Age cannot be negative")
        return value
```

### Validating multiple fields

```python
@field_validator("name", "email", mode="before")
@classmethod
def strip_whitespace(cls, value: str) -> str:
    return value.strip()
```

### model_validator (whole-model validation)

```python
from pydantic import model_validator

class PasswordModel(BaseModel):
    password: str
    confirm_password: str

    @model_validator(mode="after")
    def passwords_match(self) -> "PasswordModel":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self
```

### model_validator mode="before" (raw input)

```python
@model_validator(mode="before")
@classmethod
def convert_string_to_dict(cls, values):
    if isinstance(values, str):
        import json
        return json.loads(values)
    return values
```

## Model Configuration (model_config)

```python
from pydantic import BaseModel
from pydantic.config import ConfigDict

class MyModel(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,   # strip whitespace from strings
        str_to_lower=True,           # convert strings to lowercase
        validate_default=True,       # validate default values too
        populate_by_name=True,       # allow both alias and field name
        frozen=True,                 # make model immutable
        extra="forbid",              # raise error on extra fields
        # extra="allow"              # allow extra fields
        # extra="ignore"             # silently ignore extra fields
    )
    name: str
    email: str
```

### Using aliases

```python
from pydantic import BaseModel, Field

class APIResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: int = Field(alias="userId")
    user_name: str = Field(alias="userName")

# Can instantiate with alias or field name
resp = APIResponse(userId=1, userName="Alice")
resp2 = APIResponse(user_id=1, user_name="Alice")  # works with populate_by_name=True
```

## Nested Models

```python
from pydantic import BaseModel
from typing import List

class Address(BaseModel):
    street: str
    city: str
    country: str
    zip_code: str

class Order(BaseModel):
    product: str
    quantity: int

class User(BaseModel):
    name: str
    email: str
    address: Address          # nested model
    orders: List[Order]       # list of nested models

# Instantiation
user = User(
    name="Alice",
    email="alice@example.com",
    address={"street": "123 Main St", "city": "NYC", "country": "US", "zip_code": "10001"},
    orders=[{"product": "Book", "quantity": 2}],
)
print(user.address.city)  # "NYC"
```

## Serialization

### model_dump() — to dict

```python
user = User(name="Alice", email="alice@example.com")
d = user.model_dump()                          # {"name": "Alice", "email": "alice@example.com"}
d = user.model_dump(exclude={"email"})         # exclude specific fields
d = user.model_dump(include={"name"})          # include only specific fields
d = user.model_dump(by_alias=True)             # use field aliases
d = user.model_dump(exclude_none=True)         # exclude None values
d = user.model_dump(exclude_unset=True)        # exclude fields not explicitly set
```

### model_json() — to JSON string

```python
json_str = user.model_dump_json()
json_str = user.model_dump_json(indent=2)
```

### model_validate() — from dict

```python
data = {"name": "Bob", "email": "bob@example.com"}
user = User.model_validate(data)
```

### model_validate_json() — from JSON string

```python
json_str = '{"name": "Carol", "email": "carol@example.com"}'
user = User.model_validate_json(json_str)
```

## Computed Fields

```python
from pydantic import BaseModel, computed_field

class Rectangle(BaseModel):
    width: float
    height: float

    @computed_field
    @property
    def area(self) -> float:
        return self.width * self.height

rect = Rectangle(width=5.0, height=3.0)
print(rect.area)  # 15.0
```

## Discriminated Unions

```python
from typing import Union, Literal
from pydantic import BaseModel

class Cat(BaseModel):
    type: Literal["cat"]
    meows: int

class Dog(BaseModel):
    type: Literal["dog"]
    barks: int

class Zoo(BaseModel):
    animal: Union[Cat, Dog] = Field(discriminator="type")

zoo = Zoo(animal={"type": "cat", "meows": 5})
print(type(zoo.animal))  # <class 'Cat'>
```

## Pydantic Settings (pydantic-settings)

`BaseSettings` loads configuration from environment variables, `.env` files, and other sources.

```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # These are loaded from environment variables / .env
    api_key: str                           # required — must be in env
    database_url: str = "sqlite:///./db.sqlite3"
    debug: bool = False
    max_connections: int = 100
    allowed_origins: list[str] = ["*"]
    optional_setting: Optional[str] = None

settings = AppSettings()
print(settings.api_key)
```

### Environment variable naming

By default, Pydantic Settings maps field names to environment variables case-insensitively:

```
FIELD_NAME  →  field_name attribute
API_KEY     →  api_key attribute
DATABASE_URL → database_url attribute
```

### Multiple env sources

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),  # multiple files, later overrides earlier
        env_prefix="APP_",               # only load APP_* env vars
        case_sensitive=False,
    )
```

## JSON Schema Generation

```python
import json
print(json.dumps(User.model_json_schema(), indent=2))
```

Output:
```json
{
  "title": "User",
  "type": "object",
  "properties": {
    "name": {"title": "Name", "type": "string"},
    "email": {"title": "Email", "type": "string"}
  },
  "required": ["name", "email"]
}
```

## Custom Types

```python
from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema

class PositiveInt:
    """Custom type that only accepts positive integers."""

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return core_schema.no_info_after_validator_function(
            cls._validate,
            core_schema.int_schema(),
        )

    @classmethod
    def _validate(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Must be positive")
        return value

class Model(BaseModel):
    count: PositiveInt
```

## Error Handling

```python
from pydantic import ValidationError

try:
    User(id="not-int", name="", email="invalid")
except ValidationError as e:
    print(e.error_count())   # number of errors
    print(e.errors())        # list of error dicts
    # Each error: {"type": "...", "loc": (...), "msg": "...", "input": ...}
```

## Pydantic v1 vs v2 Migration

Key changes in Pydantic v2:
- `dict()` → `model_dump()`
- `json()` → `model_dump_json()`
- `parse_obj()` → `model_validate()`
- `parse_raw()` → `model_validate_json()`
- `validator` → `field_validator`
- `root_validator` → `model_validator`
- `class Config` → `model_config = ConfigDict(...)`
