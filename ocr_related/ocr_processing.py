# ocr_processor.py

import os
from pathlib import Path
import json
from typing import List, Dict, Optional, Set
from mistralai import Mistral


class OCRLocalProcessor:
    """
    A class to handle OCR processing of local PDF files using the Mistral OCR API.
    It maintains a log of processed files to prevent duplicate processing.
    """

    def __init__(self, api_key: str, output_dir: str = "ocr_results"):
        """
        Initialize the OCR processor with API credentials and an output directory.

        Args:
            api_key (str): Mistral API key.
            output_dir (str): Directory where OCR results and logs are stored.
        """
        self.client = Mistral(api_key=api_key)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.log_file = self.output_dir / "processed_files.log"
        self._init_log_file()

    def _init_log_file(self) -> None:
        """Initialize the log file that tracks already processed PDFs."""
        if not self.log_file.exists():
            with open(self.log_file, "w", encoding="utf-8") as f:
                f.write("")

    def _get_processed_files(self) -> Set[str]:
        """Retrieve the set of filenames already processed from the log file."""
        with open(self.log_file, "r", encoding="utf-8") as f:
            return set(line.strip() for line in f if line.strip())

    def _log_processed_file(self, filename: str) -> None:
        """Append a processed filename to the log file."""
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(f"{filename}\n")

    def _ocr_response_to_dict(self, ocr_response) -> Dict:
        """
        Convert an OCR response object into a JSON-serializable dictionary.

        Args:
            ocr_response: Response object returned by Mistral OCR.

        Returns:
            dict: JSON-serializable dictionary representation of the OCR response.
        """

        def make_serializable(obj):
            """Recursively convert objects to JSON-serializable format."""
            if hasattr(obj, 'model_dump'):  # Pydantic models
                return obj.model_dump()
            elif hasattr(obj, '__dict__'):  # Custom Python objects
                return {key: make_serializable(value) for key, value in obj.__dict__.items()}
            elif isinstance(obj, list):
                return [make_serializable(item) for item in obj]
            elif isinstance(obj, dict):
                return {key: make_serializable(value) for key, value in obj.items()}
            elif isinstance(obj, (str, int, float, bool, type(None))):
                return obj
            else:
                # Convert unsupported types to string as a fallback
                return str(obj)

        try:
            return make_serializable(ocr_response)
        except Exception as e:
            print(f"Warning: Could not fully serialize OCR response: {e}")
            return {"raw_response": str(ocr_response)}

    def process_single_pdf(self, pdf_path: Path) -> Optional[Dict]:
        """
        Process a single PDF file using Mistral OCR.

        Args:
            pdf_path (Path): Path to the PDF file to process.

        Returns:
            dict or None: OCR response as a dictionary, or None if processing fails.
        """
        try:
            uploaded_pdf = self.client.files.upload(
                file={
                    "file_name": str(pdf_path),
                    "content": open(str(pdf_path), "rb"),
                },
                purpose="ocr"
            )
            signed_url = self.client.files.get_signed_url(file_id=uploaded_pdf.id)

            ocr_response = self.client.ocr.process(
                model="mistral-ocr-latest",
                document={
                    "type": "document_url",
                    "document_url": signed_url.url,
                },
                include_image_base64=True
            )
            return self._ocr_response_to_dict(ocr_response)
        except Exception as e:
            print(f"Error while processing {pdf_path}: {e}")
            return None

    def process_pdf_directory(self, input_dir: str, force: bool = False) -> List[Dict]:
        """
        Iterate through a directory of PDF files and process only new or unprocessed files.
        If `force=True`, all files will be reprocessed regardless of previous status.

        Args:
            input_dir (str): Directory containing PDF files to process.
            force (bool): If True, reprocess all PDFs even if they were previously processed.

        Returns:
            List[Dict]: A list of result dictionaries containing file names, output paths, and statuses.
        """
        input_path = Path(input_dir)
        processed_files = self._get_processed_files() if not force else set()
        results = []

        for pdf_file in input_path.glob("*.pdf"):
            if pdf_file.name not in processed_files or force:
                print(f"Processing {pdf_file.name}...")
                ocr_result = self.process_single_pdf(pdf_file)
                if ocr_result:
                    output_file = self.output_dir / f"{pdf_file.stem}.json"
                    with open(output_file, "w", encoding="utf-8") as f:
                        json.dump(ocr_result, f, indent=2, ensure_ascii=False)
                    self._log_processed_file(pdf_file.name)
                    results.append({"file": pdf_file.name, "result": str(output_file), "status": "OK"})
                else:
                    results.append({"file": pdf_file.name, "status": "ERROR"})
            else:
                print(f"{pdf_file.name} already processed, skipping.")
                results.append({"file": pdf_file.name, "status": "ALREADY_PROCESSED"})

        return results

    @staticmethod
    def list_pdf_files(input_dir: str) -> List[str]:
        """
        List all PDF files in a given directory.

        Args:
            input_dir (str): Directory path to search for PDF files.

        Returns:
            List[str]: List of PDF filenames found in the directory.
        """
        return [f.name for f in Path(input_dir).glob("*.pdf")]
