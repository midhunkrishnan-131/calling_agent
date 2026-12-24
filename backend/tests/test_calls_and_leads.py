"""Call records, recordings and interested leads."""

import pytest

from app.services.lead_detection import suggest_lead


@pytest.mark.parametrize(
    "said, expected",
    [
        ("I am interested, send me the details", "interested"),
        ("Enikku interest undu", "interested"),
        ("എനിക്ക് താൽപ്പര്യമുണ്ട്", "interested"),
        ("No thanks, I am not interested", "not_interested"),
        ("Venda, vilikkanda", "not_interested"),
        ("താൽപ്പര്യമില്ല", "not_interested"),
        ("What time is it?", ""),
    ],
)
def test_lead_suggestion_from_caller_words(said, expected):
    assert suggest_lead([{"role": "user", "content": said}])[0] == expected


def test_only_the_caller_counts():
    assert suggest_lead([{"role": "assistant", "content": "Are you interested?"}]) == ("", "")


def test_recording_upload_playback_and_leads(client):
    created = client.post(
        "/api/v1/calls",
        data={"phone": "+910000000001", "contact_name": "Test", "lead_status": "interested"},
        files={"recording": ("..\\..\\evil.mp3", b"ID3fake-audio", "audio/mpeg")},
    )
    # The test client overrides the signed-in user but CSRF is part of it, so none is needed.
    assert created.status_code == 201, created.text
    call = created.json()["call"]
    assert call["has_recording"] is True
    audio = client.get(f"/api/v1/calls/{call['call_id']}/recording")
    assert audio.status_code == 200 and audio.content == b"ID3fake-audio"
    assert audio.headers["content-type"].startswith("audio/mpeg")
    assert call["call_id"] in [c["call_id"] for c in client.get("/api/v1/calls?leads=true").json()["calls"]]

    client.patch(f"/api/v1/calls/{call['call_id']}", json={"lead_status": "not_interested"})
    assert call["call_id"] not in [c["call_id"] for c in client.get("/api/v1/calls?leads=true").json()["calls"]]

    bad = client.post("/api/v1/calls", data={"phone": "1"}, files={"recording": ("a.exe", b"x", "audio/mpeg")})
    assert bad.status_code == 400
    assert client.delete(f"/api/v1/calls/{call['call_id']}").status_code == 200
    assert client.get(f"/api/v1/calls/{call['call_id']}/recording").status_code == 404


def test_sarvam_call_is_saved_and_admin_choice_survives_redelivery(client):
    base = "/api/v1/integrations/sarvam/webhooks"
    assert client.post(f"{base}/on-start", json={"interaction_id": "lead-1", "caller_number": "+910000000002"}).status_code == 200
    end = {
        "interaction_id": "lead-1", "status": "completed", "duration": 42,
        "interaction_transcript": [
            {"role": "assistant", "content": "Would you like to join?"},
            {"role": "user", "content": "Yes, I want to join"},
        ],
    }
    assert client.post(f"{base}/on-end", json=end).status_code == 200
    saved = next(c for c in client.get("/api/v1/calls?leads=true").json()["calls"] if c["external_id"] == "lead-1")
    assert saved["phone"] == "+910000000002" and saved["lead_set_by"] == "diya"
    assert saved["transcript"][1]["content"] == "Yes, I want to join"

    client.patch(f"/api/v1/calls/{saved['call_id']}", json={"lead_status": "converted"})
    client.post(f"{base}/on-end", json={**end, "status": "connected"})
    again = next(c for c in client.get("/api/v1/calls").json()["calls"] if c["external_id"] == "lead-1")
    assert again["lead_status"] == "converted"


def test_viewer_cannot_see_calls():
    from fastapi.testclient import TestClient
    from datetime import datetime, timezone
    from app.auth.rbac import get_current_user
    from app.main import create_app
    from app.repositories.auth_repository import AdminAccount

    now = datetime.now(timezone.utc)
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: AdminAccount(
        "v", "viewer", "v@local.test", "x", "viewer", True, now, now
    )
    with TestClient(app) as viewer:
        assert viewer.get("/api/v1/calls").status_code == 403
