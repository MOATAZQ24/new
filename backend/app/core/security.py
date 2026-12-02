# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, List
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy.orm import Session
from fastapi import Request, Response, HTTPException, Depends, status

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, UserSession, CompanyMembership, UserRole, Role

ph = PasswordHasher()


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return ph.verify(hashed, password)
    except Exception:
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(64)


def hash_session_token(raw_token: str) -> str:
    """Compute SHA-256 digest of a session token for database persistence."""
    digest = hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def create_session(
    db: Session, user_id: uuid.UUID, request: Request, response: Response
) -> UserSession:
    raw_token = generate_session_token()
    token_hash = hash_session_token(raw_token)
    expires_at = datetime.utcnow() + timedelta(hours=settings.SESSION_EXPIRE_HOURS)

    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "unknown")

    session = UserSession(
        user_id=user_id,
        session_token=token_hash,
        expires_at=expires_at,
        ip_address=ip,
        user_agent=ua,
        is_active=True,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    # Expose raw token only in-memory for the login response; DB holds only SHA-256 hash
    session._raw_token = raw_token

    # Set secure HttpOnly session cookie
    response.set_cookie(
        key="session_token",
        value=raw_token,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        max_age=settings.SESSION_EXPIRE_HOURS * 3600,
        path="/",
    )

    return session


def invalidate_session(db: Session, token: str, response: Response):
    token_hash = hash_session_token(token)
    sessions = (
        db.query(UserSession)
        .filter(UserSession.session_token.in_([token_hash, token]))
        .all()
    )
    if sessions:
        for s in sessions:
            s.is_active = False
        db.commit()

    response.delete_cookie(
        key="session_token",
        path="/",
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
    )


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User:
    # Accept HttpOnly Cookie or Authorization: Bearer header only (URL ?token= disabled)
    token = request.cookies.get("session_token")
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="غير مسجل الدخول (Not authenticated)",
        )

    now = datetime.utcnow()
    token_hash = hash_session_token(token)
    session = (
        db.query(UserSession)
        .filter(
            UserSession.session_token == token_hash,
            UserSession.is_active == True,
            UserSession.expires_at > now,
        )
        .first()
    )

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="جلسة العمل منتهية أو غير صالحة (Invalid or expired session)",
        )

    user = db.query(User).filter(User.id == session.user_id).first()
    if not user or user.account_status != "Active" or getattr(user, "is_deleted", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="حساب المستخدم غير مفعّل أو معطل (User account is not active)",
        )

    if user.locked_until and user.locked_until > now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="تم قفل الحساب مؤقتاً لتكرار محاولات الدخول الخاطئة (Account locked)",
        )

    return user


def get_user_roles(user: User, db: Session, company_id: Optional[uuid.UUID] = None) -> List[str]:
    """Retrieve all role names assigned to the user, strictly adhering to company membership context."""
    if user.is_superadmin:
        return ["Super Admin", "Company Admin", "IT Manager", "IT Technician", "Employee", "Auditor"]
    
    if company_id:
        membership = (
            db.query(CompanyMembership)
            .filter(
                CompanyMembership.user_id == user.id,
                CompanyMembership.company_id == company_id,
                CompanyMembership.status == "Active",
            )
            .first()
        )
        if membership and membership.role:
            return [membership.role.name]
        return ["Employee"]

    user_roles = db.query(UserRole).filter(UserRole.user_id == user.id).all()
    role_ids = [ur.role_id for ur in user_roles]
    if role_ids:
        db_roles = db.query(Role).filter(Role.id.in_(role_ids)).all()
        return [r.name for r in db_roles]

    return ["Employee"]


def get_user_company_id(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Get active company_id from X-Company-ID header, query param, or user default membership."""
    header_cid = request.headers.get("X-Company-ID")
    query_cid = request.query_params.get("company_id")
    if header_cid and query_cid and not user.is_superadmin:
        try:
            if uuid.UUID(header_cid) != uuid.UUID(query_cid):
                raise HTTPException(status_code=403, detail="معرف الشركة لا يطابق نطاق العمل الحالي")
        except ValueError:
            raise HTTPException(status_code=400, detail="معرف الشركة غير صالح")
    company_id_str = header_cid or query_cid

    if company_id_str:
        try:
            cid = uuid.UUID(company_id_str)
        except ValueError:
            raise HTTPException(status_code=400, detail="معرف الشركة غير صالح")

        # Super admin can access any company
        if user.is_superadmin:
            return cid

        # Verify company membership
        membership = (
            db.query(CompanyMembership)
            .filter(
                CompanyMembership.user_id == user.id,
                CompanyMembership.company_id == cid,
                CompanyMembership.status == "Active",
            )
            .first()
        )
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ليس لديك صلاحية الوصول إلى هذه الشركة (Access denied to this company)",
            )
        return cid

    # Find default membership
    membership = (
        db.query(CompanyMembership)
        .filter(CompanyMembership.user_id == user.id, CompanyMembership.is_default == True,
                CompanyMembership.status == "Active")
        .first()
    )
    if not membership:
        membership = (
            db.query(CompanyMembership)
            .filter(CompanyMembership.user_id == user.id, CompanyMembership.status == "Active")
            .first()
        )

    if not membership:
        if user.is_superadmin:
            # Return first company
            from app.models.company import Company
            c = db.query(Company).first()
            if c:
                return c.id
        raise HTTPException(status_code=400, detail="المستخدم لا ينتمي لأي شركة")

    return membership.company_id


def resolve_company_scope(
    current_user: User,
    active_cid: uuid.UUID,
    requested_cid: Optional[uuid.UUID] = None,
) -> uuid.UUID:
    """Safely resolve target company ID. Non-SuperAdmins are strictly locked to their active_cid context."""
    if requested_cid and requested_cid != active_cid and not current_user.is_superadmin:
        raise HTTPException(status_code=403, detail="ليس لديك صلاحية خارج نطاق الشركة الحالية")
    return requested_cid or active_cid


def validate_company_fk(
    db: Session,
    model,
    record_id: Optional[uuid.UUID],
    target_cid: uuid.UUID,
    label: str = "السجل المرتبط",
    pk_attr: str = "id",
):
    """Ensure an optional foreign key target exists and belongs to the target company."""
    if not record_id:
        return None
    pk_col = getattr(model, pk_attr)
    row = db.query(model).filter(pk_col == record_id, model.company_id == target_cid).first()
    if not row:
        raise HTTPException(status_code=400, detail=f"{label} غير موجود أو لا ينتمي لهذه المنشأة")
    return row


def require_role(allowed_roles: List[str]):
    """Ensure current user has at least one of the allowed roles, taking company-specific roles into account."""
    def role_checker(
        request: Request,
        user: User = Depends(get_current_user),
        active_cid: uuid.UUID = Depends(get_user_company_id),
        db: Session = Depends(get_db),
    ) -> User:
        if user.is_superadmin:
            return user

        user_roles = get_user_roles(user, db, company_id=active_cid)
        if not any(role in allowed_roles for role in user_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ليس لديك الصلاحيات الكافية لتنفيذ هذا الإجراء (Insufficient permissions)",
            )
        return user

    return role_checker
