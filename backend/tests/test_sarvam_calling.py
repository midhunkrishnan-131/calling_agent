"""Placing calls and fetching recordings, against a fake Sarvam. Nothing is dialled."""

import json
from datetime import datetime, timezone

import httpx
import pytest

from app.api.routes.calls import get_platform_client
from app.core.config import Settings, get_settings
from app.integrations.sarvam.platform import SarvamPlatformClient, SarvamPlatformError, normalise_phone
from app.repositories.call_repository import SQLiteCallRecordRepository
from app.repositories.sqlite_db import SQLiteDatabase
from app.services.call_service import CallService

CONFIG = dict(
    sarvam_api_key="test-key", sarvam_org_id="org", sarvam_workspace_id="ws", sarvam_app_id="app",
    sarvam_campaign_id="camp", sarvam_outbound_enabled=True,
)


class FakeSarvam:
    def __init__(self):
        self.requests = []
        self.recording_ready = True
        self.item = {
            "interaction_id": "20261224/abc", "user_contact": "+919876500000", "user_identifier": "Meera",
            "duration_in_seconds": 30, "start_datetime": "2026-12-24T05:00:00",
            "channel_direction": "outbound",
            "original_transcript": [{"role": "agent", "text": "Hello"}, {"role": "user", "text": "I am interested"}],
        }

    def __call__(self, request):
        self.requests.append(request)
        assert request.headers["X-API-Key"] == "test-key"
        path = request.url.path
        if path.endswith("/interactions"):
            offset = int(request.url.params["offset"])
            return httpx.Response(200, json={"items": [self.item][offset:], "total": 1})
        if "/recordings/" in path:
            return httpx.Response(200, content=b"RIFFaudio") if self.recording_ready else httpx.Response(404)
        return httpx.Response(200, json={"status": "processing"})


def _client(fake):
    return SarvamPlatformClient(Settings(**CONFIG), transport=httpx.MockTransport(fake))


@pytest.fixture
def service(tmp_path):
    return CallService(SQLiteCallRecordRepository(SQLiteDatabase(tmp_path / "c.db")), tmp_path / "rec")


def test_phone_numbers():
    assert normalise_phone("98765 00000") == "+919876500000"
    for bad in ("123", "call me", "+91"):
        with pytest.raises(SarvamPlatformError):
            normalise_phone(bad)


def test_sync_saves_call_transcript_recording_and_lead(service):
    fake = FakeSarvam()
    fake.recording_ready = False
    assert service.sync_from_sarvam(_client(fake), 7) == {"calls": 1, "recordings": 0}
    fake.recording_ready = True  # arrives a little later
    assert service.sync_from_sarvam(_client(fake), 7) == {"calls": 0, "recordings": 1}
    assert service.sync_from_sarvam(_client(fake), 7) == {"calls": 0, "recordings": 0}

    (call,) = service.list_calls(leads_only=True)
    assert (call.contact_name, call.phone, call.direction) == ("Meera", "+919876500000", "outgoing")
    assert call.started_at == "2026-12-24T05:00:00+00:00"
    assert call.transcript_json[0] == {"role": "assistant", "content": "Hello"}
    assert service.recording_path(call.call_id).read_bytes() == b"RIFFaudio"
    assert "/recordings/20261224/abc" in str(fake.requests[-2].url)


def test_dialling_over_the_api(client):
    fake = FakeSarvam()
    client.app.dependency_overrides[get_settings] = lambda: Settings(**CONFIG)
    client.app.dependency_overrides[get_platform_client] = lambda: _client(fake)

    accepted = client.post("/api/v1/calls/dial", json={"phone": "9876511111", "contact_name": "Ravi"})
    assert accepted.status_code == 202, accepted.text
    sent = fake.requests[-1]
    assert sent.url.path.endswith("/campaigns/camp/cohorts/stream")
    assert json.loads(sent.content)["users"] == [{"user_phone_number": "+919876511111", "user_identifier": "Ravi"}]

    client.post("/api/v1/calls", data={"phone": "98765 22222", "lead_status": "not_interested"})
    before = len(fake.requests)
    assert client.post("/api/v1/calls/dial", json={"phone": "+919876522222"}).status_code == 409
    assert len(fake.requests) == before


def test_nothing_is_dialled_until_switched_on(client):
    client.app.dependency_overrides[get_platform_client] = lambda: pytest.fail("must not be used")
    client.app.dependency_overrides[get_settings] = lambda: Settings(**{**CONFIG, "sarvam_outbound_enabled": False})
    client.app.dependency_overrides[get_platform_client] = lambda: None
    response = client.post("/api/v1/calls/dial", json={"phone": "9876511111"})
    assert response.status_code == 409 and "SARVAM_OUTBOUND_ENABLED" in response.text
