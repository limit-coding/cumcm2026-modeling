"""Strict wire parsing for attachment 2; no physics here."""
import json
import math
import unicodedata

PATHS = ("/enter", "/measure", "/clear", "/exit")
MAX_BODY = 65536


class ProtocolError(ValueError):
    def __init__(self, status):
        self.status = status


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError(400)
        result[key] = value
    return result


def _constant(value):
    raise ProtocolError(400)


def parse_body(body, content_type="application/json", content_encoding=None):
    parts = [p.strip().lower() for p in content_type.split(";")]
    if (parts[0] != "application/json" or len(parts) > 2
            or (len(parts) == 2 and parts[1].replace(" ", "") not in ("charset=utf-8", 'charset="utf-8"'))
            or content_encoding is not None and content_encoding.strip().lower() != "identity"):
        raise ProtocolError(415)
    if len(body) > MAX_BODY:
        raise ProtocolError(413)
    try:
        text = body.decode("utf-8")
        # Bound nesting before calling json.loads, even for malicious inputs.
        depth, in_string, escaped = 0, False, False
        for c in text:
            if in_string:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    in_string = False
            elif c == '"':
                in_string = True
            elif c in "[{":
                depth += 1
                if depth > 16:
                    raise ProtocolError(400)
            elif c in "]}":
                depth -= 1
        value = json.loads(text, object_pairs_hook=_object, parse_constant=_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise ProtocolError(400) from None
    if not isinstance(value, dict):
        raise ProtocolError(400)
    return value


def identifier(value, maximum):
    if not isinstance(value, str):
        return False
    try:
        return (1 <= len(value.encode("utf-8")) <= maximum
                and all(unicodedata.category(c) not in ("Cc", "Cf", "Cs") for c in value))
    except UnicodeError:
        return False


def number(value):
    try:
        return (isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value))
    except OverflowError:
        return False


def validate(path, data):
    """Return False for unknown fields, raise 400 for malformed required data."""
    required = {"arena_id", "robot_id", "request_id"}
    if path in ("/measure", "/clear"):
        required |= {"position", "channel"}
    if not required <= data.keys():
        raise ProtocolError(400)
    if not isinstance(data["arena_id"], str) or not identifier(data["robot_id"], 64) or not identifier(data["request_id"], 128):
        raise ProtocolError(400)
    unknown = bool(data.keys() - required)
    if "position" in required:
        p, c = data["position"], data["channel"]
        if not isinstance(p, dict) or not {"x", "y"} <= p.keys():
            raise ProtocolError(400)
        if not all(number(p[k]) and abs(p[k]) <= 2_000_000 for k in ("x", "y")):
            raise ProtocolError(400)
        if not number(c) or not 1 <= c <= 20 or int(c) != c:
            raise ProtocolError(400)
        unknown |= bool(p.keys() - {"x", "y"})
    return not unknown


def fingerprint(path, data):
    # Semantic equality: key order, 1/1.0 and signed zero do not change an action.
    fields = [path, data["arena_id"], data["robot_id"]]
    if path in ("/measure", "/clear"):
        fields += [float(data["position"]["x"]) + 0.0, float(data["position"]["y"]) + 0.0, int(data["channel"])]
    return json.dumps(fields, ensure_ascii=True, separators=(",", ":"))
