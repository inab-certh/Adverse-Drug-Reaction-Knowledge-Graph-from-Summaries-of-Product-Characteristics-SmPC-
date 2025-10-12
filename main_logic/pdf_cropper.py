# pdf_cropper.py

import pdfplumber
import re
from typing import List
from PyPDF2 import PdfReader, PdfWriter
import pathlib
import logging
import os


def find_section_pages(
    pdf_path: str, start_regex: str = None, end_regex: str = None
) -> list:
    """
    Identify the page indices (0-based) that correspond to section 4.8 in a SMPC PDF.

    This version aims to reduce false positives by matching headings at the
    start of lines and by carefully detecting end boundaries.

    Parameters:
        pdf_path (str): Path to the full PDF file.
        start_regex (str, optional): Custom regex pattern for the start of the section.
                                     If None, robust defaults are used.
        end_regex (str, optional): Custom regex pattern for the end of the section.
                                   If None, robust defaults are used.

    Returns:
        list: A list of zero-based page indices that belong to section 4.8.
    """
    # Default start/end patterns used if none are provided.
    # They are anchored (^) to avoid matching "4.8" occurrences within running text.
    if start_regex is None:
        start_patterns = [
            r"^4\.8\s+Undesirable\s+effects",     # English: title case
            r"^4\.8\s+undesirable\s+effects",     # English: lowercase
            r"^4\.8\s+UNDESIRABLE\s+EFFECTS",     # English: uppercase
            r"^4\.8\s+Effets\s+indésirables",     # French: title case
            r"^4\.8\s+effets\s+indésirables",     # French: lowercase
        ]
    else:
        start_patterns = [start_regex]

    if end_regex is None:
        end_patterns = [
            r"^4\.9\s+Overdose",                  # English: title case
            r"^4\.9\s+overdose",                  # English: lowercase
            r"^4\.9\s+OVERDOSE",                  # English: uppercase
            r"^4\.9\s+Surdosage",                 # French
            r"^4\.9\s+surdosage",                 # French lowercase
            r"^4\.10\s+",                         # Next section 4.10
            r"^5\.",                              # Any section 5.x at line start
            r"^5\.0\s+",
            r"^5\.1\s+",
        ]
    else:
        end_patterns = [end_regex]

    found_pages = []

    # Open the PDF with pdfplumber to extract text page by page
    with pdfplumber.open(pdf_path) as pdf:
        start_page = None
        end_page = None

        # Iterate all pages to locate the start and subsequent end marker
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            lines = text.split('\n')

            # Look for the start of section 4.8 by scanning line-by-line
            if start_page is None:
                for line in lines:
                    line_clean = line.strip()
                    for pattern in start_patterns:
                        if re.match(pattern, line_clean, re.IGNORECASE):
                            start_page = i
                            print(f"   Debut '4.8 Undesirable effects' trouve page {i+1}: '{line_clean}'")
                            break
                    if start_page is not None:
                        break

            # After the start is found, search for the end boundary
            elif start_page is not None:
                for line in lines:
                    line_clean = line.strip()
                    for pattern in end_patterns:
                        if re.match(pattern, line_clean, re.IGNORECASE):
                            # Avoid false positives like "4.9%" inside text
                            if not re.search(r'4\.9%', line_clean):
                                end_page = i
                                print(f"   Fin trouvee page {i+1}: '{line_clean}'")
                                break
                    if end_page is not None:
                        break

                # Stop scanning once the end boundary is discovered
                if end_page is not None:
                    break

        # Build the list of pages to return
        if start_page is not None:
            if end_page is None:
                # If no explicit end was found, include up to +5 pages (capped at the document length)
                end_page = min(start_page + 6, len(pdf.pages))
                print(f"   Fin de section non trouvee, extension jusqu'a la page {end_page}")

            # Include all pages from start_page up to (but not including) end_page
            found_pages = list(range(start_page, end_page))

            # Check if the end_page still contains trailing 4.8 content before "4.9"
            if end_page < len(pdf.pages):
                page_text = pdf.pages[end_page].extract_text() or ""
                lines_before_49 = []
                for line in page_text.split('\n'):
                    if re.match(r'^4\.9\s+', line.strip(), re.IGNORECASE):
                        break
                    lines_before_49.append(line)

                content_before_49 = '\n'.join(lines_before_49).strip()
                # If there is substantial content before the "4.9" heading, include this page as well
                if len(content_before_49) > 100:  # heuristic threshold
                    found_pages.append(end_page)
                    print(f"   Page {end_page+1} ajoutee (contient fin de 4.8 avant 4.9)")

            print(f"   Section 4.8 complete: pages {min(found_pages)+1} a {max(found_pages)+1} ({len(found_pages)} pages)")
        else:
            print(f"   Section '4.8 Undesirable effects' non trouvee")

    return found_pages


def extract_section_as_pdf(input_pdf_path: str, output_pdf_path: str, page_indices: List[int]) -> None:
    """
    Extract specific pages from a PDF and save them to a new PDF.

    Parameters:
        input_pdf_path (str): Path to the source PDF.
        output_pdf_path (str): Path to the destination cropped PDF.
        page_indices (List[int]): Zero-based page indices to extract.
    """
    try:
        # Read the source PDF
        reader = PdfReader(input_pdf_path)
        writer = PdfWriter()

        # Filter indices that are within bounds
        max_page = len(reader.pages)
        valid_indices = [i for i in page_indices if 0 <= i < max_page]

        if len(valid_indices) != len(page_indices):
            invalid_indices = [i for i in page_indices if i not in valid_indices]
            print(f"   Pages invalides ignorees: {invalid_indices}")

        if not valid_indices:
            raise ValueError("Aucune page valide a extraire")

        # Add selected pages to the writer in sorted order
        for page_index in sorted(valid_indices):
            page = reader.pages[page_index]
            writer.add_page(page)

        # Ensure the output directory exists and write the new PDF
        output_path = pathlib.Path(output_pdf_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_pdf_path, 'wb') as output_file:
            writer.write(output_file)

        print(f"   PDF decoupe sauvegarde: {len(valid_indices)} pages -> {output_pdf_path}")

    except Exception as e:
        print(f"   Erreur lors de l'extraction PDF: {e}")
        raise


# Diagnostic helper tailored to observed formats
def test_real_format_detection(pdf_path: str) -> None:
    """
    Scan a PDF and report where typical 4.8/4.9/5.x patterns are found,
    then return the computed page indices for section 4.8.
    """
    patterns_to_test = [
        ("START", r"4\.8\s+Undesirable\s+effects"),
        ("START", r"4\.8\s+undesirable\s+effects"),
        ("END", r"4\.9\s+Overdose"),
        ("END", r"4\.9\s+overdose"),
        ("END", r"^\s*5\."),
    ]

    print(f"\nTEST FORMAT REEL POUR {pdf_path}")
    print("=" * 60)

    # Iterate the PDF pages and collect matches
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""

            matches_found = []
            for label, pattern in patterns_to_test:
                if re.search(pattern, text, re.IGNORECASE | re.MULTILINE):
                    matches_found.append(f"{label}: {pattern}")

            if matches_found:
                print(f"\nPAGE {i+1}:")
                for match in matches_found:
                    print(f"   {match}")

                # Print lines that likely contain the target headings for quick inspection
                lines = text.split('\n')
                for j, line in enumerate(lines):
                    if '4.8' in line or '4.9' in line or line.startswith('5.'):
                        print(f"   Ligne {j+1}: {line.strip()}")

    print("\n" + "=" * 60)
    return find_section_pages(pdf_path)


def process_pdf_folder(
    input_folder: str,
    output_folder: str,
    log_file: str = "processed_pdfs.log",
    only_files: List[str] = None
) -> None:
    """
    Process all PDFs in a folder:
      - detect section 4.8 pages,
      - extract those pages to a new PDF,
      - keep a simple log to avoid reprocessing.

    Parameters:
        input_folder (str): Directory containing input PDFs.
        output_folder (str): Directory where cropped PDFs will be written.
        log_file (str): Path to the text log of already processed filenames.
        only_files (List[str], optional): If provided, restrict processing to these filenames.
    """
    os.makedirs(output_folder, exist_ok=True)

    # Load the set of previously processed filenames (if any)
    if os.path.exists(log_file):
        with open(log_file, "r") as f:
            processed = set(f.read().splitlines())
    else:
        processed = set()

    # Collect candidate PDF filenames
    pdf_files = [
        f for f in os.listdir(input_folder)
        if f.lower().endswith(".pdf") and (only_files is None or f in only_files)
    ]

    # Iterate through PDF files and process them if not already done
    for filename in pdf_files:
        pdf_path = os.path.join(input_folder, filename)

        if filename in processed:
            print(f"Skipping already processed: {filename}")
            continue

        try:
            pages = find_section_pages(pdf_path)
            if pages:
                output_pdf = os.path.join(
                    output_folder, os.path.splitext(filename)[0] + "_section_4.8.pdf"
                )
                extract_section_as_pdf(pdf_path, output_pdf, pages)
                print(f"Cropped PDF saved: {output_pdf}")
                logging.info(f"Success: {filename}")

                # Append to the log so it won't be reprocessed next time
                with open(log_file, "a") as f:
                    f.write(filename + "\n")
            else:
                print(f"Section 4.8 not found in {filename}")
                logging.warning(f"No section found: {filename}")
        except Exception as e:
            print(f"Error processing {filename}: {e}")
            logging.error(f"Error with {filename}: {e}")
