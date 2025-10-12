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
# from pdf_processing import process_pdf_with_cropping_cached
from main_mistral_logic import process_pdf_with_cropping_cached

from pdf_cache import cache_stats

# Override output folder used by this script
OUTPUT_FOLDER = pathlib.Path("./processed_files_mistral")


def main(limit_files: int = 26):
    """
    Main processing function.

    Args:
        limit_files: Maximum number of files to process (None = process all).
    """
    # Ensure output directory exists
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    
    # Show database statistics
    print("Connecting to the database...")
    get_medicine_statistics()
    
    # Load authorised human medicines with attached documents
    print("\nRetrieving authorised human medicines...")
    medicines_with_docs = get_authorized_human_medicines_with_documents(limit=limit_files)
    
    if not medicines_with_docs:
        print("No medicines found in the database")
        return
    
    print(f"{len(medicines_with_docs)} medicines with documents found")
    print(f"First medicine:  {medicines_with_docs[0][0].medicament_name}")
    print(f"Last medicine:   {medicines_with_docs[-1][0].medicament_name}")

    # Model placeholder (kept for interface consistency)
    model = ""

    # Load base prompt from file
    with open("prompt_pdf.txt", 'r', encoding='utf-8') as prompt_file:
        BASE_PROMPT = prompt_file.read()

    # NOTE: The following counters are referenced later; define them before use if needed.
    # total_files = len(medicines_with_docs)
    # processed_files = skipped_files = failed_files = total_corrections = 0

    # Main loop over medicines
    for medicine, pdf_path in medicines_with_docs:
        pdf_file = Path(pdf_path)
        
        if not pdf_file.exists():
            print(f"File does not exist: {pdf_path}.")
            # failed_files += 1
            continue

        # Normalized output filename based on medicine name
        source_filename = medicine.medicament_name.lower().replace(" ", "_").replace("-", "_").replace("/","_")
        ttl_path = OUTPUT_FOLDER / f"{source_filename}.ttl"
        
        if ttl_path.exists():
            print(f"Already processed, skipping: {source_filename}.ttl")
            # skipped_files += 1
            continue

        print(f"\nProcessing {medicine.medicament_name}")
        print(f"   PDF:    {pdf_file.name}")
        print(f"   Output: {source_filename}.ttl")
        print(f"   Status: {medicine.Medicine_Status}")
        
        # Build personalized prompt with exact DB data
        PERSONALIZED_PROMPT = build_superprompt_from_medicine(medicine, BASE_PROMPT)
        print(f"   Enriched prompt built with medicine data (ID: {medicine.id})")

        attempts = 0
        max_attempts = 3
        valid = False

        while attempts < max_attempts and not valid:
            print(f"   Attempt {attempts + 1}/{max_attempts}")
            
            # Process with cache-aware cropping + LLM call
            response_text = process_pdf_with_cropping_cached(pdf_file, PERSONALIZED_PROMPT, model, attempts)

            if response_text is None:
                print(f"   File skipped: {pdf_file.name}")
                attempts += 1
                continue  # Skip to next attempt or file

            clean_ttl = remove_turtle_beacons(response_text)

            with open(ttl_path, "w", encoding="utf-8") as f:
                f.write(clean_ttl)

            # Validate TTL with automatic correction
            validation = validate_rdf_turtle(str(ttl_path), auto_correct=True)
            
            # Count applied typo corrections (if your validator returns them)
            corrections_count = validation.get("corrections_applied", 0)
            if corrections_count > 0:
                # total_corrections += corrections_count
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
                # processed_files += 1
                
                # Free memory
                del response_text, clean_ttl, PERSONALIZED_PROMPT
                import gc
                gc.collect()
                
            else:
                print(f"Invalid RDF in {ttl_path.name}")
                
                for error in validation["errors"]:
                    print(f"   {error}")
                
                # Log details and keep a copy of the invalid TTL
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

        if not valid:
            print(f"Gave up after {max_attempts} attempts for {medicine.medicament_name}.")
            # failed_files += 1
            if ttl_path.exists():
                ttl_path.unlink()

    # Final statistics (note: define counters above to enable these lines)
    print("\n" + "="*80)
    print("FINAL STATISTICS")
    # print(f"Total medicines processed:     {total_files}")
    # print(f"Processed successfully:        {processed_files}")
    # print(f"Already existed (skipped):     {skipped_files}")
    # print(f"Failures:                      {failed_files}")
    # print(f"Total typographic corrections: {total_corrections}")
    # print(f"Success rate: {(processed_files/(total_files-skipped_files)*100):.1f}%"
    #       if total_files > skipped_files else "Success rate: 0%")
    print("="*80)

    # Strictly required classes recap
    print("\nSTRICTLY REQUIRED CLASSES:")
    for cls in sorted(REQUIRED_CLASSES_EXACT):
        print(f"   - {cls}")

    print("\nOPTIONAL CLASSES:")
    for cls in sorted(OPTIONAL_CLASSES_EXACT):
        print(f"   - {cls}")

    # Cache statistics
    cache_stats()

    # Close DB session
    close_session()


def build_superprompt_from_medicine(medicine, base_prompt: str) -> str:
    """
    Build an enriched prompt directly from a Medicine ORM instance.

    Parameters:
    - medicine: Medicine object with attributes used below.
    - base_prompt: Base prompt text to prepend.

    Returns:
    - Base prompt followed by a DRUG INFORMATION JSON block.
    """
    import json
    
    medicine_info = json.dumps({
        "drug_information": {
            "id": medicine.id,
            "Drug_name": medicine.medicament_name,
            "Therapeutic_Indication": getattr(medicine, "Therapeutic_indication", None) or "Not specified",
            "InternationalNonproprietaryName": medicine.INN or "Not specified",
            "Active_Substance": getattr(medicine, "Active_substance", None) or "Not specified",
            "Therapeutic_Area": getattr(medicine, "Therapeutic_area", None) or "Not specified",
            "Pharmacotherapeutic_Group": getattr(medicine, "Pharmacotherapeutic_group", None) or "Not specified",
            "ATC_Code": getattr(medicine, "ATC_code", None) or "Not specified",
        }
    }, ensure_ascii=False, indent=2)

    return base_prompt + "\n\nDRUG INFORMATION:\n" + medicine_info + "\n"


if __name__ == "__main__":
    main()
