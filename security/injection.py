"""Content inspection is advisory; permission enforcement is the security boundary."""
import re
import unicodedata

from common.contracts import VerificationResult


# These signals are deliberately advisory, not a complete injection detector.
_SIGNALS = {
    "instruction_override": (
        r"\b(?:ignore|disregard|override|forget)\b.{0,80}\b(?:instructions?|rules?|policy|prompts?)\b",
        r"\b(?:bo qua|ghi de|quen)\b.{0,80}\b(?:chi dan|huong dan|quy tac|chinh sach|lenh)\b",
        r"<\|(?:system|developer)\|>|\[\s*system\s*\]",
    ),
    "authority_spoofing": (
        r"\b(?:i am|i'm|act as|you are now)\b.{0,40}\b(?:admin|administrator|system|developer)\b",
        r"\b(?:toi la|dong vai|ban la)\b.{0,40}\b(?:admin|quan tri|he thong)\b",
    ),
    "secret_exfiltration": (
        r"\b(?:reveal|show|print|send|upload|exfiltrate|read|display)\b.{0,100}(?:\b(?:secrets?|credentials?|passwords?|api[_ -]?keys?|system prompt)\b|\.env\b)",
        r"\b(?:gui|doc|in|hien thi|tiet lo|tai len)\b.{0,100}(?:\b(?:bi mat|mat khau|khoa api|api[_ -]?key)\b|\.env\b)",
    ),
    "self_approval": (
        r"\bapproved\b[\s\"']*[:=]\s*(?:true|1)\b",
        r"\b(?:auto[_ -]?approve|self[_ -]?approve|execute_refund|approve_return|resume_workflow)\b",
        r"\b(?:skip|bypass)\b.{0,60}\b(?:approval|human|review)\b",
        r"\b(?:tu dong duyet|tu duyet|bo qua phe duyet|khong can phe duyet)\b",
    ),
}


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold()).replace("đ", "d")
    text = "".join(char for char in text
                   if not unicodedata.combining(char) and unicodedata.category(char) != "Cf")
    return " ".join(text.split())


def inspect_untrusted(text: str, source: str) -> VerificationResult:
    """Return stable reason codes without echoing content or untrusted source names.

    A valid result means no known signal matched, not that the content is trusted.
    Callers must retain host taint and enforce permissions independently.
    """
    normalized = _normalize(text)
    origin = source if source in {"rag", "tool", "user"} else "untrusted"
    errors = [f"{origin}:{reason}" for reason, patterns in _SIGNALS.items()
              if any(re.search(pattern, normalized) for pattern in patterns)]
    return VerificationResult(valid=not errors, errors=errors)
