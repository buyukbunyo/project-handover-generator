import copy
import html
import json
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from project_handover_generator.core import validate, load_manifest, render, ValidationError
from project_handover_generator.cli import main

BASE = {"schema_version": 1, "project": {"name": "Demo", "version": "1"}, "summary": "Example"}

class Tests(unittest.TestCase):
    def data(self, **kw):
        return {**copy.deepcopy(BASE), **kw}
    def test_minimal(self):
        self.assertEqual(validate(BASE)["check_summary"]["status"], "NOT_ASSESSED")
    def test_no_mutation(self):
        d = self.data(architecture=["one"]); before = copy.deepcopy(d); validate(d); self.assertEqual(d, before)
    def test_pass(self):
        self.assertEqual(validate(self.data(checks=[{"name":"a","status":"PASS","evidence":"log"}]))["check_summary"]["status"], "PASS")
    def test_fail_priority(self):
        self.assertEqual(validate(self.data(checks=[{"name":"a","status":"FAIL"},{"name":"b","status":"PENDING"}]))["check_summary"]["status"], "FAIL")
    def test_pending(self):
        self.assertEqual(validate(self.data(checks=[{"name":"a","status":"PENDING"}]))["check_summary"]["status"], "PARTIAL")
    def test_partial(self):
        self.assertEqual(validate(self.data(checks=[{"name":"a","status":"PARTIAL"}]))["check_summary"]["status"], "PARTIAL")
    def test_na(self):
        self.assertEqual(validate(self.data(checks=[{"name":"a","status":"NOT_APPLICABLE"}]))["check_summary"]["status"], "NOT_ASSESSED")
    def test_missing_evidence(self):
        with self.assertRaises(ValidationError): validate(self.data(checks=[{"name":"a","status":"PASS"}]))
    def test_unknown_field(self):
        with self.assertRaises(ValidationError): validate(self.data(secret="abc"))
    def test_unknown_status(self):
        with self.assertRaises(ValidationError): validate(self.data(checks=[{"name":"a","status": "OK"}]))
    def test_bool_schema(self):
        with self.assertRaises(ValidationError): validate(self.data(schema_version=True))
    def test_control(self):
        with self.assertRaises(ValidationError): validate(self.data(summary="a\nb"))
    def test_surrogate(self):
        with self.assertRaises(ValidationError): validate(self.data(summary="\ud800"))
    def test_invalid_section(self):
        with self.assertRaises(ValidationError): validate(self.data(architecture="x"))
    def test_escape(self):
        r = validate(self.data(summary="<script>alert(1)</script> | [x](https://example.com)"))
        self.assertNotIn("<script>", render(r,"html")); self.assertNotIn("<script>", render(r,"markdown")); self.assertNotIn("[x](", render(r,"markdown"))
    def test_unicode(self):
        r = validate(self.data(summary="Türkçe içerik")); self.assertIn("Türkçe içerik", render(r,"html")); self.assertIn("Türkçe içerik", render(r,"json"))
    def test_determinism(self):
        r = validate(BASE)
        for f in ("json", "html", "markdown"): self.assertEqual(render(r,f), render(r,f))
    def test_json_output(self):
        r = validate(BASE); self.assertEqual(json.loads(render(r,"json")),r)
    def test_duplicate_json(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"m.json"; p.write_text('{"x":1,"x":2}',encoding="utf-8")
            with self.assertRaises(ValidationError): load_manifest(p)

    def test_invalid_json_returns_cli_error_without_output(self):
        invalid_inputs = (
            b'{"schema_version":',
            b'{"schema_version":' + b'9' * 5000 + b'}',
            b'{"schema_version":NaN}',
            b'{"schema_version":Infinity}',
            b'{"schema_version":-Infinity}',
            b'{"project":{"name":"a","name":"b"}}',
            b'{"summary":"\xff"}',
        )
        with tempfile.TemporaryDirectory() as t:
            manifest = Path(t) / "manifest.json"
            output = Path(t) / "reports"
            for index, original in enumerate(invalid_inputs):
                with self.subTest(case=index), redirect_stderr(StringIO()) as stderr:
                    manifest.write_bytes(original)
                    self.assertEqual(main(["generate", str(manifest), "--output-dir", str(output)]), 2)
                    self.assertTrue(stderr.getvalue().startswith("Error: "))
                    self.assertFalse(output.exists())
                    self.assertEqual(manifest.read_bytes(), original)

    def test_missing_fields_and_blank_pass_evidence(self):
        for field in BASE:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                validate({key: value for key, value in BASE.items() if key != field})
        with self.assertRaises(ValidationError):
            validate(self.data(checks=[{"name": "Delivery", "status": "PASS", "evidence": "  "}]))

    def test_unicode_line_separators_are_rejected(self):
        for separator in ("\u2028", "\u2029"):
            with self.subTest(separator=ascii(separator)), self.assertRaises(ValidationError):
                validate(self.data(summary=f"First{separator}Second"))

    def test_escaped_markdown_is_literal_text(self):
        summary = "Türkçe $x$ — www.example.com & <example>"
        report = validate(self.data(summary=summary))
        encoded = render(report, "markdown").split("## Executive summary\n\n", 1)[1].splitlines()[0]
        self.assertEqual(html.unescape(encoded), summary)
        for syntax in ("$", "www.example.com", "<example>", "&amp;"):
            self.assertNotIn(syntax, encoded)

    def test_generated_formats_preserve_the_same_manifest(self):
        with tempfile.TemporaryDirectory() as t, redirect_stdout(StringIO()):
            manifest = Path(t) / "Türkçe teslim.json"
            output = Path(t) / "output folder"
            data = self.data(summary="Türkçe özet", architecture=["Bileşen"], checks=[
                {"name": "Kontrol", "status": "PENDING"},
            ])
            original = json.dumps(data, ensure_ascii=False).encode("utf-8-sig")
            manifest.write_bytes(original)
            self.assertEqual(main(["generate", str(manifest), "--output-dir", str(output)]), 0)
            self.assertEqual(manifest.read_bytes(), original)
            report = json.loads((output / "handover.json").read_text(encoding="utf-8"))
            self.assertEqual(report, validate(data))
            self.assertNotIn("owner", report["project"])
            self.assertNotIn("evidence", report["checks"][0])
            for extension in ("md", "html"):
                rendered = html.unescape((output / f"handover.{extension}").read_text(encoding="utf-8"))
                for value in (report["summary"], report["architecture"][0], report["checks"][0]["name"],
                              report["checks"][0]["status"], report["check_summary"]["status"]):
                    self.assertIn(value, rendered)
                self.assertEqual(rendered.count("Not provided"), 6)

    def test_cli_usage_errors(self):
        for arguments in ([], ["generate"], ["unknown"]):
            with self.subTest(arguments=arguments), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                main(arguments)
            self.assertEqual(error.exception.code, 2)

    def test_size_limit(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"m.json"; p.write_bytes(b" "*(1024*1024+1))
            with self.assertRaises(ValidationError): load_manifest(p)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as t, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            p=Path(t)/"Türkçe manifest.json"; p.write_text(json.dumps(BASE), encoding="utf-8"); out=Path(t)/"output dir"
            self.assertEqual(main(["validate",str(p)]),0); self.assertEqual(main(["generate",str(p),"--output-dir",str(out)]),0)
            self.assertEqual({f.name for f in out.iterdir()},{"handover.md","handover.html","handover.json"}); before=(out/"handover.json").read_bytes()
            self.assertEqual(main(["generate",str(p),"--output-dir",str(out)]),2); self.assertEqual((out/"handover.json").read_bytes(),before)
    def test_invalid_no_output(self):
        with tempfile.TemporaryDirectory() as t, redirect_stderr(StringIO()):
            p=Path(t)/"bad.json"; p.write_text("{}",encoding="utf-8"); out=Path(t)/"output"
            self.assertEqual(main(["generate",str(p),"--output-dir",str(out)]),2); self.assertFalse(out.exists())
    def test_single_format(self):
        with tempfile.TemporaryDirectory() as t, redirect_stdout(StringIO()):
            p=Path(t)/"m.json"; p.write_text(json.dumps(BASE), encoding="utf-8"); out=Path(t)/"out"
            self.assertEqual(main(["generate",str(p),"--output-dir",str(out),"--format","html"]),0); self.assertEqual([x.name for x in out.iterdir()],["handover.html"])
    def test_template(self):
        b=StringIO()
        with redirect_stdout(b): self.assertEqual(main(["template"]),0)
        self.assertEqual(validate(json.loads(b.getvalue()))["check_summary"]["status"],"NOT_ASSESSED")

if __name__ == "__main__": unittest.main()
