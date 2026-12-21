import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from releasebrief.core import build_preview, next_version, parse_records, read_records, render_markdown

ROOT = Path(__file__).resolve().parents[1]

class ReleaseBriefTests(unittest.TestCase):
    def cli(self, *args, text=""):
        return subprocess.run([sys.executable, "-m", "releasebrief", *args], input=text, text=True, encoding="utf-8", capture_output=True, cwd=ROOT)

    def test_text_grouping_and_disjoint_sections(self):
        out = self.cli("--current-version", "1.2.3", text="fix(ui): improve spacing\nfeat: add Arabic labels\ndocs: setup instructions\nfix(ui): improve spacing\nnot conventional\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("# 1.3.0", out.stdout)
        self.assertLess(out.stdout.index("## Features"), out.stdout.index("## Fixes"))
        self.assertEqual(out.stdout.count("improve spacing"), 1)

    def test_breaking_duplicate_and_filters(self):
        data = [{"subject":"fix(core): rename option"}, {"subject":"fix(core): rename option", "body":"BREAKING CHANGE: old option removed"}, "docs!: new format", "feat: new screen"]
        result = self.cli("--input-format", "json", "--format", "json", "--exclude", "fix,docs,feat", "--current-version", "0.9.4", text=json.dumps(data))
        self.assertEqual(result.returncode, 0, result.stderr)
        view = json.loads(result.stdout)
        self.assertEqual(view["bump"], "major")
        self.assertEqual(view["suggested_version"], "1.0.0")
        self.assertEqual(view["counts"], {"parsed":3,"included":2,"filtered":1,"ignored":0,"duplicates":1})
        self.assertEqual(len(view["sections"]["Breaking changes"]), 2)
        self.assertEqual(view["sections"]["Breaking changes"][0]["breaking_note"], "old option removed")

    def test_distinct_breaking_notes_preserved(self):
        parsed = parse_records(read_records("feat!: rename export\nBREAKING CHANGE: old header\nBREAKING CHANGE: old footer\nfeat!: rename export\nBREAKING CHANGE: old header\nBREAKING CHANGE: old option", "text"))
        preview = build_preview(parsed)
        self.assertEqual(preview["counts"]["duplicates"], 1)
        self.assertEqual(preview["sections"]["Breaking changes"][0]["breaking_note"], "old header\nold footer\nold option")
        markdown = render_markdown(preview)
        for note in ("old header", "old footer", "old option"):
            self.assertEqual(markdown.count("Breaking: " + note), 1)

    def test_semver_priority_and_filters(self):
        self.assertEqual(next_version("2.0.1", "patch"), "2.0.2")
        parsed = parse_records(read_records("feat: add option\nchore: format files", "text"))
        self.assertEqual(build_preview(parsed, "2.0.1", include=["chore"])["bump"], "minor")
        self.assertEqual(build_preview(parse_records(read_records("docs: add guide", "text")), "2.0.1")["suggested_version"], "2.0.1")
        with self.assertRaises(ValueError):
            next_version("01.0.1", "patch")

    def test_cli_file_json_and_unicode(self):
        with TemporaryDirectory() as temp:
            p = Path(temp) / "commits.json"
            p.write_text(json.dumps(["feat: واجهة عربية"], ensure_ascii=False), encoding="utf-8")
            result = self.cli(str(p), "--input-format", "json", "--format", "console")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("واجهة عربية", result.stdout)
        self.assertIn("minor bump", result.stdout)

    def test_footers_and_markdown_escape(self):
        parsed = parse_records(read_records("feat: <img> and *text*\nBREAKING-CHANGE: old [link]\n", "text"))
        out = render_markdown(build_preview(parsed), release_date="2026-01-31")
        self.assertIn("# Unreleased (2026-01-31)", out)
        self.assertIn("&lt;img&gt; and \\*text\\*", out)
        self.assertIn("Breaking: old \\[link\\]", out)

    def test_invalid_inputs_and_strict(self):
        for flags, text in [(("--strict",),"not a conventional commit"), (("--input-format", "json"),"{"), (("--input-format", "json"),'{"subject":"feat: x"}'), (("--input-format", "json"),"[1]"), (("--current-version", "1.2-beta"),"feat: x"), (("--date", "2026-02-30"),"feat: x"), (("--date", "2026-01-01", "--format", "json"),"feat: x")]:
            with self.subTest(flags=flags):
                out = self.cli(*flags, text=text)
                self.assertEqual(out.returncode, 2)
                self.assertEqual(out.stdout, "")
                self.assertIn("releasebrief:", out.stderr)

    def test_expect_version(self):
        args = ("--current-version", "2.0.1", "--format", "json", "--expect-version")
        actual = self.cli(*args, "2.1.0", text="feat: add export")
        self.assertEqual(actual.returncode, 0, actual.stderr)
        self.assertEqual(json.loads(actual.stdout)["suggested_version"], "2.1.0")
        mismatch = self.cli(*args, "2.0.2", text="feat: add export")
        self.assertEqual((mismatch.returncode, mismatch.stdout), (2, ""))
        self.assertIn("suggested 2.1.0", mismatch.stderr)
        self.assertEqual(self.cli("--expect-version", "2.0.2", text="fix: adjust").returncode, 2)

    def test_console_escapes_control_characters(self):
        result = self.cli("--format", "console", text="feat: terminal \x1b[31m sequence")
        self.assertNotIn("\x1b", result.stdout)
        self.assertIn(r"\u001b", result.stdout)

    def test_empty_and_custom_type(self):
        self.assertIn("No matching conventional commits", self.cli(text="\n").stdout)
        self.assertIn("## Translate", self.cli("--include", "translate", text="translate: add French").stdout)

if __name__ == "__main__":
    unittest.main()
