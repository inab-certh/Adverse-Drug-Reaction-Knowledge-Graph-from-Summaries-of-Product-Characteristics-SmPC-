import re
import datetime
from typing import Dict, Set
from rdflib import Graph, RDF, RDFS, OWL, Namespace

# RDF namespaces
ADR = Namespace("http://adr.org/ontology/")

# Strictly required classes that MUST be present in the graph (as class declarations/usages)
REQUIRED_CLASSES_EXACT = {
    "Drug", "InternationalNonproprietaryName", "ActiveSubstance",
    "ATCCode", "TherapeuticIndication", "TherapeuticArea",
    "AdverseReaction", "Frequency", "SystemOrganClass"
}

# Optional classes that are allowed but not mandatory (keep as provided)
OPTIONAL_CLASSES_EXACT = {""}

# Extended/derived classes that are considered valid occurrences as sub-types
EXTENDED_CLASSES_VALID = {
    # AdverseReaction subclasses
    "SeriousAdverseReaction", "MildAdverseReaction", "ModerateAdverseReaction",
    "SevereAdverseReaction", "DrugRelatedAdverseReaction", "UnexpectedAdverseReaction",

    # Frequency subclasses
    "VeryCommon", "Common", "Uncommon", "Rare", "VeryRare", "NotKnown",

    # Patient population subclasses
    "PediatricPopulation", "GeriatricPopulation", "PregnantWomen", "BreastfeedingWomen",

    # Other specialized classes
    "ContraIndication", "Warning", "Precaution", "Interaction", "Overdose"
}

# All valid classes = required ∪ optional ∪ extended
ALL_VALID_CLASSES = REQUIRED_CLASSES_EXACT | OPTIONAL_CLASSES_EXACT | EXTENDED_CLASSES_VALID

# Auto-correction settings for typographic fixes
AUTO_CORRECT_TYPOS = True
SIMILARITY_THRESHOLD = 0.6
MAX_CORRECTIONS_PER_FILE = 20

# Logging files
LOG_FILE = "rdf_errors.log"
CORRECTIONS_LOG_FILE = "typo_corrections.log"

# Simple filters for medicine selection logic (kept for compatibility)
MEDICINE_FILTERS = {
    "status": "authorised"
}


def remove_turtle_beacons(text: str) -> str:
    """
    Remove triple-backtick Turtle code fences from a model output.

    This is useful when LLMs wrap results like:
        ```turtle
        @prefix ...
        ```
    """
    cleaned_text = re.sub(r"```turtle\s*", "", text)
    cleaned_text = re.sub(r"```", "", cleaned_text)
    return cleaned_text.strip()


def check_prefixes(filepath: str) -> bool:
    """
    Check that required RDF prefixes are present in a Turtle file.

    Returns True if all required prefixes are present verbatim; False otherwise.
    """
    required_prefixes = ["@prefix :", "@prefix rdf:", "@prefix owl:", "@prefix rdfs:", "@prefix xsd:"]
    with open(filepath, encoding="utf-8") as f:
        content = f.read()
    return all(prefix in content for prefix in required_prefixes)


def extract_exact_classes_from_graph(graph: Graph) -> Set[str]:
    """
    Extract class names from the RDF graph.

    Two sources are considered:
      1) Explicit class declarations: ?s rdf:type owl:Class
      2) Instance types: ?s rdf:type ?o  (excluding core OWL class terms)

    Class IRIs are reduced to their local names by splitting on '#' or '/'.
    """
    classes = set()

    # Collect classes declared as owl:Class
    for s, p, o in graph.triples((None, RDF.type, OWL.Class)):
        # Convert subject IRI to a local name (last segment after '#' or '/')
        if hasattr(s, 'split'):
            class_name = str(s).split('#')[-1].split('/')[-1]
            classes.add(class_name)

    # Collect classes from instance rdf:type statements (excluding OWL core terms)
    for s, p, o in graph.triples((None, RDF.type, None)):
        if hasattr(o, 'split') and not str(o).startswith('http://www.w3.org/2002/07/owl#'):
            class_name = str(o).split('#')[-1].split('/')[-1]
            if class_name not in ['Class', 'Property', 'ObjectProperty', 'DatatypeProperty']:
                classes.add(class_name)

    return classes


def validate_exact_classes(graph: Graph) -> Dict[str, any]:
    """
    Validate presence of exact required classes and detect whether at least one Drug instance exists.

    Returns a dictionary including:
      - all_classes_found: set of found class local names
      - required_found / required_missing / optional_found
      - has_drug_instance: whether any instance is typed as Drug
      - counts used for reporting
      - validation_passed: True if all required classes are present and a Drug instance exists
    """
    found_classes = extract_exact_classes_from_graph(graph)

    required_found = REQUIRED_CLASSES_EXACT.intersection(found_classes)
    required_missing = REQUIRED_CLASSES_EXACT - found_classes
    optional_found = OPTIONAL_CLASSES_EXACT.intersection(found_classes)

    # Determine if there is at least one instance with rdf:type Drug
    has_drug_instance = any(
        str(o).split('#')[-1].split('/')[-1] == "Drug"
        for s, p, o in graph.triples((None, RDF.type, None))
    )

    return {
        "all_classes_found": found_classes,
        "required_found": required_found,
        "required_missing": required_missing,
        "optional_found": optional_found,
        "has_drug_instance": has_drug_instance,
        "required_count": len(required_found),
        "total_required": len(REQUIRED_CLASSES_EXACT),
        "validation_passed": len(required_missing) == 0 and has_drug_instance
    }


def strict_rdf_validation(filepath: str, auto_correct: bool = False) -> Dict[str, any]:
    """
    Perform strict validation of a Turtle file with optional auto-correction.

    Steps:
      1) (Optional) Run typo corrector on the file.
      2) Check required prefixes are present.
      3) Parse as Turtle and count total triples.
      4) Validate required/optional classes and presence of a Drug instance.
      5) Aggregate errors and status flags.

    Returns a result dict with parse status, prefix status, class validation summary,
    total triples, overall validation flag, and any errors.
    """
    results = {
        "parse_success": False,
        "prefixes_ok": False,
        "class_validation": {},
        "total_triples": 0,
        "validation_passed": False,
        "errors": [],
        "corrections_applied": 0,
        "corrections_list": []
    }

    try:
        # 1) Auto-correct typographies if enabled
        if auto_correct:
            print("   Checking and applying typography corrections...")
            from typo_corrector import typo_corrector
            correction_result = typo_corrector.validate_and_correct_file(filepath)
            results["corrections_applied"] = correction_result["corrections_applied"]
            results["corrections_list"] = correction_result["corrections_list"]

            if correction_result["file_corrected"]:
                print(f"   File corrected with {correction_result['corrections_applied']} changes")

        # 2) Prefix validation
        results["prefixes_ok"] = check_prefixes(filepath)

        # 3) Parse the Turtle graph
        graph = Graph()
        graph.parse(filepath, format="turtle")
        results["parse_success"] = True
        results["total_triples"] = len(graph)

        # 4) Validate required classes and Drug instance presence
        results["class_validation"] = validate_exact_classes(graph)

        # 5) Compute overall validation status
        validation_criteria = [
            results["parse_success"],
            results["prefixes_ok"],
            results["class_validation"]["validation_passed"],
            results["total_triples"] >= 5
        ]
        results["validation_passed"] = all(validation_criteria)

        # Build error messages for failed criteria
        if not results["parse_success"]:
            results["errors"].append("RDF parsing failed")
        if not results["prefixes_ok"]:
            results["errors"].append("Missing required RDF prefixes")
        if not results["class_validation"]["has_drug_instance"]:
            results["errors"].append("No instance of class 'Drug' found")
        if results["class_validation"]["required_missing"]:
            missing = ", ".join(results["class_validation"]["required_missing"])
            results["errors"].append(f"Missing required classes: {missing}")
        if results["total_triples"] < 5:
            results["errors"].append(f"Not enough triples ({results['total_triples']})")

    except Exception as e:
        # Any exception is captured and added as a validation error
        results["errors"].append(f"Validation error: {str(e)}")

    return results


def validate_rdf_turtle(filepath: str, auto_correct: bool = True) -> dict:
    """
    Wrapper to validate a Turtle file with optional auto-correction.

    Produces a simplified result structure consumed by the rest of the pipeline.
    """
    validation = strict_rdf_validation(filepath, auto_correct)

    return {
        "parse_success": validation["parse_success"],
        "prefixes_ok": validation["prefixes_ok"],
        "has_drug_instance": validation["class_validation"].get("has_drug_instance", False),
        "validation_passed": validation["validation_passed"],
        "errors": validation["errors"],
        "class_details": validation["class_validation"],
        "corrections_applied": validation.get("corrections_applied", 0),
        "corrections_list": validation.get("corrections_list", [])
    }


def log_strict_validation(pdf_name: str, attempt: int, validation: Dict[str, any]):
    """
    Append a detailed validation report to the log file.

    The log includes:
      - parse/prefix status
      - triple count
      - corrections applied (if any)
      - class validation summary (found/missing)
      - errors
      - final pass/fail status
    """
    with open(LOG_FILE, "a", encoding="utf-8") as log:
        log.write(f"\n[{datetime.datetime.now()}] {pdf_name} | Attempt {attempt}\n")
        log.write(f"Parse OK: {validation['parse_success']}\n")
        log.write(f"Prefixes OK: {validation['prefixes_ok']}\n")
        log.write(f"Triples: {validation['total_triples']}\n")

        # Corrections information (if present)
        if validation.get("corrections_applied", 0) > 0:
            log.write(f"Corrections applied: {validation['corrections_applied']}\n")
            for correction in validation.get("corrections_list", []):
                log.write(f"   - {correction}\n")

        if "class_validation" in validation:
            cv = validation["class_validation"]
            if cv and isinstance(cv, dict) and "has_drug_instance" in cv:
                log.write(f"Drug instance present: {cv['has_drug_instance']}\n")
                log.write(f"Required classes: {cv.get('required_count', 0)}/{cv.get('total_required', 0)}\n")

                if cv.get("required_found"):
                    log.write(f"   Found: {', '.join(cv['required_found'])}\n")
                if cv.get("required_missing"):
                    log.write(f"   Missing: {', '.join(cv['required_missing'])}\n")
                if cv.get("optional_found"):
                    log.write(f"   Optional: {', '.join(cv['optional_found'])}\n")

        if validation.get("errors"):
            log.write("Errors:\n")
            for err in validation["errors"]:
                log.write(f"   - {err}\n")

        log.write(f"Validation: {'PASSED' if validation.get('validation_passed', False) else 'FAILED'}\n")
        log.write("-" * 60 + "\n")
