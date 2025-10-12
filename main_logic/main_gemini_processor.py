import pathlib
import shutil
from rdflib import Graph
from pathlib import Path
import google.generativeai as genai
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
from main_gemini_logic import process_pdf_with_cropping_cached

from pdf_cache import cache_stats

# Override default output folder for this script
OUTPUT_FOLDER = pathlib.Path("./processed_files_gemini")


def main(limit_files: int = 26):
    """
    Main processing function.

    Args:
        limit_files: Maximum number of files to process (None = all)
    """
    # Ensure output directory exists
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    
    # Database statistics
    print("Connecting to the database...")
    get_medicine_statistics()
    
    # Load medicines from the database
    print("\nRetrieving authorised human medicines...")
    medicines_with_docs = get_authorized_human_medicines_with_documents(limit=limit_files)
    
    if not medicines_with_docs:
        print("No medicine found in the database")
        return
    
    print(f"{len(medicines_with_docs)} medicines with documents found")
    print(f"First medicine: {medicines_with_docs[0][0].medicament_name}")
    print(f"Last medicine: {medicines_with_docs[-1][0].medicament_name}")

    # Model configuration placeholder
    model = ""

    # Load base prompt
    with open("prompt_pdf.txt", 'r', encoding='utf-8') as prompt_file:
        BASE_PROMPT = prompt_file.read()

    # Main loop
    for medicine, pdf_path in medicines_with_docs:
        pdf_file = Path(pdf_path)
        
        if not pdf_file.exists():
            print(f"File does not exist: {pdf_path}.")
            continue

        # Use normalized medicine name for the output file
        source_filename = medicine.medicament_name.lower().replace(" ", "_").replace("-", "_").replace("/","_")
        ttl_path = OUTPUT_FOLDER / f"{source_filename}.ttl"
        
        if ttl_path.exists():
            print(f"Already processed, skipping: {source_filename}.ttl")
            continue

        print(f"\nProcessing {medicine.medicament_name}")
        print(f"   PDF: {pdf_file.name}")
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
            
            # Process with cache
            response_text = process_pdf_with_cropping_cached(pdf_file, PERSONALIZED_PROMPT, model, attempts)
            clean_ttl = remove_turtle_beacons(response_text)

            with open(ttl_path, "w", encoding="utf-8") as f:
                f.write(clean_ttl)

            # Validate with automatic correction
            validation = validate_rdf_turtle(str(ttl_path), auto_correct=True)
            
            # Count applied corrections
            corrections_count = validation.get("corrections_applied", 0)
            if corrections_count > 0:
                print(f"   {corrections_count} typographic corrections applied")

            if validation["validation_passed"]:
                print(f"RDF OK — file {ttl_path.name} is valid.")
                
                if "class_details" in validation:
                    cd = validation["class_details"]
                    print(f"   Required classes: {cd['required_count']}/{cd['total_required']}")
                    
                    if cd["required_found"]:
                        print(f"   Found: {', '.join(cd['required_found'])}")
                    if cd["optional_found"]:
                        print(f"   Optional: {', '.join(cd['optional_found'])}")
                
                valid = True
                
                # Memory cleanup
                del response_text, clean_ttl, PERSONALIZED_PROMPT
                import gc
                gc.collect()
                
            else:
                print(f"Invalid RDF in {ttl_path.name}")
                
                for error in validation["errors"]:
                    print(f"   {error}")
                
                # Log and save error
                try:
                    graph_for_log = Graph()
                    graph_for_log.parse(ttl_path, format="turtle")
                    total_triples = len(graph_for_log)
                except:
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
            if ttl_path.exists():
                ttl_path.unlink()

    # Final recap (counters intentionally not added/modified)
    print("\n" + "="*80)
    print("FINAL STATISTICS")
    print("This block prints overall counts if you maintain counters in your flow.")
    print("="*80)

    # Required classes recap
    print("\nSTRICTLY REQUIRED CLASSES:")
    for cls in sorted(REQUIRED_CLASSES_EXACT):
        print(f"   - {cls}")

    print("\nOPTIONAL CLASSES:")
    for cls in sorted(OPTIONAL_CLASSES_EXACT):
        print(f"   - {cls}")

    # Cache statistics
    cache_stats()

    # Close the database session
    close_session()


def build_superprompt_from_medicine(medicine, base_prompt: str) -> str:
    """Build an enriched prompt directly from a Medicine object."""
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
