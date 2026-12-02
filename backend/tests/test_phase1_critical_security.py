# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Phase 1 Critical Security Regression Tests.

Verifies:
1. URL-based ?token= session authentication is disabled (401).
2. Session tokens are persisted ONLY as SHA-256 hashes (sha256:...) and safely invalidated on logout.
3. Server-side upload magic-byte verification blocks spoofed PNG/PDF/WebM payloads and accepts valid ones.
4. CSRF Origin middleware blocks cross-site cookie-authenticated mutations (403) and sets security headers.
5. Password-reset rate limiting enforces 429 even on short/malformed tokens and when ip_address is None.
6. Production config validation blocks insecure SESSION_COOKIE_SECURE=False.
"""

import os
import sys
import uuid
from types import SimpleNamespace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi import HTTPException, Response
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import Settings
from app.core.database import SessionLocal, init_db
from app.core.security import create_session, hash_session_token, get_current_user, get_user_company_id
from app.models.user import User, UserSession
from app.services import recovery_service


def test_phase1_critical_security():
    init_db()
    db = SessionLocal()
    client = TestClient(app)
    created_session_ids = []
    uploaded_paths = []
    try:
        admin = db.query(User).filter(User.is_superadmin == True).first()  # noqa: E712
        assert admin is not None, "Seeded Super Admin required"

        # 1. Create session -> verify DB stores SHA-256 hash only (never plaintext)
        fake_req = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={"user-agent": "pytest-security"})
        fake_resp = Response()
        sess = create_session(db, admin.id, fake_req, fake_resp)
        created_session_ids.append(sess.id)
        raw_token = getattr(sess, "_raw_token", None)
        assert raw_token and len(raw_token) >= 40, "Raw token must be generated in memory"

        db.expire_all()
        stored = db.query(UserSession).filter(UserSession.id == sess.id).first()
        assert stored is not None
        assert stored.session_token.startswith("sha256:"), f"Expected sha256 hash, got {stored.session_token[:16]}"
        assert stored.session_token == hash_session_token(raw_token)
        assert raw_token not in stored.session_token

        # 2. Verify URL query ?token= is REJECTED (401), while Bearer and Cookie SUCCEED (200)
        r_url = client.get(f"/api/v1/auth/me?token={raw_token}")
        assert r_url.status_code == 401, f"URL ?token= must be rejected, got {r_url.status_code}"

        r_bearer = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {raw_token}"})
        assert r_bearer.status_code == 200, f"Bearer auth failed: {r_bearer.text}"
        assert r_bearer.headers.get("X-Content-Type-Options") == "nosniff"
        assert r_bearer.headers.get("X-Frame-Options") == "DENY"

        r_cookie = client.get("/api/v1/auth/me", cookies={"session_token": raw_token})
        assert r_cookie.status_code == 200, f"Cookie auth failed: {r_cookie.text}"

        # 3. CSRF Origin Protection: cross-site Origin with cookie mutation must be blocked (403)
        r_csrf_bad = client.post(
            "/api/v1/auth/logout",
            cookies={"session_token": raw_token},
            headers={"Origin": "https://evil-attacker.example.com"},
        )
        assert r_csrf_bad.status_code == 403, f"Cross-site CSRF must return 403, got {r_csrf_bad.status_code}"

        # Valid origin logout succeeds and safely invalidates hashed session
        r_logout = client.post(
            "/api/v1/auth/logout",
            cookies={"session_token": raw_token},
            headers={"Origin": "http://localhost:3000"},
        )
        assert r_logout.status_code == 200, f"Valid logout failed: {r_logout.text}"

        # Re-using invalidated token must fail (401)
        r_after_logout = client.get("/api/v1/auth/me", cookies={"session_token": raw_token})
        assert r_after_logout.status_code == 401, "Invalidated session must be rejected"

        # 4. Upload magic-byte verification (attachments + voice notes)
        cid = admin.company_memberships[0].company_id if admin.company_memberships else uuid.uuid4()
        app.dependency_overrides[get_current_user] = lambda: admin
        app.dependency_overrides[get_user_company_id] = lambda: cid

        # Spoofed HTML as .png -> 400
        r_bad_png = client.post(
            "/api/v1/tasks/attachment-upload",
            files={"file": ("evil.png", b"<script>alert(1)</script>", "image/png")},
        )
        assert r_bad_png.status_code == 400, f"Spoofed PNG should be 400, got {r_bad_png.status_code}"

        # Spoofed EXE as .pdf -> 400
        r_bad_pdf = client.post(
            "/api/v1/tasks/attachment-upload",
            files={"file": ("report.pdf", b"MZ\x90\x00\x03\x00\x00\x00", "application/pdf")},
        )
        assert r_bad_pdf.status_code == 400, f"Spoofed PDF should be 400, got {r_bad_pdf.status_code}"

        # Valid PNG magic bytes -> 200
        valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        r_ok_png = client.post(
            "/api/v1/tasks/attachment-upload",
            files={"file": ("valid.png", valid_png, "image/png")},
        )
        assert r_ok_png.status_code == 200, f"Valid PNG failed: {r_ok_png.text}"
        att_fn = r_ok_png.json()["data"]["filename"]
        uploaded_paths.append(
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "task_attachments", str(cid), att_fn))
        )

        # Spoofed voice .webm -> 400
        r_bad_voice = client.post(
            "/api/v1/tasks/voice-upload",
            files={"file": ("fake.webm", b"not-an-audio-file", "audio/webm")},
            data={"duration": "5"},
        )
        assert r_bad_voice.status_code == 400, f"Spoofed WebM should be 400, got {r_bad_voice.status_code}"

        # Valid WebM EBML header -> 200
        r_ok_voice = client.post(
            "/api/v1/tasks/voice-upload",
            files={"file": ("ok.webm", b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01", "audio/webm")},
            data={"duration": "5"},
        )
        assert r_ok_voice.status_code == 200, f"Valid WebM failed: {r_ok_voice.text}"
        v_fn = r_ok_voice.json()["data"]["filename"]
        uploaded_paths.append(
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "voice_tasks", str(cid), v_fn))
        )

        # 5. Password-reset rate limiting (even with ip_address=None and short tokens)
        recovery_service._RATE_LIMIT_STORE.clear()
        hit_429 = False
        for _ in range(12):
            try:
                recovery_service.verify_reset_token(db=db, raw_token="short", ip_address=None)
            except HTTPException as exc:
                if exc.status_code == 429:
                    hit_429 = True
                    break
        assert hit_429, "Password reset verify_reset_token must enforce 429 rate limit even with short tokens / None IP"
        recovery_service._RATE_LIMIT_STORE.clear()

        # 6. Production config validation rejects SESSION_COOKIE_SECURE=False
        bad_prod = Settings(
            ENVIRONMENT="production",
            SECRET_KEY="a" * 64,
            SESSION_COOKIE_SECURE=False,
        )
        try:
            bad_prod.validate_production_security()
            assert False, "Expected RuntimeError for SESSION_COOKIE_SECURE=False in production"
        except RuntimeError:
            pass

        print("ALL PHASE 1 CRITICAL SECURITY TESTS PASSED!")
    finally:
        app.dependency_overrides.clear()
        for sid in created_session_ids:
            db.query(UserSession).filter(UserSession.id == sid).delete()
        db.commit()
        db.close()
        for p in uploaded_paths:
            if os.path.isfile(p):
                os.remove(p)


if __name__ == "__main__":
    test_phase1_critical_security()
