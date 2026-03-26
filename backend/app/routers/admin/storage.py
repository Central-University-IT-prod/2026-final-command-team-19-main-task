"""
Admin storage router:
  POST /api/v1/admin/images/upload — upload an image to S3, returns {"url": "..."}
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.models.admin import Admin
from app.services.admin_auth import require_admin
from app.services.s3 import upload_image

router = APIRouter(tags=["admin"])

_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
_MAX_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post("/images/upload", status_code=201)
async def upload_image_endpoint(
    file: UploadFile,
    _admin: Admin = Depends(require_admin),
):
    """Upload an image to S3 and return its public URL."""
    if file.content_type not in _ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported media type. Allowed: {', '.join(sorted(_ALLOWED_TYPES))}",
        )

    data = await file.read()
    if len(data) > _MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the 10 MB limit",
        )

    url = await upload_image(data, file.filename or "upload", file.content_type)
    return {"url": url}
