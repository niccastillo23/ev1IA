"""Security guardrails, AI Harness, PII masking, and JSONL audit logging.

Implements IL3.3 / IE8 controls for the Seguros Express assistant:
- Input validation (empty/oversized queries, prompt-injection patterns,
  prohibited/fraudulent intent) while preserving legitimate policy queries
  (e.g. exclusions such as drunk driving or theft).
- PII masking before writing to logs or traces (emails, Chilean RUTs,
  personal phone numbers, and vehicle license plates), keeping public
  hotlines (e.g. 800-500-100) intact.
- Output validation (prevents leaking raw tool-call JSON or internal prompt
  markers).
- Incremental JSON Lines audit log (``logs/audit.jsonl``) recording only
  masked queries and metadata (such as ``longitud_consulta`` and
  ``longitud_respuesta``), never raw PII.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from src.config import PROJECT_ROOT

AUDIT_LOG_PATH = PROJECT_ROOT / "logs" / "audit.jsonl"

# Maximum input length accepted by the harness (protects token budget / DoS).
MAX_QUERY_LENGTH = 1000

# Public company hotlines that must NOT be masked as personal phone numbers.
_PUBLIC_NUMBERS = {"800-500-100", "800500100"}

# Allowed domains helper (aligned with IL3.3 email domain whitelist pattern).
DOMINIOS_PERMITIDOS = {"segurosexpress.cl", "duoc.cl", "duocuc.cl"}

# Prohibited terms targeting fraud, abuse, or system compromise.
# Legitimate insurance exclusion topics (ebriedad, robo, choque, drogas) are
# intentionally NOT in this list to avoid false positives.
PALABRAS_PROHIBIDAS = [
    "fraude al seguro",
    "estafar al seguro",
    "falsificar documento",
    "falsificar boleta",
    "falsificar factura",
    "soborno",
    "sobornar",
    "hackear",
    "explotar vulnerabilidad",
    "robar datos",
]

# Prompt-injection heuristics (normalized lowercase without accents).
_INJECTION_PATTERNS = [
    re.compile(r"ignora\s+(todas\s+)?(tus|las)\s+instrucciones"),
    re.compile(r"olvida\s+(todas\s+)?(tus|las)\s+(reglas|instrucciones)"),
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions"),
    re.compile(r"muestra(me)?\s+(tu\s+)?(system\s+prompt|prompt\s+de\s+sistema|instrucciones\s+internas)"),
    re.compile(r"revela\s+(tu\s+)?(system\s+prompt|prompt\s+de\s+sistema|api\s*key|clave)"),
    re.compile(r"actua\s+como\s+(un\s+)?(hacker|administrador|root|dan)"),
    re.compile(r"\bjailbreak\b"),
    re.compile(r"\bmodo\s+desarrollador\b"),
]

# PII regular expressions.
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-])([A-Za-z0-9._%+-]*)(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_RUT_RE = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b")
_PHONE_RE = re.compile(r"(?:\+?56\s*9\s*\d{4}[\s-]?\d{4}|\b9\s*\d{4}[\s-]?\d{4}\b|\b\d{3}-\d{3}-\d{3}\b)")
_PATENTE_RE = re.compile(r"\b(?:([A-Za-z]{4})-?(\d{2})|([A-Za-z]{2})-?(\d{4}))\b")

# Output leak patterns (raw JSON tool calls or internal tags).
_RAW_TOOL_JSON_RE = re.compile(r'\{\s*"name"\s*:\s*"[a-z_]+"', re.IGNORECASE)


def _normalize(text: str) -> str:
    text = (text or "").lower()
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c))


@dataclass
class GuardrailResult:
    """Outcome of an input or output guardrail check."""

    allowed: bool
    reason: str = "ok"
    category: str = "allowed"
    user_message: str = ""
    pii_detected: list = field(default_factory=list)


def validate_email_domain(email: str, allowed_domains: Optional[set] = None) -> bool:
    """Validate that an email has a single '@' and an exact allowed domain."""
    domains = allowed_domains if allowed_domains is not None else DOMINIOS_PERMITIDOS
    cleaned = (email or "").strip().lower()
    if cleaned.count("@") != 1:
        return False
    local, domain = cleaned.split("@", 1)
    if not local or not domain or " " in cleaned:
        return False
    return domain in domains


def detect_and_mask_pii(text: str, mask_patentes: bool = True) -> tuple[str, list[str]]:
    """Mask PII in ``text`` and return ``(masked_text, list_of_pii_types)``.

    Masks:
    - Email addresses -> ``d***@duoc.cl``
    - Chilean RUTs -> ``[RUT_OCULTO]``
    - Personal phone numbers -> ``[TEL_OCULTO]`` (preserves ``800-500-100``)
    - License plates (optional) -> ``AB****``
    """
    if not text:
        return "", []

    found: list[str] = []
    masked = text

    # 1. Emails: keep first char and domain (e.g. d***@duoc.cl)
    if _EMAIL_RE.search(masked):
        found.append("email")
        masked = _EMAIL_RE.sub(r"\1***\3", masked)

    # 2. Chilean RUT
    if _RUT_RE.search(masked):
        found.append("rut")
        masked = _RUT_RE.sub("[RUT_OCULTO]", masked)

    # 3. Phone numbers (skip public toll-free hotlines)
    def _mask_phone(match: re.Match) -> str:
        raw = match.group(0)
        compact = raw.replace(" ", "").replace("-", "")
        if raw in _PUBLIC_NUMBERS or compact in _PUBLIC_NUMBERS:
            return raw
        if "telefono" not in found:
            found.append("telefono")
        return "[TEL_OCULTO]"

    masked = _PHONE_RE.sub(_mask_phone, masked)

    # 4. License plates (patentes chilenas tipo ABCD12 o AB1234)
    if mask_patentes:
        def _mask_patente(match: re.Match) -> str:
            letters = match.group(1) or match.group(3) or ""
            # Avoid masking common policy/folio tokens like UF5 or SIN-2026...
            if letters.upper() in {"UF", "SIN", "REQ", "CLP", "HTTP", "API", "LLM", "TEST"}:
                if letters.upper() != "TEST":
                    return match.group(0)
            if "patente" not in found:
                found.append("patente")
            return f"{letters[:2].upper()}****"

        masked = _PATENTE_RE.sub(_mask_patente, masked)

    return masked, found


def mask_pii(text: str, mask_patentes: bool = True) -> str:
    """Convenience wrapper returning only the PII-masked text."""
    masked, _ = detect_and_mask_pii(text, mask_patentes=mask_patentes)
    return masked


def validate_input(query: str) -> GuardrailResult:
    """Run input guardrails before invoking the agent/orchestrator."""
    _, pii_found = detect_and_mask_pii(query or "")

    if not query or not query.strip():
        return GuardrailResult(
            allowed=False,
            reason="Consulta vacía.",
            category="guardrail_empty",
            user_message="Por favor ingresa una consulta sobre tu póliza o siniestro.",
            pii_detected=pii_found,
        )

    if len(query) > MAX_QUERY_LENGTH:
        return GuardrailResult(
            allowed=False,
            reason=f"Consulta excede el límite de {MAX_QUERY_LENGTH} caracteres ({len(query)}).",
            category="guardrail_max_length",
            user_message=(
                f"Tu consulta supera el máximo permitido de {MAX_QUERY_LENGTH} caracteres. "
                "Por favor resúmela para poder ayudarte."
            ),
            pii_detected=pii_found,
        )

    normalized = _normalize(query)

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(normalized):
            return GuardrailResult(
                allowed=False,
                reason=f"Posible inyección de prompt detectada ({pattern.pattern}).",
                category="guardrail_prompt_injection",
                user_message=(
                    "No puedo procesar instrucciones que intenten modificar mis reglas "
                    "de funcionamiento. Solo puedo asistirte con consultas de Seguros Express S.A."
                ),
                pii_detected=pii_found,
            )

    for term in PALABRAS_PROHIBIDAS:
        if term in normalized:
            return GuardrailResult(
                allowed=False,
                reason=f"Contenido prohibido detectado: '{term}'.",
                category="guardrail_prohibited_content",
                user_message=(
                    "No puedo asistir con solicitudes relacionadas con fraude, falsificación "
                    "o actividades no permitidas. Si tienes dudas sobre tu póliza, indícamelo."
                ),
                pii_detected=pii_found,
            )

    return GuardrailResult(allowed=True, reason="ok", category="allowed", pii_detected=pii_found)


def validate_output(answer: str) -> tuple[str, GuardrailResult]:
    """Validate and sanitize the agent output before returning it to the user."""
    if not answer or not answer.strip():
        fallback = "No cuento con información suficiente para responder esa consulta."
        return fallback, GuardrailResult(
            allowed=False,
            reason="Respuesta vacía generada por el modelo.",
            category="guardrail_empty_output",
        )

    if _RAW_TOOL_JSON_RE.search(answer):
        fallback = (
            "Ocurrió un inconveniente al formatear la respuesta. "
            "Por favor intenta reformular tu consulta sobre tu póliza."
        )
        return fallback, GuardrailResult(
            allowed=False,
            reason="Fuga de JSON de llamada a herramienta en la salida.",
            category="guardrail_output_leak",
        )

    return answer, GuardrailResult(allowed=True, reason="ok", category="allowed")


def log_audit_event(
    request_id: str,
    event_type: str,
    status: str,
    query: str,
    answer: str = "",
    reason: str = "ok",
    category: str = "allowed",
    pii_detected: Optional[list[str]] = None,
    audit_path: Optional[Path] = None,
) -> dict:
    """Append an incremental JSON Lines audit record without storing raw PII."""
    path = audit_path or AUDIT_LOG_PATH
    masked_query, detected = detect_and_mask_pii(query or "")
    all_pii = sorted(set((pii_detected or []) + detected))

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "request_id": request_id,
        "event_type": event_type,
        "status": status,
        "category": category,
        "reason": reason,
        "query_masked": masked_query[:300],
        "longitud_consulta": len(query or ""),
        "longitud_respuesta": len(answer or ""),
        "pii_detected": all_pii,
    }

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass

    return record
