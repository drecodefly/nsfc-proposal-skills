"""Behavior checks for obvious provenance and year mistakes."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_ledger.py"
SPEC = importlib.util.spec_from_file_location("check_ledger", SCRIPT)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


def item(status="standing_official", source_year=2026, source_url=None):
    return {
        "topic": "面上项目申请条件",
        "status": status,
        "rule_summary": "申请人应具备相应研究经历与规定的职称、学位或推荐条件。",
        "source_type": "standing_rule",
        "source_title": "国家自然科学基金面上项目管理办法",
        "source_url": source_url or "https://www.nsfc.gov.cn/p1/2871/2874/2882/69566.html",
        "source_year": source_year,
        "published_on": "2026-03-10",
        "locator": "第六条",
        "verified_on": "2026-12-15",
        "needed_fact": "",
        "action": "2027 年提交前复核是否修订",
    }


def ledger(entry):
    return {"target_year": 2027, "project_type": "面上项目",
            "checked_on": "2026-12-15", "items": [entry]}


class PolicyLedgerTests(unittest.TestCase):
    def test_prior_year_annual_rule_cannot_be_marked_current(self):
        entry = item(status="current_official")
        entry["source_type"] = "annual_guide"
        errors = policy.validate(ledger(entry))
        self.assertTrue(any("非目标年度" in message for message in errors))

    def test_standing_official_rule_can_be_recorded_for_later_year(self):
        self.assertEqual(policy.validate(ledger(item())), [])

    def test_unofficial_domain_cannot_confirm_rule(self):
        entry = item(source_url="https://example.com/2026-rule")
        self.assertTrue(any("官方来源" in message for message in policy.validate(ledger(entry))))

    def test_missing_applicant_facts_are_distinct_from_verified_rule(self):
        entry = item(status="needs_applicant_info")
        entry["needed_fact"] = "申请人职称、学位及推荐人情况"
        self.assertEqual(policy.validate(ledger(entry)), [])
        report = policy.render(ledger(entry), [])
        self.assertIn("待申请人信息", report)
        self.assertIn("申请人职称", report)

    def test_future_publication_date_is_flagged(self):
        entry = item()
        entry["published_on"] = "2027-01-15"
        self.assertTrue(any("published_on 晚于" in message for message in policy.validate(ledger(entry))))

    def test_init_creates_a_pending_not_a_confirmed_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "ledger.json"
            code = policy.main(["--init", "--year", "2027", "--project-type", "面上项目",
                                "--checked-on", "2026-12-15", "--output", str(output)])
            created = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(len(created["items"]), 8)
        self.assertTrue(all(entry["status"] == "unverified" for entry in created["items"]))
        self.assertEqual(policy.validate(created), [])


if __name__ == "__main__":
    unittest.main()
