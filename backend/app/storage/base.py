"""StorageService: local disk (default) or S3-compatible object storage. Files are never served directly."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings


class StorageService(Protocol):
    async def save(self, data: bytes, *, suffix: str = "") -> str: ...
    async def read(self, key: str) -> bytes: ...
    async def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise ValueError("Invalid storage key")
        return p

    async def save(self, data: bytes, *, suffix: str = "") -> str:
        key = f"{uuid.uuid4().hex}{suffix}"
        path = self._path(key)
        await asyncio.to_thread(path.write_bytes, data)
        path.chmod(0o600)
        return key

    async def read(self, key: str) -> bytes:
        return await asyncio.to_thread(self._path(key).read_bytes)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._path(key).unlink, True)


class S3Storage:  # pragma: no cover - exercised only with real S3/MinIO credentials
    """S3-compatible storage (AWS S3, Cloudflare R2, MinIO). Requires `uv sync --extra s3`."""

    def __init__(self, bucket: str, endpoint_url: str | None = None, region: str | None = None) -> None:
        import boto3

        self.bucket = bucket
        self.client = boto3.client("s3", endpoint_url=endpoint_url, region_name=region)

    async def save(self, data: bytes, *, suffix: str = "") -> str:
        key = f"resumes/{uuid.uuid4().hex}{suffix}"
        await asyncio.to_thread(
            self.client.put_object, Bucket=self.bucket, Key=key, Body=data, ServerSideEncryption="AES256"
        )
        return key

    async def read(self, key: str) -> bytes:
        obj = await asyncio.to_thread(self.client.get_object, Bucket=self.bucket, Key=key)
        return obj["Body"].read()  # type: ignore[no-any-return]

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=key)


_storage: StorageService | None = None


def get_storage() -> StorageService:
    global _storage
    if _storage is None:
        s = get_settings()
        if s.storage_backend == "s3":
            if not s.s3_bucket:
                raise RuntimeError("STORAGE_BACKEND=s3 requires S3_BUCKET")
            _storage = S3Storage(s.s3_bucket, s.s3_endpoint_url, s.s3_region)
        else:
            _storage = LocalStorage(s.storage_dir)
    return _storage


def reset_storage() -> None:
    global _storage
    _storage = None
