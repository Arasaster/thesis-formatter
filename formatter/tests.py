from io import BytesIO
import os
import tempfile

from django.test import SimpleTestCase, TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import User
from django.urls import reverse
from payments.models import UserCredit
from docx import Document as DocxDocument

from .views import (
    build_formatted_docx,
    get_heading_level,
    is_junk_frontmatter_line,
    read_docx_structure,
)


class HeadingDetectionTests(SimpleTestCase):
    def test_recognises_explicit_heading_styles(self):
        self.assertEqual(get_heading_level("Heading 1", "Introduction"), 1)
        self.assertEqual(get_heading_level("Heading 2", "Background"), 2)
        self.assertEqual(get_heading_level("Heading 3", "Scope"), 3)

    def test_recognises_numbered_subheadings(self):
        self.assertEqual(get_heading_level("Normal", "2.1 Research Design"), 2)
        self.assertEqual(get_heading_level("Normal", "2.1.1 Sampling Method"), 3)

    def test_does_not_treat_sentences_or_toc_lines_as_headings(self):
        self.assertEqual(
            get_heading_level("Normal", "Chapter Five presents the summary of findings."),
            0,
        )
        self.assertEqual(get_heading_level("Normal", "Chapter One........1"), 0)


class FrontMatterFilterTests(SimpleTestCase):
    def test_filters_duplicate_cover_and_toc_content(self):
        cover = {"title": "A Study of Materials", "author": "Jane Doe"}
        self.assertTrue(is_junk_frontmatter_line("A Study of Materials", cover))
        self.assertTrue(is_junk_frontmatter_line("Jane Doe", cover))
        self.assertTrue(is_junk_frontmatter_line("Table of Contents", cover))
        self.assertTrue(is_junk_frontmatter_line("References", cover))

    def test_keeps_regular_content(self):
        self.assertFalse(
            is_junk_frontmatter_line(
                "The study examines material properties.", {"title": "", "author": ""}
            )
        )


class DocumentStructureTests(SimpleTestCase):
    def test_reads_paragraphs_and_tables_in_document_order(self):
        source = DocxDocument()
        source.add_paragraph("Project title")
        table = source.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Property"
        table.cell(0, 1).text = "Value"
        source.add_paragraph("Chapter One")

        buffer = BytesIO()
        source.save(buffer)
        buffer.seek(0)

        elements = read_docx_structure(buffer)

        self.assertEqual(
            [element["type"] for element in elements],
            ["paragraph", "table", "paragraph"],
        )
        self.assertEqual(elements[1]["data"], [["Property", "Value"]])
        self.assertEqual(elements[2]["text"], "Chapter One")


class FormattedDocumentTests(SimpleTestCase):
    def test_builds_a_readable_docx_for_supported_style(self):
        elements = [
            {"type": "paragraph", "text": "Abstract", "style": "Heading 1"},
            {"type": "paragraph", "text": "A short summary.", "style": "Normal"},
            {"type": "paragraph", "text": "Chapter One: Introduction", "style": "Heading 1"},
            {"type": "paragraph", "text": "The study begins here.", "style": "Normal"},
        ]
        metadata = {
            "cover_page": {
                "university": "Test University",
                "title": "A Test Thesis",
                "author": "Jane Doe",
                "degree": "Master of Science",
                "department": "Materials Engineering",
                "supervisor": "",
                "date": "January 2027",
            },
            "toc_entries": [],
            "changes_summary": "Applied document formatting.",
        }

        with tempfile.TemporaryDirectory() as directory:
            output_path = os.path.join(directory, "formatted.docx")
            skipped_images = build_formatted_docx(
                metadata, elements, "apa", output_path
            )

            self.assertEqual(skipped_images, [])
            self.assertTrue(os.path.exists(output_path))

            formatted = DocxDocument(output_path)
            text = "\n".join(paragraph.text for paragraph in formatted.paragraphs)
            self.assertIn("A Test Thesis", text)
            self.assertIn("Chapter One: Introduction", text)
            self.assertIn("The study begins here.", text)



class ThesisUploadValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="upload-tester", password="test-password")
        UserCredit.objects.create(user=self.user, credits=3)
        self.client.force_login(self.user)
        self.client.defaults["HTTP_X_REQUESTED_WITH"] = "XMLHttpRequest"
        self.url = reverse("formatter:upload")

    def test_rejects_missing_file(self):
        response = self.client.post(self.url, {"citation_style": "apa"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "Choose a Word document to upload.")

    def test_rejects_non_docx_extension(self):
        upload = SimpleUploadedFile("thesis.pdf", b"not a Word file")
        response = self.client.post(self.url, {"thesis": upload})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "Only .docx Word documents are supported.")

    def test_rejects_invalid_docx_package(self):
        upload = SimpleUploadedFile("thesis.docx", b"not a ZIP package")
        response = self.client.post(self.url, {"thesis": upload})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "This file is not a valid .docx Word document.")

    def test_rejects_unsupported_citation_style(self):
        upload = SimpleUploadedFile("thesis.docx", b"placeholder")
        response = self.client.post(
            self.url, {"thesis": upload, "citation_style": "unsupported"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "Choose one of the supported citation styles.")

    def test_rejects_files_over_25_mb(self):
        upload = SimpleUploadedFile("thesis.docx", b"x" * (25 * 1024 * 1024 + 1))
        response = self.client.post(self.url, {"thesis": upload})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "The document must be 25 MB or smaller.")
