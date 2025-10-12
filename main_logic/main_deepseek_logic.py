import pathlib
import tempfile
import sys
from typing import List, Optional
import json
import os
from pathlib import Path
from openai import OpenAI
from config import ROOT_DIR
from pdf_cache import get_pdf_cache_path
import re

# Ensure project root is importable
sys.path.append(str(ROOT_DIR))
from pdf_cropper import find_section_pages, extract_section_as_pdf


def get_ocr_text_for_medicine(medicine_name: str, ocr_results_dir: str = None) -> Optional[str]:
    """
    Retrieve OCR text for a given medicine.

    Args:
        medicine_name: Medicine name.
        ocr_results_dir: Directory containing OCR results.

    Returns:
        Extracted OCR text as a string, or None if not found.

    Raises:
        FileNotFoundError: If no OCR file is found for this medicine.
        RuntimeError: If reading/extracting text from the OCR file fails.
    """
    # Determine OCR directory path
    if ocr_results_dir is None:
        current_dir = Path(__file__).parent
        possible_paths = [
            current_dir / "../ocr_related/ocr_results",
            current_dir.parent / "ocr_related/ocr_results",
            Path("./ocr_related/ocr_results"),
            Path("../ocr_related/ocr_results"),
        ]

        ocr_dir = None
        for path in possible_paths:
            if path.exists():
                ocr_dir = path
                break

        if ocr_dir is None:
            raise FileNotFoundError(f"OCR directory not found. Paths tested: {[str(p) for p in possible_paths]}")
    else:
        ocr_dir = Path(ocr_results_dir)

    if not ocr_dir.exists():
        raise FileNotFoundError(f"OCR directory not found: {ocr_dir.absolute()}")

    print(f"OCR directory found: {ocr_dir.absolute()}")

    # Normalize medicine name to find the OCR file
    normalized_name = medicine_name.lower().replace(" ", "_").replace("-", "_").replace("(", "").replace(")", "")

    # Try to find a matching OCR file
    ocr_files = list(ocr_dir.glob(f"{normalized_name}_section4.8_*.json"))

    if not ocr_files:
        # Try a looser search
        ocr_files = list(ocr_dir.glob(f"*{normalized_name}*_section4.8_*.json"))

    if not ocr_files:
        # List available files to help diagnose
        available_files = list(ocr_dir.glob("*.json"))
        available_names = [f.name for f in available_files[:10]]
        raise FileNotFoundError(
            f"No OCR file found for '{medicine_name}' (normalized: '{normalized_name}')\n"
            f"Available files ({len(available_files)}): {available_names}"
        )

    # Use the first match
    ocr_file = ocr_files[0]
    print(f"OCR file found: {ocr_file.name}")

    try:
        with open(ocr_file, 'r', encoding='utf-8') as f:
            ocr_data = json.load(f)

        # Extract text according to the OCR data structure
        extracted_text = extract_text_from_ocr_data(ocr_data)

        if not extracted_text:
            raise ValueError(f"No text found in OCR file: {ocr_file.name}")

        print(f"OCR text extracted: {len(extracted_text)} characters")
        return extracted_text

    except Exception as e:
        raise RuntimeError(f"OCR read error for {medicine_name}: {e}")



def extract_text_from_ocr_data(ocr_data: dict) -> str:
    """
    Extract text between "4.8 Undesirable effects" and "4.9 Overdose" if present;
    otherwise return all structured text.

    Args:
        ocr_data: OCR data in JSON form.

    Returns:
        Extracted text between the two sections, or all structured text if the section is not found.
    """
    extracted_texts = []

    def extract_recursive(data, path=""):
        """Recursively extract text-like fields from the OCR structure."""
        if isinstance(data, dict):
            for key, value in data.items():
                if key.lower() in ['text', 'content', 'page_text', 'extracted_text', 'ocr_text', 'full_text', 'markdown']:
                    if isinstance(value, str) and value.strip():
                        extracted_texts.append(value.strip())
                elif isinstance(value, (dict, list)):
                    extract_recursive(value, f"{path}.{key}" if path else key)
                elif isinstance(value, str) and len(value) > 50:
                    extracted_texts.append(value.strip())

        elif isinstance(data, list):
            for i, item in enumerate(data):
                extract_recursive(item, f"{path}[{i}]")

    extract_recursive(ocr_data)
    full_text = "\n".join(extracted_texts)

    # Regex search for the section (case-insensitive, allows multiple spaces/newlines)
    pattern = re.compile(
        r'4\.8\s+undesirable\s+effects.*?(?=4\.9\s+overdose)',
        re.IGNORECASE | re.DOTALL
    )
    match = pattern.search(full_text)
    if match:
        return match.group(0).strip()

    # If not found, return all previously collected structured text
    extracted_texts = []
    extract_recursive(ocr_data)
    if extracted_texts:
        return "\n".join(extracted_texts)

    return ""


def build_enhanced_prompt_with_ocr(base_prompt: str, medicine_name: str, ocr_results_dir: str = None) -> str:
    """
    Build an enriched prompt that includes OCR text for the medicine.

    Args:
        base_prompt: Base prompt content.
        medicine_name: Name of the medicine.
        ocr_results_dir: Directory containing OCR results.

    Returns:
        A full prompt string including OCR content.

    Raises:
        FileNotFoundError: If no OCR file is found.
        RuntimeError: If text extraction fails.
    """
    print(f"Building enriched prompt with OCR for: {medicine_name}")

    # Retrieve OCR text (will raise if not found)
    ocr_text = get_ocr_text_for_medicine(medicine_name, ocr_results_dir)

    # Build the enriched prompt
    enhanced_prompt = f"""{base_prompt}

# OCR TEXT FOR SECTION 4.8
{ocr_text}
"""

    print(f"Enriched prompt created ({len(enhanced_prompt):,} characters)")
    print(enhanced_prompt)
    return enhanced_prompt


def process_pdf_with_cropping_cached(pdf_path: pathlib.Path, prompt: str, model, attempts: int = 0) -> str:
    """
    Process a PDF with caching and mandatory OCR availability.
    Requires OCR text to exist; otherwise, raises an exception and stops.

    Args:
        pdf_path: Path to the PDF to process.
        prompt: Base prompt to be enriched with OCR text.
        model: Unused here (kept for interface compatibility).
        attempts: Retry counter (kept for interface compatibility).

    Returns:
        LLM response text.

    Raises:
        FileNotFoundError/RuntimeError for OCR problems, RuntimeError for other failures.
    """
    try:
        # Extract medicine name from the PDF filename
        medicine_name = pdf_path.stem.replace("_", " ")

        # Enrich prompt with OCR (will raise if OCR not found)
        try:
            enhanced_prompt = build_enhanced_prompt_with_ocr(prompt, medicine_name)
            print(f"Prompt enriched with OCR for {medicine_name}")
        except (FileNotFoundError, RuntimeError) as e:
            print(f"OCR error: {e}")
            raise e

        # Continue with cached cropping logic if OCR is available
        cache_path = get_pdf_cache_path(pdf_path)

        if cache_path.exists():
            print(f"Cropped PDF found in cache: {cache_path.name}")
            cache_size = cache_path.stat().st_size / (1024 * 1024)
            print(f"Using cache ({cache_size:.1f} MB)")

        else:
            print("Cache not found, extracting section 4.8...")

            section_pages = find_section_pages(str(pdf_path))

            if not section_pages:
                print("Section 4.8 not found, using the full PDF")
            else:
                print(f"Section found: {len(section_pages)} pages {section_pages}")

                # Extend page range if multiple pages are found
                if len(section_pages) > 1:
                    min_page = min(section_pages)
                    max_page = max(section_pages)
                    extended_pages = list(range(min_page, max_page + 1))

                    try:
                        import PyPDF2
                        with open(pdf_path, 'rb') as f:
                            pdf_reader = PyPDF2.PdfReader(f)
                            total_pages = len(pdf_reader.pages)

                        if max_page < total_pages - 1:
                            extended_pages.append(max_page + 1)
                    except Exception as e:
                        print(f"Unable to check total number of pages: {e}")

                    section_pages = extended_pages

                print(f"Final pages for extraction: {section_pages}")

                try:
                    extract_section_as_pdf(str(pdf_path), str(cache_path), section_pages)

                    if cache_path.exists():
                        cache_size = cache_path.stat().st_size / (1024 * 1024)
                        print(f"Cropped PDF saved to cache: {cache_size:.1f} MB")
                    else:
                        raise Exception("Failed to create cache")

                except Exception as e:
                    print(f"Error creating cache: {e}")

        # Call DeepSeek API with the enriched prompt
        print("Sending to DEEPSEEK API with OCR-enriched prompt...")
        client = OpenAI(api_key="key here", base_url="https://api.deepseek.com")

        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": enhanced_prompt},
                {"role": "user", "content": ""},
            ],
            stream=False,
            max_tokens=8192
        )

        return response.choices[0].message.content

    except (FileNotFoundError, RuntimeError) as ocr_error:
        # OCR-related errors: stop processing
        print(f"Processing stopped: {ocr_error}")
        raise ocr_error

    except Exception as e:
        # Other errors: surface as RuntimeError
        print(f"Error during processing: {e}")
        raise RuntimeError(f"Processing failed for {pdf_path.name}: {e}")


def test_ocr_availability(medicine_name: str = None, ocr_results_dir: str = None) -> dict:
    """
    Test whether OCR is available for a given medicine.

    Args:
        medicine_name: Medicine name to test.
        ocr_results_dir: OCR results directory.

    Returns:
        Dict with availability, file info, text length, and any error message.
    """
    result = {
        "medicine_name": medicine_name,
        "ocr_available": False,
        "ocr_file": None,
        "text_length": 0,
        "error": None
    }

    try:
        ocr_text = get_ocr_text_for_medicine(medicine_name, ocr_results_dir)
        result["ocr_available"] = True
        result["text_length"] = len(ocr_text)
        print(f"OCR available for {medicine_name}")

    except Exception as e:
        result["error"] = str(e)
        print(f"OCR not available for {medicine_name}: {e}")

    return result


if __name__ == "__main__":
    # Simple OCR availability test routine
    print("Running OCR availability test...")
    test_results = []

    test_medicines = ["abasaglar", "actraphane", "advagraf", "abilify"]

    for medicine in test_medicines:
        result = test_ocr_availability(medicine)
        test_results.append(result)

    # Summary
    available = [r for r in test_results if r["ocr_available"]]
    unavailable = [r for r in test_results if not r["ocr_available"]]

    print("\nOCR test summary:")
    print(f"  Available:     {len(available)}")
    print(f"  Not available: {len(unavailable)}")

    if available:
        print("\nOCR AVAILABLE:")
        for r in available:
            print(f"  - {r['medicine_name']}: {r['text_length']:,} characters")

    if unavailable:
        print("\nOCR NOT AVAILABLE:")
        for r in unavailable:
            print(f"  - {r['medicine_name']}: {r['error']}")
