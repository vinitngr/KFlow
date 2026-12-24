"""Our inbound demo registration contract."""
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ToolDemoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=40)
    email: EmailStr = Field(max_length=320)
    courseId: str = Field(min_length=1, max_length=36)
    batchId: str | None = Field(default=None, min_length=1, max_length=36)
    note: str | None = Field(default=None, max_length=300)


class ToolDemoResponse(BaseModel):
    ok: bool = True
    outcome: str
    courseId: str | None = None
    courseTitle: str | None = None
    status: str | None = None
    demoSession: str | None = None
    meetUrl: str | None = None
    message: str
