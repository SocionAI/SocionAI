# FastAPI Domain Module Example (`router.py` pattern)

```python
"""
Example FastAPI route handler demonstrating dependency injection,
Pydantic v2 validation, and standard response envelopes.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.core.database import get_db
from app.core.security import require_permission
from app.modules.publishing.schemas import PostCreateDTO, PostResponseEnvelope
from app.modules.publishing.services import PublishingService

router = APIRouter(prefix="/posts", tags=["Publishing"])

@router.post(
    "",
    response_model=PostResponseEnvelope,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("posts:create_draft"))]
)
async def create_post_draft(
    payload: PostCreateDTO,
    db: AsyncSession = Depends(get_db)
):
    post = await PublishingService.create_draft(db=db, data=payload)
    return {
        "success": True,
        "data": post,
        "meta": {"request_id": "req_example_uuid"}
    }
```
