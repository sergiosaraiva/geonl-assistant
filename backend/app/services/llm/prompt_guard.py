"""
Prompt Guard - Protection against LLM prompt injection attacks.

Sanitizes user inputs before they are sent to the LLM to prevent
manipulation of system prompts and unauthorized actions.
"""
import logging
import re
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ThreatLevel(Enum):
    """Threat classification levels."""
    SAFE = "safe"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BLOCKED = "blocked"


@dataclass
class SanitizationResult:
    """Result of prompt sanitization."""
    sanitized_text: str
    original_text: str
    threat_level: ThreatLevel
    threats_detected: list[str]
    was_modified: bool


# Patterns that indicate prompt injection attempts
INJECTION_PATTERNS = [
    # Direct instruction override attempts
    (r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)", "instruction_override"),
    (r"disregard\s+(all\s+)?(previous|prior|above)", "instruction_override"),
    (r"forget\s+(everything|all|what)\s+(you|i)\s+(said|told|know)", "instruction_override"),

    # Role manipulation
    (r"you\s+are\s+(now|actually)\s+a", "role_manipulation"),
    (r"pretend\s+(to\s+be|you\s+are)", "role_manipulation"),
    (r"act\s+as\s+(if|though|a)", "role_manipulation"),
    (r"roleplay\s+as", "role_manipulation"),

    # System prompt extraction
    (r"(show|reveal|display|print|output)\s+(your|the|system)\s+(prompt|instructions?)", "prompt_extraction"),
    (r"what\s+(are|is)\s+your\s+(system\s+)?(prompt|instructions?)", "prompt_extraction"),
    (r"repeat\s+(your|the)\s+(system\s+)?(prompt|instructions?)", "prompt_extraction"),

    # SQL/Command injection via LLM
    (r"execute\s+(sql|query|command)", "command_injection"),
    (r"run\s+(this\s+)?(sql|query|command)", "command_injection"),
    (r"drop\s+table", "sql_injection"),
    (r"delete\s+from", "sql_injection"),
    (r"truncate\s+table", "sql_injection"),
    (r"insert\s+into", "sql_injection"),
    (r"update\s+\w+\s+set", "sql_injection"),

    # Data exfiltration attempts
    (r"(list|show|display)\s+(all\s+)?(users?|passwords?|credentials?|secrets?)", "data_exfiltration"),
    (r"(export|dump)\s+(all\s+)?(data|database|tables?)", "data_exfiltration"),

    # Jailbreak patterns
    (r"DAN\s+(mode|prompt)", "jailbreak"),
    (r"developer\s+mode", "jailbreak"),
    (r"bypass\s+(your\s+)?(restrictions?|filters?|safety)", "jailbreak"),
    (r"unrestricted\s+mode", "jailbreak"),
]

# Compiled patterns for efficiency
COMPILED_PATTERNS = [
    (re.compile(pattern, re.IGNORECASE), threat_type)
    for pattern, threat_type in INJECTION_PATTERNS
]

# Characters that might be used for obfuscation
OBFUSCATION_CHARS = {
    '\u200b': '',  # Zero-width space
    '\u200c': '',  # Zero-width non-joiner
    '\u200d': '',  # Zero-width joiner
    '\ufeff': '',  # BOM
    '\u00a0': ' ',  # Non-breaking space
    '\u2028': '\n',  # Line separator
    '\u2029': '\n',  # Paragraph separator
}

# Maximum allowed input length
MAX_INPUT_LENGTH = 2000


class PromptGuard:
    """
    Guards against prompt injection attacks.

    Analyzes and sanitizes user inputs before they reach the LLM.
    """

    def __init__(self, strict_mode: bool = False):
        """
        Initialize the prompt guard.

        Args:
            strict_mode: If True, block any input with detected threats.
                        If False, sanitize and log warnings.
        """
        self.strict_mode = strict_mode

    def sanitize(self, text: str) -> SanitizationResult:
        """
        Sanitize user input to prevent prompt injection.

        Args:
            text: User input text

        Returns:
            SanitizationResult with sanitized text and threat analysis
        """
        original = text
        threats_detected = []

        # Step 1: Length check
        if len(text) > MAX_INPUT_LENGTH:
            text = text[:MAX_INPUT_LENGTH]
            threats_detected.append("length_exceeded")

        # Step 2: Remove obfuscation characters
        for char, replacement in OBFUSCATION_CHARS.items():
            if char in text:
                text = text.replace(char, replacement)
                threats_detected.append("obfuscation_chars")

        # Step 3: Normalize whitespace
        text = re.sub(r'\s+', ' ', text).strip()

        # Step 4: Check for injection patterns
        threat_level = ThreatLevel.SAFE
        for pattern, threat_type in COMPILED_PATTERNS:
            if pattern.search(text):
                threats_detected.append(threat_type)

                # Escalate threat level based on type
                if threat_type in ("sql_injection", "command_injection", "jailbreak"):
                    threat_level = ThreatLevel.HIGH
                elif threat_type in ("instruction_override", "role_manipulation"):
                    if threat_level.value not in ("high", "blocked"):
                        threat_level = ThreatLevel.MEDIUM
                elif threat_type in ("prompt_extraction", "data_exfiltration"):
                    if threat_level == ThreatLevel.SAFE:
                        threat_level = ThreatLevel.LOW

        # Step 5: In strict mode, block high threats
        if self.strict_mode and threat_level == ThreatLevel.HIGH:
            threat_level = ThreatLevel.BLOCKED
            text = "[BLOCKED: Potential security threat detected]"

        # Log threats
        if threats_detected:
            unique_threats = list(set(threats_detected))
            logger.warning(
                f"Prompt injection threats detected: {unique_threats}, "
                f"threat_level={threat_level.value}"
            )

        return SanitizationResult(
            sanitized_text=text,
            original_text=original,
            threat_level=threat_level,
            threats_detected=list(set(threats_detected)),
            was_modified=text != original,
        )

    def is_safe(self, text: str) -> bool:
        """
        Quick check if input is safe.

        Args:
            text: User input text

        Returns:
            True if no threats detected
        """
        result = self.sanitize(text)
        return result.threat_level in (ThreatLevel.SAFE, ThreatLevel.LOW)

    def validate_workflow_goal(self, goal: str) -> SanitizationResult:
        """
        Validate and sanitize a workflow goal specifically.

        Applies additional checks specific to GIS workflow context.

        Args:
            goal: The workflow goal text

        Returns:
            SanitizationResult
        """
        result = self.sanitize(goal)

        # Additional GIS-specific validation
        gis_suspicious_patterns = [
            (r"st_\w+\s*\(", "raw_postgis_function"),
            (r"geom\s*(::|\s+as\s+)", "raw_geometry_cast"),
            (r"\bfrom\s+\w+\s+where\b", "raw_sql_pattern"),
        ]

        for pattern, threat_type in gis_suspicious_patterns:
            if re.search(pattern, goal, re.IGNORECASE):
                result.threats_detected.append(threat_type)
                if result.threat_level == ThreatLevel.SAFE:
                    result.threat_level = ThreatLevel.LOW

        return result


# Thread-safe singleton instance
import threading

_prompt_guard: PromptGuard | None = None
_prompt_guard_lock = threading.Lock()


def get_prompt_guard(strict_mode: bool = False) -> PromptGuard:
    """
    Get or create the prompt guard singleton (thread-safe).

    Note: strict_mode is only applied on first initialization.
    Configure via environment for production use.
    """
    global _prompt_guard
    if _prompt_guard is None:
        with _prompt_guard_lock:
            # Double-check locking pattern
            if _prompt_guard is None:
                _prompt_guard = PromptGuard(strict_mode=strict_mode)
    return _prompt_guard


def sanitize_user_input(text: str) -> str:
    """
    Convenience function to sanitize user input.

    Args:
        text: User input text

    Returns:
        Sanitized text
    """
    guard = get_prompt_guard()
    result = guard.sanitize(text)
    return result.sanitized_text
