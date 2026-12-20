"""Static checks for the Odoo lab XML shipped with this change."""
import ast
import csv
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE = ROOT / "coop_education"


class LabModuleStaticTests(unittest.TestCase):
    def test_manifest_references_existing_data_files(self):
        manifest = ast.literal_eval((MODULE / "__manifest__.py").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "20.0.1.0.20")
        for relative in manifest["data"]:
            self.assertTrue((MODULE / relative).is_file(), relative)

    def test_lab_seed_contains_twenty_published_unique_assignments(self):
        root = ET.parse(MODULE / "data" / "ai_agents_labs.xml").getroot()
        records = root.findall(".//record[@model='coop.education.lab']")
        self.assertEqual(len(records), 20)
        codes = [
            record.findtext("field[@name='code']")
            for record in records
        ]
        self.assertEqual(len(set(codes)), 20)
        self.assertTrue(all(code.startswith("LAB-") for code in codes))
        self.assertTrue(all(
            record.findtext("field[@name='state']") == "published"
            for record in records
        ))

    def test_lab02_has_registered_runner_suite(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        self.assertIn("'LAB-02':", model)
        self.assertIn('("LAB-02", "lab-02-v1")', runner)
        self.assertTrue((ROOT / "services" / "ai_agents_runner" / "suites" / "lab_02_harness.py").is_file())

    def test_lab03_has_registered_runner_suite(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        self.assertIn("'LAB-03':", model)
        self.assertIn('("LAB-03", "lab-03-v1")', runner)
        self.assertTrue((ROOT / "services" / "ai_agents_runner" / "suites" / "lab_03_harness.py").is_file())

    def test_lab04_has_registered_runner_suite(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        self.assertIn("'LAB-04':", model)
        self.assertIn('("LAB-04", "lab-04-v1")', runner)
        self.assertTrue((ROOT / "services" / "ai_agents_runner" / "suites" / "lab_04_harness.py").is_file())

    def test_lab05_has_registered_runner_suite(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        self.assertIn("'LAB-05':", model)
        self.assertIn('("LAB-05", "lab-05-v1")', runner)
        self.assertTrue((ROOT / "services" / "ai_agents_runner" / "suites" / "lab_05_harness.py").is_file())

    def test_stale_running_attempts_are_recovered_without_retry(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        self.assertIn("started_at = fields.Datetime", model)
        self.assertIn("def _cron_recover_stale_attempts(self):", model)
        self.assertIn("self._cron_recover_stale_attempts()", model)
        self.assertIn("'started_at': fields.Datetime.now()", model)
        self.assertIn("'state': 'submitted', 'started_at': False", model)

    def test_lab18_to_lab20_have_registered_runner_suites(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        for code, version in (("LAB-18", "lab-18-v1"), ("LAB-19", "lab-19-v1"), ("LAB-20", "lab-20-v1")):
            self.assertIn(f"'{code}':", model)
            self.assertIn(f'("{code}", "{version}")', runner)
            suite = ROOT / "services" / "ai_agents_runner" / "suites" / f"lab_{code[-2:]}_harness.py"
            self.assertTrue(suite.is_file())

    def test_lab15_to_lab17_have_registered_runner_suites(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        for code, version in (("LAB-15", "lab-15-v1"), ("LAB-16", "lab-16-v1"), ("LAB-17", "lab-17-v1")):
            self.assertIn(f"'{code}':", model)
            self.assertIn(f'("{code}", "{version}")', runner)
            suite = ROOT / "services" / "ai_agents_runner" / "suites" / f"lab_{code[-2:]}_harness.py"
            self.assertTrue(suite.is_file())

    def test_lab12_to_lab14_have_registered_runner_suites(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        for code, version in (("LAB-12", "lab-12-v1"), ("LAB-13", "lab-13-v1"), ("LAB-14", "lab-14-v1")):
            self.assertIn(f"'{code}':", model)
            self.assertIn(f'("{code}", "{version}")', runner)
            suite = ROOT / "services" / "ai_agents_runner" / "suites" / f"lab_{code[-2:]}_harness.py"
            self.assertTrue(suite.is_file())

    def test_lab09_to_lab11_have_registered_runner_suites(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        for code, version in (("LAB-09", "lab-09-v1"), ("LAB-10", "lab-10-v1"), ("LAB-11", "lab-11-v1")):
            self.assertIn(f"'{code}':", model)
            self.assertIn(f'("{code}", "{version}")', runner)
            suite = ROOT / "services" / "ai_agents_runner" / "suites" / f"lab_{code[-2:]}_harness.py"
            self.assertTrue(suite.is_file())

    def test_lab07_and_lab08_have_registered_runner_suites(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        for code, version in (("LAB-07", "lab-07-v1"), ("LAB-08", "lab-08-v1")):
            self.assertIn(f"'{code}':", model)
            self.assertIn(f'("{code}", "{version}")', runner)
            suite = ROOT / "services" / "ai_agents_runner" / "suites" / f"lab_{code[-2:]}_harness.py"
            self.assertTrue(suite.is_file())

    def test_lab06_has_registered_runner_suite(self):
        model=(MODULE/"models"/"lab.py").read_text(encoding="utf-8")
        runner=(ROOT/"services"/"ai_agents_runner"/"runner.py").read_text(encoding="utf-8")
        self.assertIn("'LAB-06':",model)
        self.assertIn('("LAB-06", "lab-06-v1")',runner)
        self.assertTrue((ROOT/"services"/"ai_agents_runner"/"suites"/"lab_06_harness.py").is_file())

    def test_course_has_ascii_slug_and_upgrade_migration(self):
        course_xml = ET.parse(MODULE / "data" / "ai_agents_course.xml").getroot()
        course = course_xml.find(".//record[@id='course_ai_agents']")
        self.assertIsNotNone(course)
        self.assertEqual(
            course.findtext("field[@name='seo_name']"),
            "ai-agents-from-basics-to-production",
        )
        migration = MODULE / "migrations" / "20.0.1.0.4" / "post-migrate.py"
        self.assertIn(
            "ai-agents-from-basics-to-production",
            migration.read_text(encoding="utf-8"),
        )

    def test_odoo20_ir_access_csv_enforces_lab_and_attempt_domains(self):
        with (MODULE / "security" / "ir.access.csv").open(encoding="utf-8", newline="") as stream:
            rows = {row["id"]: row for row in csv.DictReader(stream)}
        self.assertEqual(len(rows), 6)
        for access_id in ("access_coop_education_lab_user", "access_coop_education_lab_portal"):
            row = rows[access_id]
            self.assertEqual(row["operation"], "r")
            self.assertIn("published", row["domain"])
            self.assertIn("channel_id.is_published", row["domain"])
        for access_id in ("access_coop_education_attempt_user", "access_coop_education_attempt_portal"):
            row = rows[access_id]
            self.assertEqual(row["operation"], "cr")
            self.assertIn("user.id", row["domain"])
        self.assertEqual(rows["access_coop_education_lab_system"]["operation"], "crud")
        self.assertEqual(rows["access_coop_education_attempt_system"]["operation"], "crud")
        self.assertFalse((MODULE / "security" / "lab_rules.xml").exists())

    def test_student_page_explains_runner_is_not_connected(self):
        template = (MODULE / "views" / "lab_templates.xml").read_text(encoding="utf-8")
        self.assertIn("Сейчас код только сохраняется в Odoo и не исполняется", template)
        self.assertIn("после подключения runner", template.casefold())

    def test_attempt_limits_are_locked_and_batch_aware(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        self.assertIn("FOR UPDATE", model)
        self.assertIn("requested_by_lab", model)
        self.assertIn("existing_count + requested_count > lab.max_attempts", model)
        self.assertIn("len(source_code.encode('utf-8'))", model)

    def test_runner_response_is_validated_before_storing(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        for required_check in (
            "len(response_body) > 200_000",
            "not isinstance(stdout, str)",
            "not isinstance(stderr, str)",
            "not isinstance(execution_time_ms, int)",
            "not 0 <= execution_time_ms <= 60_000",
        ):
            with self.subTest(check=required_check):
                self.assertIn(required_check, model)

    def test_lab_attempts_support_server_side_partial_grading(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        for required in (
            "TRUSTED_SUITES",
            "'lab-01-v1'",
            "evaluation.get('suite_version')",
            "set(by_id) != set(expected_ids)",
            "round(lab.points * passed_count / total_count, 2)",
            "'state': 'passed' if all_passed else 'failed'",
        ):
            with self.subTest(required=required):
                self.assertIn(required, model)

    def test_lab_grades_credit_only_best_score_delta_as_platform_karma(self):
        model = (MODULE / "models" / "lab.py").read_text(encoding="utf-8")
        manifest = ast.literal_eval((MODULE / "__manifest__.py").read_text(encoding="utf-8"))
        self.assertIn("from . import karma", (MODULE / "models" / "__init__.py").read_text(encoding="utf-8"))
        self.assertIn("'gamification'", manifest["depends"])
        for required in (
            "def _award_lab_karma(self, score):",
            "FOR UPDATE",
            "MAX(score)",
            "evaluation_status = 'graded'",
            "current_points - previous_points",
            "source=self",
            "'karma_processed': True",
        ):
            with self.subTest(required=required):
                self.assertIn(required, model)
        karma_model = (MODULE / "models" / "karma.py").read_text(encoding="utf-8")
        self.assertIn("coop.education.attempt", karma_model)
        template = (MODULE / "views" / "lab_templates.xml").read_text(encoding="utf-8")
        self.assertIn("attempt.karma_gain", template)

    def test_student_portal_displays_points_and_test_breakdown(self):
        template = (MODULE / "views" / "lab_templates.xml").read_text(encoding="utf-8")
        self.assertIn("attempt.score", template)
        self.assertIn("attempt.checks_passed", template)
        self.assertIn("attempt.evaluation_details", template)

    def test_runner_accepts_only_registered_suite_and_has_harness(self):
        runner = (ROOT / "services" / "ai_agents_runner" / "runner.py").read_text(encoding="utf-8")
        self.assertIn('("LAB-01", "lab-01-v1")', runner)
        self.assertTrue((ROOT / "services" / "ai_agents_runner" / "suites" / "lab_01_harness.py").is_file())

    def test_new_lab_xml_is_well_formed(self):
        for relative in (
            "data/ai_agents_labs.xml",
            "data/lab_runner_cron.xml",
            "views/lab_views.xml",
            "views/lab_templates.xml",
        ):
            with self.subTest(path=relative):
                ET.parse(MODULE / relative)


if __name__ == "__main__":
    unittest.main()
