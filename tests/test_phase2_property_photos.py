from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.dependencies import current_user
from app.models.entities import AuditEvent, Role
from app.routers import admin as admin_router


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"test-image-data"


class FakeSession:
    def __init__(self, prop):
        self.prop = prop
        self.events = []
        self.commit_count = 0

    async def get(self, model, object_id):
        if object_id == self.prop.id:
            return self.prop
        return None

    async def scalar(self, statement):
        return self.prop

    def add(self, value):
        if isinstance(value, AuditEvent):
            self.events.append(value)

    async def commit(self):
        self.commit_count += 1

    async def rollback(self):
        return None

    async def refresh(self, value):
        return None


@pytest.fixture
def photo_client(tmp_path, monkeypatch):
    monkeypatch.setattr(admin_router, "settings", admin_router.settings)
    from app.services import property_photos

    monkeypatch.setattr(property_photos.settings, "upload_dir", str(tmp_path / "uploads"))

    prop = SimpleNamespace(id=1, photos=[], owner_id=5, is_active=True)
    session = FakeSession(prop)
    owner = SimpleNamespace(id=5, role=Role.OWNER)
    actor = SimpleNamespace(id=1, role=Role.ADMIN)

    app = FastAPI()
    app.include_router(admin_router.router)

    async def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[current_user] = lambda: owner
    app.dependency_overrides[admin_router.admin] = lambda: actor

    with TestClient(app) as client:
        yield client, prop, session, owner, actor, property_photos

    app.dependency_overrides.clear()


def test_upload_uses_unique_names_and_audits_each_photo(photo_client):
    client, prop, session, _, _, _ = photo_client

    first = client.post(
        "/api/properties/1/photos",
        files={"file": ("front.png", PNG_BYTES, "image/png")},
    )
    second = client.post(
        "/api/properties/1/photos",
        files={"file": ("front.png", PNG_BYTES, "image/png")},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert len(prop.photos) == 2
    assert Path(prop.photos[0]).name != Path(prop.photos[1]).name
    assert all(Path(item).is_file() for item in prop.photos)
    assert [event.action for event in session.events] == [
        "property.photo_uploaded",
        "property.photo_uploaded",
    ]


def test_upload_rejects_mime_content_mismatch(photo_client):
    client, prop, session, _, _, _ = photo_client

    response = client.post(
        "/api/properties/1/photos",
        files={"file": ("fake.png", b"not-an-image", "image/png")},
    )

    assert response.status_code == 415
    assert prop.photos == []
    assert session.events == []


def test_upload_enforces_eight_megabyte_limit(photo_client):
    client, prop, session, _, _, _ = photo_client
    oversized = b"\x89PNG\r\n\x1a\n" + (b"x" * (8 * 1024 * 1024))

    response = client.post(
        "/api/properties/1/photos",
        files={"file": ("large.png", oversized, "image/png")},
    )

    assert response.status_code == 413
    assert prop.photos == []
    assert session.events == []


def test_owner_can_view_a_registered_photo(photo_client, tmp_path):
    client, prop, _, _, _, _ = photo_client
    from app.services import property_photos

    folder = property_photos.property_photo_directory(prop.id)
    folder.mkdir(parents=True, exist_ok=True)
    photo = folder / "stored.png"
    photo.write_bytes(PNG_BYTES)
    prop.photos = [str(photo)]

    response = client.get("/api/properties/1/photos/0")

    assert response.status_code == 200
    assert response.content == PNG_BYTES
    assert response.headers["content-type"].startswith("image/png")


def test_tenant_cannot_view_property_photo(photo_client):
    client, _, _, owner, _, _ = photo_client
    owner.role = Role.TENANT

    response = client.get("/api/properties/1/photos/0")

    assert response.status_code == 403


def test_delete_removes_registered_photo_and_audits(photo_client):
    client, prop, session, _, _, _ = photo_client
    from app.services import property_photos

    folder = property_photos.property_photo_directory(prop.id)
    folder.mkdir(parents=True, exist_ok=True)
    photo = folder / "remove.png"
    photo.write_bytes(PNG_BYTES)
    prop.photos = [str(photo)]

    response = client.delete("/api/properties/1/photos/0")

    assert response.status_code == 200
    assert response.json()["photos"] == []
    assert prop.photos == []
    assert not photo.exists()
    assert [event.action for event in session.events] == ["property.photo_deleted"]


def test_delete_rejects_file_outside_property_folder(photo_client, tmp_path):
    client, prop, session, _, _, _ = photo_client
    outside = tmp_path / "outside.png"
    outside.write_bytes(PNG_BYTES)
    prop.photos = [str(outside)]

    response = client.delete("/api/properties/1/photos/0")

    assert response.status_code == 404
    assert outside.is_file()
    assert prop.photos == [str(outside)]
    assert session.events == []


def test_delete_requires_administrator(photo_client):
    client, prop, _, owner, _, _ = photo_client
    from app.services import property_photos

    folder = property_photos.property_photo_directory(prop.id)
    folder.mkdir(parents=True, exist_ok=True)
    photo = folder / "protected.png"
    photo.write_bytes(PNG_BYTES)
    prop.photos = [str(photo)]
    owner.role = Role.OWNER

    # Remove the explicit admin override so the actual role guard is exercised.
    client.app.dependency_overrides.pop(admin_router.admin, None)

    response = client.delete("/api/properties/1/photos/0")

    assert response.status_code == 403
    assert photo.is_file()
