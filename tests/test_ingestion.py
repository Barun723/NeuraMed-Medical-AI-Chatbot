import unittest
from unittest.mock import patch

from app.common.custom_exception import CustomException
from app.components import data_loader
from app.components.load_pdf import create_text_chunks, load_pdf


class IngestionTests(unittest.TestCase):
    def test_missing_data_directory_fails_clearly(self):
        with patch("app.components.load_pdf.os.path.isdir", return_value=False):
            with self.assertRaisesRegex(CustomException, "Data path"):
                load_pdf()

    def test_empty_pdf_directory_fails_clearly(self):
        with patch("app.components.load_pdf.os.path.isdir", return_value=True), patch(
            "app.components.load_pdf.DirectoryLoader"
        ) as loader_factory:
            loader_factory.return_value.load.return_value = []
            with self.assertRaisesRegex(CustomException, "No readable PDF files"):
                load_pdf()

    def test_empty_documents_are_not_silently_accepted(self):
        with self.assertRaisesRegex(CustomException, "No documents"):
            create_text_chunks([])

    def test_ingestion_command_propagates_processing_failure(self):
        with patch.object(data_loader, "load_pdf", side_effect=RuntimeError("fixture failure")):
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                data_loader.process_and_store_pdfs()


if __name__ == "__main__":
    unittest.main()