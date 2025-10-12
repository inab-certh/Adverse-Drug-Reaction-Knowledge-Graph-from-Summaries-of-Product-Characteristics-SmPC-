# pdf_processing.py

import pathlib
import tempfile
import sys
from typing import List

from config import ROOT_DIR
from pdf_cache import get_pdf_cache_path

# Make sure the project root is importable by Python
sys.path.append(str(ROOT_DIR))
from pdf_cropper import find_section_pages, extract_section_as_pdf


def process_pdf_with_cropping_cached(pdf_path: pathlib.Path, prompt: str, model, attempts: int = 0) -> str:
    """
    Process a PDF with a disk cache for the cropped section.

    Workflow:
      1) Compute the cache path for the cropped PDF (section 4.8).
      2) If the cropped PDF is already in cache, load it; otherwise:
         - Detect the pages belonging to section 4.8,
         - Optionally extend the page range by one page to capture spillover,
         - Extract those pages into a new cropped PDF and save it to the cache.
      3) Send either the cached/cropped PDF or the full PDF to the model along with the prompt.
      4) Return the model's text response.

    Notes:
      - If section 4.8 cannot be detected, the full PDF is sent to the model.
      - Errors during cache creation fall back to using the full PDF.
      - This function assumes 'model' exposes a .generate_content([...]) method compatible with PDF input.
    """
    try:
        # 1) Check whether a cropped PDF already exists in the cache for this input
        cache_path = get_pdf_cache_path(pdf_path)

        if cache_path.exists():
            print(f"   Cached cropped PDF found: {cache_path.name}")

            # Read the cached cropped PDF bytes into memory
            with open(cache_path, "rb") as f:
                cached_pdf_data = f.read()

            # Build the content payload for the model
            pdf_content = {
                "mime_type": "application/pdf",
                "data": cached_pdf_data
            }

            print(f"   Using cache ({len(cached_pdf_data) / (1024*1024):.1f} MB)")

        else:
            print(f"   Cache not found, extracting section 4.8...")

            # 2) Detect section 4.8 pages in the source PDF
            section_pages = find_section_pages(str(pdf_path))

            if not section_pages:
                # If the section is not found, send the entire PDF
                print(f"   Section 4.8 not found, using full PDF")
                pdf_content = {
                    "mime_type": "application/pdf",
                    "data": pdf_path.read_bytes()
                }
            else:
                print(f"   Section found: {len(section_pages)} pages {section_pages}")

                # Optionally extend the contiguous page range to include a possible trailing page
                original_pages = section_pages.copy()

                if len(section_pages) > 1:
                    min_page = min(section_pages)
                    max_page = max(section_pages)
                    extended_pages = list(range(min_page, max_page + 1))

                    # Try to append the page immediately after the detected range if it exists
                    try:
                        import PyPDF2
                        with open(pdf_path, 'rb') as f:
                            pdf_reader = PyPDF2.PdfReader(f)
                            total_pages = len(pdf_reader.pages)

                        if max_page < total_pages - 1:
                            extended_pages.append(max_page + 1)
                    except Exception as e:
                        # Non-fatal: if page count cannot be checked, just proceed without extension
                        print(f"   Unable to verify total number of pages: {e}")

                    section_pages = extended_pages

                print(f"   Final pages for extraction: {section_pages}")

                try:
                    # Extract the selected pages to the cache file
                    extract_section_as_pdf(str(pdf_path), str(cache_path), section_pages)

                    if cache_path.exists():
                        cache_size = cache_path.stat().st_size / (1024*1024)
                        print(f"   Cropped PDF saved to cache: {cache_size:.1f} MB")

                        with open(cache_path, "rb") as f:
                            cropped_pdf_data = f.read()

                        pdf_content = {
                            "mime_type": "application/pdf",
                            "data": cropped_pdf_data
                        }
                    else:
                        # If for any reason the cache file wasn't created, fall back to full PDF
                        raise Exception("Cache creation failed")

                except Exception as e:
                    # Any error during cropping/cache creation results in using the full PDF
                    print(f"   Error creating cache: {e}")
                    pdf_content = {
                        "mime_type": "application/pdf",
                        "data": pdf_path.read_bytes()
                    }

        # 3) Send the (cropped or full) PDF along with the prompt to the model
        print(f"   Sending to Gemini API...")
        response = model.generate_content([pdf_content, prompt])

        # Explicitly free the PDF payload to reduce peak memory usage on large batches
        del pdf_content

        # 4) Return the model response text
        return response.text

    except Exception as e:
        # On any unexpected error, fall back to sending the full PDF once
        print(f"   Error during processing: {e}")
        pdf_content = {
            "mime_type": "application/pdf",
            "data": pdf_path.read_bytes()
        }
        response = model.generate_content([pdf_content, prompt])
        return response.text
