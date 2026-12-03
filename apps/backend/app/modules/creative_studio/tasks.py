"""
Celery Background Tasks for Creative Studio Asset Processing & Variant Generation.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy import select, text

from app.core.celery_app import celery_app
from app.core.database import create_worker_session_factory
from app.modules.creative_studio.brand_service import (
    load_private_creative_object,
    store_private_creative_object,
)
from app.modules.creative_studio.media_processor import resize_png_bytes
from app.modules.creative_studio.models import CreativeBrandAsset


async def _process_brand_asset_variants_async(
    organization_id: str, asset_id: str
) -> dict[str, Any]:
    engine, session_factory = create_worker_session_factory()
    try:
        async with session_factory() as db:
            org_uuid = uuid.UUID(organization_id)
            asset_uuid = uuid.UUID(asset_id)
            await db.execute(
                text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                {"org_id": str(org_uuid)},
            )
            asset = (
                await db.execute(
                    select(CreativeBrandAsset).where(
                        CreativeBrandAsset.id == asset_uuid,
                        CreativeBrandAsset.organization_id == org_uuid,
                        CreativeBrandAsset.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
            if asset is None:
                return {"status": "NOT_FOUND", "asset_id": asset_id}

            if asset.mime_type != "image/png":
                return {
                    "status": "SKIPPED_NON_PNG",
                    "asset_id": asset_id,
                    "mime_type": asset.mime_type,
                }

            raw = await load_private_creative_object(
                asset.storage_key, expected_size=asset.file_size_bytes
            )
            if not raw:
                return {"status": "SOURCE_UNAVAILABLE", "asset_id": asset_id}

            variants = dict(asset.optimized_variants_json or {})
            w = asset.width or 800
            h = asset.height or 800
            th_800 = max(64, int(round((h / max(1, w)) * 800)))
            preview_bytes = resize_png_bytes(raw, target_width=800, target_height=th_800)
            if preview_bytes:
                p_key = f"creative-studio/brand-assets/{org_uuid}/{asset_uuid}/v{asset.current_version_number}_preview800.png"
                await store_private_creative_object(p_key, preview_bytes, mime_type="image/png")
                variants["preview_800"] = {"mime_type": "image/png", "storage_key": p_key}
                asset.optimized_variants_json = variants
                await db.commit()
                return {
                    "status": "GENERATED",
                    "asset_id": asset_id,
                    "variants": list(variants.keys()),
                }
            return {"status": "SKIPPED_UNSUPPORTED_PNG", "asset_id": asset_id}
    finally:
        await engine.dispose()


@celery_app.task(name="app.modules.creative_studio.tasks.process_brand_asset_variants_task")
def process_brand_asset_variants_task(organization_id: str, asset_id: str) -> dict[str, Any]:
    """Generates non-destructive preview variants in S3 for uploaded PNG brand assets."""
    return asyncio.run(_process_brand_asset_variants_async(organization_id, asset_id))
