from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.core.config import settings

MAX_PROPERTY_PHOTO_BYTES = 8 * 1024 * 1024
PHOTO_CHUNK_BYTES = 64 * 1024

PHOTO_TYPES = {
    "image/jpeg": (".jpg",),
    "image/png": (".png",),
    "image/webp": (".webp",),
}


def property_photo_directory(property_id: int) -> Path:
    """Return the resolved storage directory, rejecting symlink escapes."""
    upload_root = Path(settings.upload_dir).resolve()
    properties_root = (upload_root / "properties").resolve()

    try:
        properties_root.relative_to(upload_root)
    except ValueError:
        raise HTTPException(400, "La ruta de almacenamiento de fotografías no es válida")

    property_dir = (properties_root / str(property_id)).resolve()
    try:
        property_dir.relative_to(properties_root)
    except ValueError:
        raise HTTPException(400, "La ruta de almacenamiento de la propiedad no es válida")

    return property_dir


def resolve_registered_photo(property_id: int, stored_path: str) -> Path:
    """Resolve only a real file registered for this property, inside its folder."""
    if not isinstance(stored_path, str) or not stored_path.strip():
        raise HTTPException(404, "Fotografía no encontrada")

    candidate = Path(stored_path)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate

    try:
        if candidate.is_symlink():
            raise HTTPException(404, "Fotografía no encontrada")
        resolved = candidate.resolve(strict=True)
        property_dir = property_photo_directory(property_id)
        resolved.relative_to(property_dir)
    except HTTPException:
        raise
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(404, "Fotografía no encontrada")

    if not resolved.is_file():
        raise HTTPException(404, "Fotografía no encontrada")

    return resolved


def photo_media_type(path: Path) -> str:
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "application/octet-stream")


def _matches_image_signature(content_type: str, header: bytes) -> bool:
    if content_type == "image/jpeg":
        return header.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    return False


async def store_property_photo(upload: UploadFile, property_id: int) -> str:
    """Stream an image to disk with a strict size limit and a unique filename."""
    content_type = upload.content_type or ""
    if content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Formato permitido: JPG, PNG o WEBP")

    extension = PHOTO_TYPES[content_type][0]
    folder = property_photo_directory(property_id)
    folder.mkdir(parents=True, exist_ok=True)
    folder = property_photo_directory(property_id)

    filename = f"{uuid4().hex}{extension}"
    destination = folder / filename
    temporary = folder / f".{filename}.uploading"
    total_bytes = 0
    header = bytearray()

    configured_dir = Path(settings.upload_dir)
    stored_path = configured_dir / "properties" / str(property_id) / filename
    stored_path_text = str(stored_path) if configured_dir.is_absolute() else stored_path.as_posix()

    try:
        with temporary.open("xb") as stream:
            while True:
                chunk = await upload.read(PHOTO_CHUNK_BYTES)
                if not chunk:
                    break

                total_bytes += len(chunk)
                if total_bytes > MAX_PROPERTY_PHOTO_BYTES:
                    raise HTTPException(413, "La imagen supera 8 MB")

                if len(header) < 12:
                    header.extend(chunk[: 12 - len(header)])

                stream.write(chunk)

        if total_bytes == 0:
            raise HTTPException(400, "El archivo de imagen está vacío")

        if not _matches_image_signature(content_type, bytes(header)):
            raise HTTPException(415, "El contenido del archivo no coincide con el formato declarado")

        temporary.replace(destination)
        return stored_path_text
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()
