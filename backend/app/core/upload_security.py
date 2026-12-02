# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

"""Server-side file content (magic-byte) validation for uploads.

Prevents extension/Content-Type spoofing (e.g., HTML/JS/EXE renamed to .png or .pdf)
without requiring any external native dependencies.
"""

from fastapi import HTTPException, status

_EXECUTABLE_SIGNATURES = (
    b"MZ",            # Windows PE / EXE / DLL
    b"\x7fELF",       # Linux ELF binary
    b"#!",            # Shell / script shebang
    b"<?php",         # PHP script
    b"<!doctype html",
    b"<html",
    b"<script",
    b"<svg",          # SVG can embed JavaScript
)


def _has_dangerous_prefix(data: bytes) -> bool:
    head_raw = data[:64]
    head_lower = head_raw.lstrip().lower()
    for sig in _EXECUTABLE_SIGNATURES:
        if head_raw.startswith(sig) or head_lower.startswith(sig):
            return True
    return False


def verify_attachment_content(ext: str, content: bytes) -> None:
    """Validate actual file bytes against the claimed extension."""
    ext = (ext or "").lower()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="الملف المرفوع فارغ.")

    if _has_dangerous_prefix(content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="تم رفض الملف: محتوى الملف غير آمن أو لا يتطابق مع نوعه.",
        )

    valid = False
    if ext == ".png":
        valid = content.startswith(b"\x89PNG\r\n\x1a\n")
    elif ext in (".jpg", ".jpeg"):
        valid = content.startswith(b"\xff\xd8\xff")
    elif ext == ".gif":
        valid = content.startswith((b"GIF87a", b"GIF89a"))
    elif ext == ".webp":
        valid = len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    elif ext == ".pdf":
        valid = content.lstrip().startswith(b"%PDF-")
    elif ext in (".zip", ".docx", ".xlsx"):
        # ZIP-based Office Open XML or ZIP archive
        valid = content.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"))
    elif ext in (".doc", ".xls"):
        # Legacy OLE2 Compound Document
        valid = content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    elif ext in (".txt", ".csv"):
        # Reject NUL-byte binaries; require decodable UTF-8 / Latin text
        valid = b"\x00" not in content[:4096]
        if valid:
            try:
                content[:4096].decode("utf-8")
            except UnicodeDecodeError:
                try:
                    content[:4096].decode("cp1256")
                except UnicodeDecodeError:
                    valid = False

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"محتوى الملف الفعلي لا يتطابق مع الامتداد ({ext}). يرجى رفع ملف سليم.",
        )


def verify_audio_content(ext: str, content: bytes) -> None:
    """Validate actual audio container magic bytes for voice recordings."""
    ext = (ext or "").lower()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="الملف الصوتي المرفوع فارغ.")

    if _has_dangerous_prefix(content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="تم رفض الملف الصوتي: المحتوى غير صالح.",
        )

    valid = False
    if ext == ".webm":
        valid = content.startswith(b"\x1a\x45\xdf\xa3")  # EBML / Matroska / WebM
    elif ext == ".ogg":
        valid = content.startswith(b"OggS")
    elif ext == ".wav":
        valid = len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WAVE"
    elif ext in (".m4a", ".mp4"):
        valid = len(content) >= 12 and content[4:8] == b"ftyp"
    elif ext == ".mp3":
        valid = content.startswith(b"ID3") or (len(content) >= 2 and content[0] == 0xFF and (content[1] & 0xE0) == 0xE0)

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"محتوى الملف الصوتي لا يتطابق مع الصيغة المحددة ({ext}).",
        )
