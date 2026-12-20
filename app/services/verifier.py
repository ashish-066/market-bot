import json
import re

from langchain_core.messages import ToolMessage


REFERENCE_PATTERN = re.compile(
    r"\[\[([^\[\]|]+)\|(/[^\]]+)\]\]"
)

ALL_REFERENCE_PATTERN = re.compile(
    r"\[\[([^\[\]|\s]+)(?:\|(/[^\[\]\r\n]+))?\]\]"
)


class VerificationError(ValueError):
    pass


def collect_evidence(messages):

    evidence = {}

    for message in messages:

        if not isinstance(message, ToolMessage):
            continue

        try:

            result = json.loads(message.content)

        except (TypeError, json.JSONDecodeError):

            continue

        if not isinstance(result, dict):
            continue

        if "error" in result:
            continue

        evidence[message.tool_call_id] = result

    return evidence


def resolve_pointer(data, pointer):

    current = data

    for part in pointer.split("/")[1:]:

        part = part.replace("~1", "/")
        part = part.replace("~0", "~")

        if isinstance(current, dict):

            current = current[part]

        elif isinstance(current, list):

            if not part.isdigit():
                raise VerificationError(
                    "Invalid list index."
                )

            current = current[int(part)]

        else:

            raise VerificationError(
                "Invalid evidence path."
            )

    return current


def collect_source_ids(data):

    ids = []

    if isinstance(data, dict):

        for key, value in data.items():

            if key in ("row_ids", "change_event_ids"):

                if isinstance(value, list):
                    ids.extend(value)

            elif key in ("row_id", "change_event_id"):

                if isinstance(value, str):
                    ids.append(value)

            elif isinstance(value, (dict, list)):

                ids.extend(collect_source_ids(value))

    elif isinstance(data, list):

        for item in data:

            ids.extend(collect_source_ids(item))

    return list(dict.fromkeys(ids))


def verify_and_render(draft, messages):

    if not isinstance(draft, str):

        raise VerificationError(
            "Answer must be text."
        )

    evidence = collect_evidence(messages)

    # Remove references temporarily to check whether
    # the model wrote unsupported numerical values.

    remaining = ALL_REFERENCE_PATTERN.sub("", draft)

    # GA4 is an analytical platform name, not a metric.
    remaining = re.sub(
        r"\bGA4\b",
        "",
        remaining,
        flags=re.IGNORECASE
    )

    if "[[" in remaining or "]]" in remaining:

        raise VerificationError(
            "Malformed evidence reference."
        )

    unsupported_numbers = list(
        re.finditer(
            r"\d+(?:[.,:/-]\d+)*",
            remaining
        )
    )

    if unsupported_numbers:

        violations = []

        for match in unsupported_numbers[:5]:

            start = max(0, match.start() - 40)

            end = min(
                len(remaining),
                match.end() + 40
            )

            context = remaining[start:end]

            violations.append(
                f"Value '{match.group()}' "
                f"found in: {context!r}"
            )

        raise VerificationError(
            "Answer contains unreferenced numerical values:\n"
            + "\n".join(violations)
        )

    used_evidence = {}

    def replace_reference(match):

        evidence_id = match.group(1)
        pointer = match.group(2)

        if evidence_id not in evidence:

            raise VerificationError(
                "Unknown evidence reference."
            )

        result = evidence[evidence_id]

        if evidence_id not in used_evidence:

            used_evidence[evidence_id] = {
                "number": len(used_evidence) + 1,
                "paths": []
            }

        reference = used_evidence[evidence_id]

        number = reference["number"]

        # Source-only references
        if pointer is None:

            return f"[E{number}]"

        # Field-level references
        try:

            value = resolve_pointer(
                result,
                pointer
            )

        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError
        ):

            raise VerificationError(
                "Invalid evidence field."
            )

        if isinstance(value, (dict, list)):

            raise VerificationError(
                "Reference must identify an individual value."
            )

        if pointer not in reference["paths"]:

            reference["paths"].append(pointer)

        if value is None:

            value = "Unavailable"

        return f"{value} [E{number}]"

    answer = ALL_REFERENCE_PATTERN.sub(
        replace_reference,
        draft
    )

    if used_evidence:

        answer += "\n\n### Sources\n"

        for evidence_id, reference in used_evidence.items():

            result = evidence[evidence_id]

            number = reference["number"]

            answer += (
                f"\n- [E{number}] "
                f"Tool: {result.get('tool', 'client_metadata')}"
            )

            if "dataset" in result:

                answer += f"\n  Dataset: {result['dataset']}"

            if "query" in result:

                answer += (
                    "\n  Query: "
                    + json.dumps(result["query"])
                )

            if "calculation" in result:

                answer += (
                    "\n  Calculation: "
                    + json.dumps(result["calculation"])
                )

            answer += (
                "\n  Fields: "
                + ", ".join(reference["paths"])
            )

            source_ids = collect_source_ids(result)

            if source_ids:

                answer += (
                    "\n  Source IDs: "
                    + ", ".join(source_ids)
                )

    return answer
