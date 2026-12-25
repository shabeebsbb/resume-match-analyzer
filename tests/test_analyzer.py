"""Unit tests for the Resume Match Analyzer engine, skills matcher, and parser."""

from __future__ import annotations

import io
import unittest
import zipfile
import zlib

from analyzer import ExtractionError, analyze_resume, extract_text_from_bytes
from analyzer.skills import extract_skills

STRONG_RESUME = """
Alex Rivera
alex.rivera@example.com | (555) 123-4567 | github.com/alexrivera | linkedin.com/in/alexrivera

SUMMARY
Senior Backend Engineer with 6+ years of experience building scalable APIs with Python, FastAPI, PostgreSQL, Docker, and AWS.

SKILLS
Python, FastAPI, REST APIs, PostgreSQL, Redis, Docker, Kubernetes, AWS, CI/CD, GitHub Actions, Pytest, Git, Microservices, Unit Testing

EXPERIENCE
Senior Software Engineer — CloudScale (2021 – Present)
- Architected Python microservices on Kubernetes and AWS serving 2M+ daily users.
- Reduced API latency by 40% using PostgreSQL indexing and Redis caching.
- Automated CI/CD pipelines with GitHub Actions and Docker, cutting deploy times by 65%.
- Mentored 3 engineers and led code reviews across Agile sprints.

Software Engineer — DataBridge (2018 – 2021)
- Built REST APIs with FastAPI and SQL processing 500,000+ daily transactions.
- Increased automated test coverage to 88% with Pytest.

EDUCATION
B.S. in Computer Science — State University (2014 – 2018)
"""

TARGET_JD = """
Senior Backend Engineer

Requirements
- 4+ years of professional software engineering experience.
- Strong proficiency in Python, FastAPI, REST APIs, SQL, and PostgreSQL.
- Experience with Docker, k8s, AWS, Redis, and CI/CD pipelines.
- Experience writing unit testing and building microservices.
- Bachelor's degree in Computer Science or equivalent.

Preferred / Nice to Have
- Experience with Terraform and Apache Kafka.
- Familiarity with Prometheus or Grafana.
"""

UNRELATED_RESUME = """
Jordan Patel
Pastry Chef

Experience
Worked at a local bakery baking bread, cakes, croissants, and decorating wedding desserts for customers.
Managed oven schedules, ingredient inventory, kitchen sanitation, and seasonal menu planning.
"""


class TestSkillsExtraction(unittest.TestCase):
    def test_alias_normalization(self):
        skills = extract_skills("Deployed apps with k8s, postgres, reactjs, TypeScript, and ci/cd on aws.")
        self.assertIn("Kubernetes", skills)
        self.assertIn("PostgreSQL", skills)
        self.assertIn("React", skills)
        self.assertIn("TypeScript", skills)
        self.assertIn("CI/CD", skills)
        self.assertIn("AWS", skills)

    def test_special_character_skills(self):
        skills = extract_skills("Built services in C++, C#, .NET, and Node.js.")
        self.assertIn("C++", skills)
        self.assertIn("C#", skills)
        self.assertIn(".NET", skills)
        self.assertIn("Node.js", skills)

    def test_avoids_common_false_positives(self):
        skills = extract_skills("Let us go to market and optimize the rest of our digital strategy.")
        self.assertNotIn("Go", skills)
        self.assertNotIn("Git", skills)
        self.assertNotIn("REST APIs", skills)

    def test_case_sensitive_go_matches_when_capitalized(self):
        skills = extract_skills("Experience writing concurrent backend services in Go and Python.")
        self.assertIn("Go", skills)
        self.assertIn("Python", skills)


class TestAnalyzeEngine(unittest.TestCase):
    def test_strong_match_scores_high(self):
        report = analyze_resume(STRONG_RESUME, TARGET_JD)
        self.assertGreaterEqual(report["overall_score"], 75)
        self.assertIn(report["grade"], {"A", "B"})

        matched_names = {s["name"] for s in report["skills"]["matched"]}
        missing_names = {s["name"] for s in report["skills"]["missing"]}

        self.assertIn("Kubernetes", matched_names)
        self.assertIn("PostgreSQL", matched_names)
        self.assertIn("Python", matched_names)
        self.assertIn("Terraform", missing_names)

        # Terraform appears under "Preferred / Nice to Have".
        terraform_entry = next(s for s in report["skills"]["missing"] if s["name"] == "Terraform")
        self.assertEqual(terraform_entry["priority"], "preferred")

    def test_unrelated_resume_scores_much_lower(self):
        strong = analyze_resume(STRONG_RESUME, TARGET_JD)
        weak = analyze_resume(UNRELATED_RESUME, TARGET_JD)
        self.assertLess(weak["overall_score"], strong["overall_score"] - 35)
        self.assertTrue(len(weak["recommendations"]) >= 1)

    def test_experience_and_ats_checks(self):
        report = analyze_resume(STRONG_RESUME, TARGET_JD)
        self.assertEqual(report["experience"]["jd_required_years"], 4)
        self.assertGreaterEqual(report["experience"]["resume_detected_years"], 6)
        self.assertTrue(report["education"]["meets_requirement"])
        self.assertGreaterEqual(report["ats"]["quantified_metrics"], 4)

    def test_validation_rejects_short_inputs(self):
        with self.assertRaises(ValueError):
            analyze_resume("too short", TARGET_JD)
        with self.assertRaises(ValueError):
            analyze_resume(STRONG_RESUME, "short")


class TestDocumentParser(unittest.TestCase):
    def test_extract_txt(self):
        result = extract_text_from_bytes("resume.txt", b"Python developer with 5 years experience.")
        self.assertEqual(result["extension"], ".txt")
        self.assertIn("Python developer", result["text"])
        self.assertEqual(result["word_count"], 6)

    def test_extract_docx(self):
        buf = io.BytesIO()
        doc_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            b'<w:body>'
            b'<w:p><w:r><w:t>Jane Doe</w:t></w:r></w:p>'
            b'<w:p><w:r><w:t>Python, Docker, AWS</w:t></w:r></w:p>'
            b'</w:body></w:document>'
        )
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("word/document.xml", doc_xml)

        result = extract_text_from_bytes("candidate.docx", buf.getvalue())
        self.assertEqual(result["extension"], ".docx")
        self.assertIn("Jane Doe", result["text"])
        self.assertIn("Python, Docker, AWS", result["text"])

    def test_extract_pdf_compressed_stream(self):
        content = b"BT\n/F1 12 Tf\n(Alice Smith - Senior Python Engineer with AWS and Docker experience) Tj\nET"
        compressed = zlib.compress(content)
        pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Filter /FlateDecode >>\nstream\n" + compressed + b"\nendstream\nendobj\n%%EOF"
        result = extract_text_from_bytes("resume.pdf", pdf_bytes)
        self.assertEqual(result["extension"], ".pdf")
        self.assertIn("Alice Smith", result["text"])
        self.assertIn("Python Engineer", result["text"])

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(ExtractionError):
            extract_text_from_bytes("resume.exe", b"binary")

    def test_rejects_empty_file(self):
        with self.assertRaises(ExtractionError):
            extract_text_from_bytes("empty.txt", b"")


if __name__ == "__main__":
    unittest.main()
