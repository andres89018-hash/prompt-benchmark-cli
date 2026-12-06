"""Unit tests for prompt-benchmark-cli."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import unittest

from pbench.auditor import audit_prompt, diff_prompts, format_audit_report, format_diff_report
from pbench.cli import main


REPO_ROOT = Path(__file__).resolve().parent.parent
PROMPT_MALO = REPO_ROOT / "examples" / "prompt-malo.md"
PROMPT_PRO = REPO_ROOT / "examples" / "prompt-pro.md"


class AuditorTests(unittest.TestCase):
    def test_prompt_malo_scores_low_and_flags_vague_words(self) -> None:
        text = PROMPT_MALO.read_text(encoding="utf-8")
        res = audit_prompt(text, source_name="prompt-malo.md")

        self.assertEqual(res.keyword, "PROMPT")
        self.assertLessEqual(res.quality_score, 20)
        self.assertGreaterEqual(len(res.vague_words), 4)
        self.assertIn("bueno", res.vague_words)
        self.assertIn("etc", res.vague_words)
        self.assertGreaterEqual(len(res.improvements), 6)

    def test_prompt_pro_scores_100_with_all_six_dimensions(self) -> None:
        text = PROMPT_PRO.read_text(encoding="utf-8")
        res = audit_prompt(text, source_name="prompt-pro.md")

        self.assertEqual(res.quality_score, 100)
        self.assertEqual(sum(1 for d in res.dimensions if d.passed), 6)
        self.assertEqual(res.vague_words, [])
        report = format_audit_report(res)
        self.assertIn("Quality Score: 100/100", report)

    def test_diff_between_malo_and_pro(self) -> None:
        v1 = PROMPT_MALO.read_text(encoding="utf-8")
        v2 = PROMPT_PRO.read_text(encoding="utf-8")
        diff = diff_prompts(v1, v2, v1_name="prompt-malo.md", v2_name="prompt-pro.md")

        self.assertGreater(diff.score_delta, 80)
        self.assertEqual(len(diff.dimensions_gained), 6)
        self.assertEqual(diff.dimensions_lost, [])
        self.assertGreater(diff.tokens_delta, 0)
        self.assertIn("Delta Score:", format_diff_report(diff))


class CliTests(unittest.TestCase):
    def test_cli_audit_json(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(["audit", str(PROMPT_PRO), "--json"])

        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["quality_score"], 100)
        self.assertEqual(payload["dimensions_passed"], 6)

    def test_cli_fail_below_returns_2(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(["audit", str(PROMPT_MALO), "--fail-below", "70"])

        self.assertEqual(code, 2)
        self.assertIn("Quality Score:", stdout.getvalue())

    def test_cli_diff_json(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(["diff", str(PROMPT_MALO), str(PROMPT_PRO), "--json"])

        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(payload["v2_score"], 100)
        self.assertEqual(len(payload["dimensions_gained"]), 6)

    def test_cli_missing_file_returns_1(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = main(["audit", "no-existe-prompt.md"])

        self.assertEqual(code, 1)
        self.assertIn("Error:", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
