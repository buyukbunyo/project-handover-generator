"""Strict input validation and deterministic, offline report rendering."""
import html
import json
import re
from pathlib import Path

MAX_BYTES = 1024 * 1024
STATUSES = ("PASS", "PARTIAL", "FAIL", "PENDING", "NOT_APPLICABLE")
SECTIONS = ("architecture", "deployment", "operations", "limitations", "next_steps")

class ValidationError(ValueError):
    """Invalid report input."""


def _unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValidationError("Duplicate JSON key")
        result[k] = v
    return result


def _reject_constant(_):
    raise ValidationError("Invalid JSON numeric constant")


def _object(value, required, optional, label):
    if not isinstance(value, dict) or not set(required) <= value.keys() or value.keys() - set(required) - set(optional):
        raise ValidationError(f"{label}: missing or unknown fields, or not an object")


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 4000 or any(ord(c) < 32 or 127 <= ord(c) <= 159 or 0xD800 <= ord(c) <= 0xDFFF or c in "\u2028\u2029" for c in value):
        raise ValidationError(f"{label}: expected nonempty single-line text (max 4000 characters)")
    return value.strip()


def _items(value, label):
    if not isinstance(value, list) or len(value) > 250:
        raise ValidationError(f"{label}: expected a list of at most 250 entries")
    return value


def validate(data):
    _object(data, ("schema_version", "project", "summary"), (*SECTIONS, "checks"), "manifest")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValidationError("schema_version must be 1")
    p = data["project"]
    _object(p, ("name", "version"), ("owner",), "project")
    out = {"schema_version": 1, "project": {k: _text(p[k], f"project.{k}") for k in ("name", "version", "owner") if k in p}, "summary": _text(data["summary"], "summary")}
    for section in SECTIONS:
        out[section] = [_text(x, section) for x in _items(data.get(section, []), section)]
    checks = []
    for item in _items(data.get("checks", []), "checks"):
        _object(item, ("name", "status"), ("evidence",), "check")
        status = item["status"]
        if status not in STATUSES:
            raise ValidationError("check.status: unsupported status")
        if status == "PASS" and "evidence" not in item:
            raise ValidationError("PASS checks require evidence text")
        checks.append({"name": _text(item["name"], "check.name"), "status": status, **({"evidence": _text(item["evidence"], "check.evidence")} if "evidence" in item else {})})
    out["checks"] = checks
    counts = {s: sum(c["status"] == s for c in checks) for s in STATUSES}
    overall = "FAIL" if counts["FAIL"] else "PARTIAL" if counts["PARTIAL"] or counts["PENDING"] else "PASS" if counts["PASS"] else "NOT_ASSESSED"
    out["check_summary"] = {"status": overall, "counts": counts}
    return out


def load_manifest(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValidationError("Manifest exceeds 1 MiB")
    try:
        data = json.loads(
            raw.decode("utf-8-sig"), object_pairs_hook=_unique, parse_constant=_reject_constant
        )
    except ValidationError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ValidationError("Invalid UTF-8 JSON manifest") from exc
    return validate(data)


def _md(s):
    # HTML entities neutralize HTML and Markdown punctuation, including autolinks.
    return re.sub(r"[&<>\\`*_{}\[\]()#+.!|~:=@$-]", lambda m: f"&#{ord(m.group())};", s)


def markdown(report):
    p = report["project"]
    lines = [f"# {_md(p['name'])} — Project handover", "", f"**Version:** {_md(p['version'])}"]
    lines.append(f"**Owner:** {_md(p.get('owner', 'Not provided'))}")
    lines += ["", "## Executive summary", "", _md(report["summary"]), "", "## Verification checks", "", f"**Declared check status:** {report['check_summary']['status']}", "", "Statuses and evidence are supplied by the author; this tool does not verify them.", "", "| Check | Status | Evidence |", "| --- | --- | --- |"]
    for c in report["checks"]:
        lines.append(f"| {_md(c['name'])} | {c['status']} | {_md(c.get('evidence', 'Not provided'))} |")
    if not report["checks"]:
        lines += ["", "No checks supplied."]
    for section in SECTIONS:
        lines += ["", "## " + section.replace("_", " ").title(), ""]
        lines += ["- " + _md(x) for x in report[section]] or ["Not provided."]
    return "\n".join(lines) + "\n"


def html_report(report):
    e = html.escape
    p = report["project"]
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Project handover</title><style>body{font:16px system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#172b3b;background:#fff}h1,h2{color:#163c58}h2{border-bottom:1px solid #ccd7df;padding-bottom:.35rem}table{border-collapse:collapse;width:100%;overflow-wrap:anywhere}td,th{border:1px solid #ccd7df;text-align:left;padding:.6rem}th{background:#eef4f7}p,li{overflow-wrap:anywhere;line-height:1.5}</style></head><body>', f"<h1>{e(p['name'])} — Project handover</h1><p><strong>Version:</strong> {e(p['version'])}</p>"]
    parts.append(f"<p><strong>Owner:</strong> {e(p.get('owner', 'Not provided'))}</p>")
    parts += [f"<h2>Executive summary</h2><p>{e(report['summary'])}</p>", f"<h2>Verification checks</h2><p><strong>Declared check status:</strong> {report['check_summary']['status']}</p><p>Statuses and evidence are supplied by the author; this tool does not verify them.</p><table><thead><tr><th>Check</th><th>Status</th><th>Evidence</th></tr></thead><tbody>"]
    for c in report["checks"]:
        parts.append(f"<tr><td>{e(c['name'])}</td><td>{c['status']}</td><td>{e(c.get('evidence', 'Not provided'))}</td></tr>")
    parts.append("</tbody></table>")
    if not report["checks"]:
        parts.append("<p>No checks supplied.</p>")
    for section in SECTIONS:
        parts.append(f"<h2>{section.replace('_', ' ').title()}</h2>")
        parts.append("<ul>" + "".join(f"<li>{e(x)}</li>" for x in report[section]) + "</ul>" if report[section] else "<p>Not provided.</p>")
    return "\n".join(parts) + "\n</body></html>\n"


def render(report, fmt):
    if fmt == "json":
        return json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if fmt == "markdown":
        return markdown(report)
    if fmt == "html":
        return html_report(report)
    raise ValueError("Unsupported format")
