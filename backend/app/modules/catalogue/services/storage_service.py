"""Quarantine-aware local and S3-compatible storage adapters."""

from __future__ import annotations

import os
import shutil
from abc import ABC, abstractmethod
from contextlib import suppress
from pathlib import Path, PurePosixPath
from typing import BinaryIO
from uuid import uuid4

from app.core.config import get_settings


class StorageError(RuntimeError):
    """Raised when an object cannot be stored safely."""


class StorageService(ABC):
    @abstractmethod
    def store(self, source: BinaryIO, key: str) -> None: ...

    @abstractmethod
    def open(self, key: str) -> BinaryIO: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def move(self, source_key: str, destination_key: str) -> None: ...

    def store_path(self, source_path: Path, key: str) -> None:
        with source_path.open("rb") as source:
            self.store(source, key)

    @abstractmethod
    def health_status(self) -> str: ...


def _safe_key(key: str) -> PurePosixPath:
    path = PurePosixPath(key)
    if path.is_absolute() or not path.parts or any(part in {"", ".", ".."} for part in path.parts):
        raise StorageError("Storage key is invalid")
    if "\\" in key or "\x00" in key:
        raise StorageError("Storage key is invalid")
    return path


def _local_root() -> Path:
    configured = get_settings().storage_root
    if configured:
        return Path(configured).expanduser().resolve()
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "CHIETA" / "DataLab" / "files"


class LocalStorageService(StorageService):
    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or _local_root()).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        with suppress(OSError):
            self.root.chmod(0o700)

    def _path(self, key: str) -> Path:
        safe = _safe_key(key)
        path = (self.root / Path(*safe.parts)).resolve()
        if self.root not in path.parents:
            raise StorageError("Storage key escapes the configured root")
        return path

    def store(self, source: BinaryIO, key: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with suppress(OSError):
            path.parent.chmod(0o700)
        temporary = path.with_name(f".tmp-{uuid4().hex}.writing")
        try:
            with temporary.open("wb") as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
                target.flush()
                os.fsync(target.fileno())
            with suppress(OSError):
                temporary.chmod(0o600)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def open(self, key: str) -> BinaryIO:
        return self._path(key).open("rb")

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def move(self, source_key: str, destination_key: str) -> None:
        source = self._path(source_key)
        destination = self._path(destination_key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.replace(source, destination)

    def health_status(self) -> str:
        return (
            "available"
            if self.root.is_dir() and os.access(self.root, os.R_OK | os.W_OK)
            else "unavailable"
        )


class S3StorageService(StorageService):
    def __init__(self) -> None:
        import boto3
        from botocore.config import Config

        settings = get_settings()
        if not settings.s3_bucket or not settings.s3_region:
            raise StorageError("S3 storage is missing its bucket or region")
        options: dict[str, object] = {
            "service_name": "s3",
            "region_name": settings.s3_region,
            "endpoint_url": settings.s3_endpoint_url,
            "config": Config(
                connect_timeout=3,
                read_timeout=10,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        }
        if settings.s3_access_key_id and settings.s3_secret_access_key:
            options["aws_access_key_id"] = settings.s3_access_key_id.get_secret_value()
            options["aws_secret_access_key"] = settings.s3_secret_access_key.get_secret_value()
        self.client = boto3.client(**options)
        self.bucket = settings.s3_bucket

    def store(self, source: BinaryIO, key: str) -> None:
        safe = str(_safe_key(key))
        self.client.upload_fileobj(
            source,
            self.bucket,
            safe,
            ExtraArgs={"ServerSideEncryption": "AES256"},
        )

    def open(self, key: str) -> BinaryIO:
        response = self.client.get_object(Bucket=self.bucket, Key=str(_safe_key(key)))
        return response["Body"]

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.client.head_object(Bucket=self.bucket, Key=str(_safe_key(key)))
            return True
        except ClientError as exc:
            if exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                return False
            raise StorageError("S3 storage availability could not be checked") from exc

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=str(_safe_key(key)))

    def move(self, source_key: str, destination_key: str) -> None:
        source = str(_safe_key(source_key))
        destination = str(_safe_key(destination_key))
        self.client.copy_object(
            Bucket=self.bucket,
            Key=destination,
            CopySource={"Bucket": self.bucket, "Key": source},
            ServerSideEncryption="AES256",
        )
        self.client.delete_object(Bucket=self.bucket, Key=source)

    def health_status(self) -> str:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except Exception as exc:
            raise StorageError("Configured object storage is unavailable") from exc
        return "available"


def get_storage_service() -> StorageService:
    if get_settings().storage_backend == "s3":
        return S3StorageService()
    return LocalStorageService()
