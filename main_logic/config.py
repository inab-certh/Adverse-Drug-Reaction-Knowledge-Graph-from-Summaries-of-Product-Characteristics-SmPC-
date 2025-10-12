import pathlib
from rdflib import Namespace

# Configuration API et base de données
API_KEY = "AIzaSyCp14X-wPLC4bSkQOm_3p5FaLmAgTsRJuM"
DATABASE_URL = "sqlite:////Users/jaymar/Development/SMPCs_KG/db_related/smpc_database.db" # CHANGE TO YOURS

# Paths
ROOT_DIR = pathlib.Path().resolve().parents[0]
PDF_DIRECTORY = pathlib.Path('../trie/pdf/human')
OUTPUT_FOLDER = pathlib.Path("./processed_files_geminiocr")
CACHE_DIR = pathlib.Path("./cached_pdfs")

# RDF namespaces
ADR = Namespace("http://adr.org/ontology/")

# Strictly required classes
REQUIRED_CLASSES_EXACT = {
    "Drug", "InternationalNonproprietaryName", "ActiveSubstance", 
    "ATCCode", "TherapeuticIndication", "TherapeuticArea", 
    "AdverseReaction", "Frequency"
}

# OPTIONAL CLASSES
OPTIONAL_CLASSES_EXACT = {
    "SystemOrganClass", "PharmacotherapeuticGroup", "PatientPopulation", 
    "Deceased", "AntiDrugAntibody", "ImmunogenicityAssessment"
}

# Accepted extended classes (legitimate subclasses)
EXTENDED_CLASSES_VALID = {
    # Subclasses of AdverseReaction
    "SeriousAdverseReaction", "MildAdverseReaction", "ModerateAdverseReaction",
    "SevereAdverseReaction", "DrugRelatedAdverseReaction", "UnexpectedAdverseReaction",

    # Subclasses of Frequency
    "VeryCommon", "Common", "Uncommon", "Rare", "VeryRare", "NotKnown",

    # Subclasses of Patient Population
    "PediatricPopulation", "GeriatricPopulation", "PregnantWomen", "BreastfeedingWomen",

    # Other specialized classes
    "ContraIndication", "Warning", "Precaution", "Interaction", "Overdose"
}

# All valid classes (union of sets above)
ALL_VALID_CLASSES = REQUIRED_CLASSES_EXACT | OPTIONAL_CLASSES_EXACT | EXTENDED_CLASSES_VALID

# Auto-correction settings
AUTO_CORRECT_TYPOS = True
SIMILARITY_THRESHOLD = 0.6
MAX_CORRECTIONS_PER_FILE = 20

# Log files
LOG_FILE = "rdf_errors.log"
CORRECTIONS_LOG_FILE = "typo_corrections.log"

# Filters applied when selecting medicines
MEDICINE_FILTERS = {
    "status": "authorised"
}
