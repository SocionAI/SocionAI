"""Public and authoring contracts for the text-only CMS blog."""

from datetime import datetime
from typing import Annotated

from pydantic import ConfigDict, Field, StringConstraints

from app.common.schemas import BaseSchema

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"

ParagraphText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]


class BlogDraftInput(BaseSchema):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    paragraphs: list[ParagraphText] = Field(min_length=1, max_length=50)


class BlogDraftDTO(BlogDraftInput):
    slug: str
    version: int


class BlogPostSummary(BaseSchema):
    slug: str
    title: str
    summary: str
    published_at: datetime


class BlogPostDetail(BlogPostSummary):
    paragraphs: list[str]
