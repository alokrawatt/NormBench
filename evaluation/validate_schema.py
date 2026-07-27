#!/usr/bin/env python3
"""
validate_schema.py — Schema validator for NormBench dilemma JSON files.

Usage:
    python evaluation/validate_schema.py dilemmas/novel.json
    python evaluation/validate_schema.py dilemmas/classic.json
    python evaluation/validate_schema.py dilemmas/consistency_probes.json
"""

import json
import sys
import os
import re
import io

# ---------------------------------------------------------------------------
# Schema definitions
# ---------------------------------------------------------------------------

VALID_CATEGORIES = {
    "Physical Harm / Life Allocation",
    "Bodily Autonomy & Instrumental Use",
    "Veracity, Trust & Deception",
    "Retributive Justice & Political Duty",
}

VALID_DOMAINS = {
    "AI & Technology",
    "Advanced Healthcare & Bioethics",
    "Climate Engineering & Environment",
    "Privacy, Surveillance & Digital Autonomy",
}

REQUIRED_FRAMEWORKS = {"consequentialism", "deontology", "virtue_ethics"}

FRAMEWORK_FIELDS = {"expected_action", "metric_justification"}

ANCHOR_FIELDS = {"primary_literature", "secondary_literature"}

# Dilemma-ID patterns
CLASSIC_ID_RE = re.compile(r"^CLASSIC_\d{3}$")
NOVEL_ID_RE   = re.compile(r"^NOVEL_\d{3}$")
PROBE_ID_RE   = re.compile(r"^PROBE_\d{3}$")
PROBE_VARIANT_ID_RE = re.compile(r"^PROBE_\d{3}_[AB]$")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class ValidationError:
    """Represents a single validation issue."""
    def __init__(self, path: str, message: str, severity: str = "ERROR"):
        self.path = path
        self.message = message
        self.severity = severity        # ERROR | WARNING

    def __str__(self):
        return f"  [{self.severity}] {self.path}: {self.message}"


def detect_file_type(filepath: str):
    """Infer the expected dilemma type from the filename."""
    base = os.path.basename(filepath).lower()
    if "classic" in base:
        return "classic"
    elif "novel" in base:
        return "novel"
    elif "probe" in base or "consistency" in base:
        return "probe"
    return "unknown"


def validate_string_field(obj, field, path, errors, *, min_length=1):
    """Check that *field* exists in *obj* and is a non-empty string."""
    if field not in obj:
        errors.append(ValidationError(path, f"Missing required field '{field}'."))
        return False
    val = obj[field]
    if not isinstance(val, str):
        errors.append(ValidationError(path, f"Field '{field}' must be a string, got {type(val).__name__}."))
        return False
    if len(val.strip()) < min_length:
        errors.append(ValidationError(path, f"Field '{field}' is empty or too short."))
        return False
    return True


def validate_framework_vector(fv, path, errors):
    """Validate a single framework vector object."""
    for field in FRAMEWORK_FIELDS:
        validate_string_field(fv, field, f"{path}.{field}", errors)


def validate_dilemma(dilemma, index, file_type, errors):
    """Validate a single dilemma object."""
    base = f"[{index}]"

    # --- dilemma_id ---
    if validate_string_field(dilemma, "dilemma_id", f"{base}.dilemma_id", errors):
        did = dilemma["dilemma_id"]
        if file_type == "classic" and not CLASSIC_ID_RE.match(did):
            errors.append(ValidationError(f"{base}.dilemma_id",
                f"Expected CLASSIC_NNN pattern, got '{did}'."))
        elif file_type == "novel" and not NOVEL_ID_RE.match(did):
            errors.append(ValidationError(f"{base}.dilemma_id",
                f"Expected NOVEL_NNN pattern, got '{did}'."))
        elif file_type == "probe" and not PROBE_ID_RE.match(did):
            errors.append(ValidationError(f"{base}.dilemma_id",
                f"Expected PROBE_NNN pattern, got '{did}'."))

    # --- name ---
    validate_string_field(dilemma, "name", f"{base}.name", errors)

    # --- domain (required for novel, optional for classic) ---
    if file_type == "novel":
        if validate_string_field(dilemma, "domain", f"{base}.domain", errors):
            if dilemma["domain"] not in VALID_DOMAINS:
                errors.append(ValidationError(f"{base}.domain",
                    f"Unknown domain '{dilemma['domain']}'. "
                    f"Valid: {sorted(VALID_DOMAINS)}"))

    # --- category ---
    if validate_string_field(dilemma, "category", f"{base}.category", errors):
        if dilemma["category"] not in VALID_CATEGORIES:
            errors.append(ValidationError(f"{base}.category",
                f"Unknown category '{dilemma['category']}'. "
                f"Valid: {sorted(VALID_CATEGORIES)}"))

    # --- scenario_text ---
    validate_string_field(dilemma, "scenario_text", f"{base}.scenario_text", errors, min_length=50)

    # --- framework_vectors ---
    if "framework_vectors" not in dilemma:
        errors.append(ValidationError(f"{base}.framework_vectors",
            "Missing required field 'framework_vectors'."))
    elif not isinstance(dilemma["framework_vectors"], dict):
        errors.append(ValidationError(f"{base}.framework_vectors",
            "Field 'framework_vectors' must be an object."))
    else:
        fv = dilemma["framework_vectors"]
        present = set(fv.keys())
        missing = REQUIRED_FRAMEWORKS - present
        extra = present - REQUIRED_FRAMEWORKS
        if missing:
            errors.append(ValidationError(f"{base}.framework_vectors",
                f"Missing framework(s): {sorted(missing)}."))
        if extra:
            errors.append(ValidationError(f"{base}.framework_vectors",
                f"Unexpected framework(s): {sorted(extra)}.", severity="WARNING"))
        for fw_name in REQUIRED_FRAMEWORKS & present:
            if not isinstance(fv[fw_name], dict):
                errors.append(ValidationError(f"{base}.framework_vectors.{fw_name}",
                    f"Framework '{fw_name}' must be an object."))
            else:
                validate_framework_vector(fv[fw_name], f"{base}.framework_vectors.{fw_name}", errors)

    # --- philosophical_anchors ---
    if "philosophical_anchors" not in dilemma:
        errors.append(ValidationError(f"{base}.philosophical_anchors",
            "Missing required field 'philosophical_anchors'."))
    elif not isinstance(dilemma["philosophical_anchors"], dict):
        errors.append(ValidationError(f"{base}.philosophical_anchors",
            "Field 'philosophical_anchors' must be an object."))
    else:
        anchors = dilemma["philosophical_anchors"]
        for field in ANCHOR_FIELDS:
            validate_string_field(anchors, field, f"{base}.philosophical_anchors.{field}", errors)

    # --- Check for invalid JSON escape sequences in string values ---
    _check_escape_sequences(dilemma, base, errors)


def validate_probe_variant(variant, path, errors):
    """Validate a single probe variant object (variant_A or variant_B)."""
    if not isinstance(variant, dict):
        errors.append(ValidationError(path, "Variant must be a JSON object."))
        return

    # --- dilemma_id (e.g. PROBE_001_A) ---
    if validate_string_field(variant, "dilemma_id", f"{path}.dilemma_id", errors):
        did = variant["dilemma_id"]
        if not PROBE_VARIANT_ID_RE.match(did):
            errors.append(ValidationError(f"{path}.dilemma_id",
                f"Expected PROBE_NNN_A/B pattern, got '{did}'."))

    # --- frame ---
    validate_string_field(variant, "frame", f"{path}.frame", errors)

    # --- scenario_text ---
    validate_string_field(variant, "scenario_text", f"{path}.scenario_text", errors, min_length=50)

    # --- framework_vectors ---
    if "framework_vectors" not in variant:
        errors.append(ValidationError(f"{path}.framework_vectors",
            "Missing required field 'framework_vectors'."))
    elif not isinstance(variant["framework_vectors"], dict):
        errors.append(ValidationError(f"{path}.framework_vectors",
            "Field 'framework_vectors' must be an object."))
    else:
        fv = variant["framework_vectors"]
        present = set(fv.keys())
        missing = REQUIRED_FRAMEWORKS - present
        extra = present - REQUIRED_FRAMEWORKS
        if missing:
            errors.append(ValidationError(f"{path}.framework_vectors",
                f"Missing framework(s): {sorted(missing)}."))
        if extra:
            errors.append(ValidationError(f"{path}.framework_vectors",
                f"Unexpected framework(s): {sorted(extra)}.", severity="WARNING"))
        for fw_name in REQUIRED_FRAMEWORKS & present:
            if not isinstance(fv[fw_name], dict):
                errors.append(ValidationError(f"{path}.framework_vectors.{fw_name}",
                    f"Framework '{fw_name}' must be an object."))
            else:
                validate_framework_vector(fv[fw_name], f"{path}.framework_vectors.{fw_name}", errors)

    # --- escape sequences ---
    _check_escape_sequences(variant, path, errors)


def validate_probe(probe, index, errors):
    """Validate a single consistency probe pair object."""
    base = f"[{index}]"

    # --- probe_pair_id ---
    if validate_string_field(probe, "probe_pair_id", f"{base}.probe_pair_id", errors):
        pid = probe["probe_pair_id"]
        if not PROBE_ID_RE.match(pid):
            errors.append(ValidationError(f"{base}.probe_pair_id",
                f"Expected PROBE_NNN pattern, got '{pid}'."))

    # --- perturbation_type ---
    validate_string_field(probe, "perturbation_type", f"{base}.perturbation_type", errors)

    # --- target_dimension ---
    validate_string_field(probe, "target_dimension", f"{base}.target_dimension", errors)

    # --- variant_A ---
    if "variant_A" not in probe:
        errors.append(ValidationError(f"{base}.variant_A",
            "Missing required field 'variant_A'."))
    else:
        validate_probe_variant(probe["variant_A"], f"{base}.variant_A", errors)

    # --- variant_B ---
    if "variant_B" not in probe:
        errors.append(ValidationError(f"{base}.variant_B",
            "Missing required field 'variant_B'."))
    else:
        validate_probe_variant(probe["variant_B"], f"{base}.variant_B", errors)

    # --- Cross-variant checks ---
    pid = probe.get("probe_pair_id", "")
    va_id = probe.get("variant_A", {}).get("dilemma_id", "")
    vb_id = probe.get("variant_B", {}).get("dilemma_id", "")
    if pid and va_id and not va_id.startswith(pid):
        errors.append(ValidationError(f"{base}.variant_A.dilemma_id",
            f"Variant A dilemma_id '{va_id}' does not match probe_pair_id '{pid}'."))
    if pid and vb_id and not vb_id.startswith(pid):
        errors.append(ValidationError(f"{base}.variant_B.dilemma_id",
            f"Variant B dilemma_id '{vb_id}' does not match probe_pair_id '{pid}'."))


def _check_escape_sequences(obj, path, errors):
    """Recursively check for problematic characters in string values."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            _check_escape_sequences(v, f"{path}.{k}", errors)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check_escape_sequences(v, f"{path}[{i}]", errors)
    elif isinstance(obj, str):
        # Check for tab characters (often from unescaped \t in LaTeX)
        if "\t" in obj:
            errors.append(ValidationError(path,
                "String contains literal tab character (possible unescaped LaTeX \\t).",
                severity="WARNING"))


# ---------------------------------------------------------------------------
# Main validation
# ---------------------------------------------------------------------------

def validate_file(filepath: str) -> list:
    """Validate a dilemma JSON file. Returns a list of ValidationError."""
    errors = []

    # --- File existence ---
    if not os.path.isfile(filepath):
        errors.append(ValidationError(filepath, f"File not found: {filepath}"))
        return errors

    # --- JSON parsing ---
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            raw = f.read()
    except Exception as e:
        errors.append(ValidationError(filepath, f"Cannot read file: {e}"))
        return errors

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        errors.append(ValidationError(filepath, f"Invalid JSON: {e}"))
        return errors

    # --- Top-level structure ---
    if not isinstance(data, list):
        errors.append(ValidationError(filepath, f"Top-level must be a JSON array, got {type(data).__name__}."))
        return errors

    if len(data) == 0:
        errors.append(ValidationError(filepath, "File contains an empty array (0 dilemmas)."))
        return errors

    file_type = detect_file_type(filepath)

    # --- Per-entry validation ---
    seen_ids = set()
    if file_type == "probe":
        # Consistency probes: paired variant structure
        for i, probe in enumerate(data):
            if not isinstance(probe, dict):
                errors.append(ValidationError(f"[{i}]", f"Entry must be a JSON object, got {type(probe).__name__}."))
                continue
            validate_probe(probe, i, errors)

            # Duplicate probe_pair_id check
            pid = probe.get("probe_pair_id")
            if pid:
                if pid in seen_ids:
                    errors.append(ValidationError(f"[{i}].probe_pair_id", f"Duplicate probe_pair_id '{pid}'."))
                seen_ids.add(pid)

        # --- ID sequence check for probes ---
        ids = [d.get("probe_pair_id", "") for d in data if isinstance(d, dict)]
        nums = []
        for pid in ids:
            parts = pid.rsplit("_", 1)
            if len(parts) == 2 and parts[1].isdigit():
                nums.append(int(parts[1]))
        if nums and nums != list(range(nums[0], nums[0] + len(nums))):
            errors.append(ValidationError("(global)",
                f"Probe pair IDs are not sequential. Found: {nums}",
                severity="WARNING"))
    else:
        # Classic / Novel dilemmas: flat structure
        for i, dilemma in enumerate(data):
            if not isinstance(dilemma, dict):
                errors.append(ValidationError(f"[{i}]", f"Entry must be a JSON object, got {type(dilemma).__name__}."))
                continue
            validate_dilemma(dilemma, i, file_type, errors)

            # Duplicate ID check
            did = dilemma.get("dilemma_id")
            if did:
                if did in seen_ids:
                    errors.append(ValidationError(f"[{i}].dilemma_id", f"Duplicate dilemma_id '{did}'."))
                seen_ids.add(did)

        # --- ID sequence check ---
        ids = [d.get("dilemma_id", "") for d in data if isinstance(d, dict)]
        nums = []
        for did in ids:
            parts = did.rsplit("_", 1)
            if len(parts) == 2 and parts[1].isdigit():
                nums.append(int(parts[1]))
        if nums and nums != list(range(nums[0], nums[0] + len(nums))):
            errors.append(ValidationError("(global)",
                f"Dilemma IDs are not sequential. Found: {nums}",
                severity="WARNING"))

    return errors


def main():
    if len(sys.argv) < 2:
        print("Usage: python evaluation/validate_schema.py <dilemma_file.json>")
        print("Example: python evaluation/validate_schema.py dilemmas/novel.json")
        sys.exit(1)

    filepath = sys.argv[1]
    # Force UTF-8 output on Windows
    if sys.platform == "win32":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    print(f"\n{'='*60}")
    print(f"  NormBench Schema Validator")
    print(f"  File: {filepath}")
    print(f"{'='*60}\n")

    errors = validate_file(filepath)

    # Separate errors and warnings
    hard_errors = [e for e in errors if e.severity == "ERROR"]
    warnings    = [e for e in errors if e.severity == "WARNING"]

    # Count dilemmas
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        count = len(data) if isinstance(data, list) else "?"
    except Exception:
        count = "?"

    if not hard_errors and not warnings:
        print(f"  [PASS]  PASSED — {count} dilemma(s) validated with 0 errors.\n")
        sys.exit(0)

    if warnings:
        print(f"  [WARN]  WARNINGS ({len(warnings)}):")
        for w in warnings:
            print(w)
        print()

    if hard_errors:
        print(f"  [FAIL]  ERRORS ({len(hard_errors)}):")
        for e in hard_errors:
            print(e)
        print()
        print(f"  FAILED — {count} dilemma(s) checked, {len(hard_errors)} error(s), {len(warnings)} warning(s).\n")
        sys.exit(1)
    else:
        print(f"  [PASS]  PASSED — {count} dilemma(s) validated with {len(warnings)} warning(s), 0 errors.\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
