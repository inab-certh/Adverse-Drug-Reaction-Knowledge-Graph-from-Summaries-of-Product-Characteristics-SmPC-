# main_logic/main_processor.py

import google.generativeai as genai
import pathlib
import shutil
from rdflib import Graph
from pathlib import Path

from config import (
    API_KEY, OUTPUT_FOLDER,
    REQUIRED_CLASSES_EXACT, OPTIONAL_CLASSES_EXACT
)
from database_utils import (
    build_superprompt, close_session,
    get_authorized_human_medicines_with_documents,
    get_medicine_statistics
)
from rdf_validation import (
    remove_turtle_beacons, validate_rdf_turtle,
    log_strict_validation
)
from pdf_processing import process_pdf_with_cropping_cached
from pdf_cache import cache_stats

def main(limit_files: int = 1462):
    """
    Main processing routine for generating RDF/Turtle from PDFs using Gemini.

    Workflow:
    1) Configure Gemini with API key and ensure output folder exists.
    2) Print database stats and fetch authorised human medicines with PDFs.
    3) For each medicine:
       - Build a personalized prompt using DB metadata.
       - Process the PDF (with cached cropping of section 4.8 if available).
       - Post-process the model response to remove Turtle beacons.
       - Validate and auto-correct RDF (logs validation details and saves invalid attempts).
    4) Print final statistics and cache stats, then close DB session.

    Args:
        limit_files: Maximum number of items to fetch from the DB (None = all).
    """
    # Configure Gemini and ensure output directory exists
    genai.configure(api_key=API_KEY)
    OUTPUT_FOLDER.mkdir(exist_ok=True)

    # Database summary
    print("Connecting to database...")
    get_medicine_statistics()

    # Fetch medicines with associated documents
    print("\nFetching authorised human medicines...")
    medicines_with_docs = get_authorized_human_medicines_with_documents(limit=limit_files)

    if not medicines_with_docs:
        print("No medicines found in the database")
        return

    print(f"{len(medicines_with_docs)} medicines with documents found")
    print(f"First medicine:  {medicines_with_docs[0][0].medicament_name}")
    print(f"Last medicine:   {medicines_with_docs[-1][0].medicament_name}")

    # Model configuration
    model = genai.GenerativeModel('gemini-2.5-flash')
    model.temperature = 0.1

    # Load base prompt template
    with open("prompt_pdf.txt", 'r', encoding='utf-8') as prompt_file:
        BASE_PROMPT = prompt_file.read()

    # Run statistics
    total_files = len(medicines_with_docs)
    processed_files = 0
    skipped_files = 0
    failed_files = 0
    missing_pdfs = 0  # PDFs not found or to be skipped
    total_corrections = 0

    # Main processing loop
    for medicine, pdf_path in medicines_with_docs:
        pdf_file = Path(pdf_path)

        # Skip if the PDF does not exist (do not fail the whole run)
        if not pdf_file.exists():
            print(f"PDF not found: {pdf_path} — skipped")
            missing_pdfs += 1
            continue

        # Normalized output filename based on the medicine name
        source_filename = (
            medicine.medicament_name
            .lower()
            .replace(" ", "_")
            .replace("-", "_")
            .replace("/", "_")
            .replace("(", "")
            .replace(")", "")
        )
        ttl_path = OUTPUT_FOLDER / f"{source_filename}.ttl"

        # Skip if already processed
        if ttl_path.exists():
            print(f"Already processed, skipping: {source_filename}.ttl")
            skipped_files += 1
            continue

        print(f"\nProcessing {medicine.medicament_name}")
        print(f"   PDF: {pdf_file.name}")
        print(f"   Output: {source_filename}.ttl")
        print(f"   Status: {medicine.Medicine_Status}")

        # Build a personalized prompt with DB-derived metadata
        PERSONALIZED_PROMPT = build_superprompt_from_medicine(medicine, BASE_PROMPT)
        print(f"   Enriched prompt built with medicine data (ID: {medicine.id})")

        attempts = 0
        max_attempts = 3
        valid = False
        response_text = None  # Holds the model response for this item

        while attempts < max_attempts and not valid:
            print(f"   Attempt {attempts + 1}/{max_attempts}")

            # Process with PDF cropping cache + model call (function decides whether to skip)
            response_text = process_pdf_with_cropping_cached(pdf_file, PERSONALIZED_PROMPT, model, attempts)

            # If the processor indicates the file should be skipped (e.g., invalid/absent OCR), move on
            if response_text is None:
                print(f"   File skipped: {pdf_file.name}")
                break  # Exit attempt loop for this file

            # Remove any "beacon" delimiters around Turtle output, if present
            clean_ttl = remove_turtle_beacons(response_text)

            # Persist preliminary TTL output
            with open(ttl_path, "w", encoding="utf-8") as f:
                f.write(clean_ttl)

            # Validate and auto-correct Turtle
            validation = validate_rdf_turtle(str(ttl_path), auto_correct=True)

            # Count applied corrections (if validator returns such details)
            corrections_count = validation.get("corrections_applied", 0)
            if corrections_count > 0:
                total_corrections += corrections_count
                print(f"   {corrections_count} typographic corrections applied")

            if validation["validation_passed"]:
                print(f"RDF OK — file {ttl_path.name} is valid.")

                if "class_details" in validation:
                    cd = validation["class_details"]
                    print(f"   Required classes: {cd['required_count']}/{cd['total_required']}")
                    if cd.get("required_found"):
                        print(f"   Found: {', '.join(cd['required_found'])}")
                    if cd.get("optional_found"):
                        print(f"   Optional: {', '.join(cd['optional_found'])}")

                valid = True
                processed_files += 1

                # Free memory explicitly (useful on large runs)
                del response_text, clean_ttl, PERSONALIZED_PROMPT
                import gc
                gc.collect()

            else:
                print(f"Invalid RDF in {ttl_path.name}")

                for error in validation["errors"]:
                    print(f"   {error}")

                # Log details and keep a copy of the invalid TTL for inspection
                try:
                    graph_for_log = Graph()
                    graph_for_log.parse(ttl_path, format="turtle")
                    total_triples = len(graph_for_log)
                except Exception:
                    total_triples = 0

                log_strict_validation(medicine.medicament_name, attempts + 1, {
                    "parse_success": validation["parse_success"],
                    "prefixes_ok": validation["prefixes_ok"],
                    "total_triples": total_triples,
                    "class_validation": validation.get("class_details", {}),
                    "validation_passed": validation["validation_passed"],
                    "errors": validation["errors"],
                    "corrections_applied": validation.get("corrections_applied", 0),
                    "corrections_list": validation.get("corrections_list", [])
                })

                error_path = OUTPUT_FOLDER / f"{source_filename}_INVALID_try{attempts + 1}.ttl"
                shutil.copy(ttl_path, error_path)
                print(f"   Invalid RDF saved to: {error_path.name}")

                attempts += 1

        # Update counters based on the outcome of this file
        if response_text is None:
            # Considered "missing/corrupted/skipped" for final accounting
            missing_pdfs += 1
        elif not valid:
            print(f"Gave up after {max_attempts} attempts for {medicine.medicament_name}.")
            failed_files += 1
            if ttl_path.exists():
                ttl_path.unlink()

    # Final summary
    print("\n" + "=" * 80)
    print("FINAL STATISTICS")
    print(f"Total medicines:                     {total_files}")
    print(f"Processed successfully:              {processed_files}")
    print(f"Already existed (skipped):           {skipped_files}")
    print(f"Missing/corrupted PDFs (skipped):    {missing_pdfs}")
    print(f"Processing failures:                 {failed_files}")
    print(f"Total typographic corrections:       {total_corrections}")

    # Adjusted success rate (ignores skipped/missing)
    files_attempted = total_files - skipped_files - missing_pdfs
    if files_attempted > 0:
        success_rate = (processed_files / files_attempted) * 100
        print(f"Success rate: {success_rate:.1f}% ({processed_files}/{files_attempted})")
    else:
        print("Success rate: 0% (no files processed)")

    print("=" * 80)

    # Display required and optional classes as a quick reminder
    print("\nSTRICTLY REQUIRED CLASSES:")
    for cls in sorted(REQUIRED_CLASSES_EXACT):
        print(f"   - {cls}")

    print("\nOPTIONAL CLASSES:")
    for cls in sorted(OPTIONAL_CLASSES_EXACT):
        print(f"   - {cls}")

    # Cache statistics for the run
    cache_stats()

    # Close DB session cleanly
    close_session()


def build_superprompt_from_medicine(medicine, base_prompt: str) -> str:
    """
    Build an enriched prompt directly from a Medicine ORM object.

    Note:
        This function mirrors the DB fields used by your pipeline.
        It leaves values as "Not specified" where information is missing.

    Args:
        medicine: Medicine ORM instance with expected attributes.
        base_prompt: Base prompt template text.

    Returns:
        Full prompt string: base prompt + DRUG INFORMATION JSON block.
    """
    import json

    medicine_info = json.dumps({
        "drug_information": {
            "id": medicine.id,
            "Drug_name": medicine.medicament_name,
            "Therapeutic_Indication": medicine.Therapeutic_indication or "Not specified",
            "InternationalNonproprietaryName": medicine.INN or "Not specified",
            "Active_Substance": medicine.Active_substance or "Not specified",
            "Therapeutic_Area": medicine.Therapeutic_area or "Not specified",
            "Pharmacotherapeutic_Group": medicine.Pharmacotherapeutic_group or "Not specified",
            "ATC_Code": medicine.ATC_code or "Not specified",
        }
    }, ensure_ascii=False, indent=2)

    return base_prompt + "\n\nDRUG INFORMATION:\n" + medicine_info + "\n"


if __name__ == "__main__":
    main()
