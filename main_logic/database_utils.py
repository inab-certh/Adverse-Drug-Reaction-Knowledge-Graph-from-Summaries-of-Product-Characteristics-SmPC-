# database_utils.py

import sys
from pathlib import Path

# Add parent directory to sys.path to access main_logic
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from pathlib import Path
import json
from typing import List, Tuple, Optional

# SQLite connection string (adjust to your local path if needed)
DATABASE_URL = "sqlite://////Users/jaymar/Downloads/SMPCs_KG 2/db_related/smpc_database.db"

# Paths
ROOT_DIR = Path().resolve().parents[0]
sys.path.append(str(ROOT_DIR))

try:
    from db_related.models.entities import Medicine, Document
except ImportError:
    # Fallback mode if ORM models cannot be imported
    print("Warning: Unable to import Medicine/Document. Running in basic mode.")
    Medicine = None
    Document = None

# Database configuration
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)
session = Session()


def get_authorized_human_medicines_with_documents(limit: Optional[int] = None) -> List[Tuple[Medicine, str]]:
    """
    Retrieve authorised medicines along with their PDF document paths.

    Parameters:
    - limit: Optional maximum number of results.

    Returns:
    - List of tuples (Medicine, pdf_path). Empty list if models are unavailable or on error.
    """
    if not Medicine or not Document:
        print("Warning: Medicine/Document models not available.")
        return []

    try:
        # Query authorised medicines that have a non-empty document path
        query = (
            session.query(Medicine, Document.document_path)
            .join(Document, Medicine.id == Document.medicament_id)
            .filter(
                Medicine.Medicine_Status.in_(['Authorised', 'authorised', 'AUTHORISED']),
                Document.document_path.isnot(None),
                Document.document_path != ''
            )
            .order_by(Medicine.medicament_name)
        )

        if limit:
            query = query.limit(limit)

        results = query.all()
        print(f"Query returned {len(results)} raw results")

        # Post-filtering: keep only entries where a corresponding PDF file exists
        valid_results = []
        for medicine, doc_path in results:
            # Normalize path for macOS/Linux (replace backslashes with forward slashes)
            normalized_path = doc_path.replace('\\', '/')

            # Try multiple possible locations for the PDF
            possible_paths = [
                Path(normalized_path),  # As-is normalized path
                ROOT_DIR / normalized_path,  # Relative to project root
                ROOT_DIR / "trie" / "pdf" / "human" / Path(normalized_path).name,  # Under the 'trie' folder
                Path("../trie/pdf/human") / Path(normalized_path).name,  # Relative guess
                Path(doc_path) if doc_path != normalized_path else None,  # Original path if different
            ]

            possible_paths = [p for p in possible_paths if p is not None]

            pdf_found = False
            actual_path = None

            for possible_path in possible_paths:
                if possible_path.exists() and possible_path.suffix.lower() == '.pdf':
                    valid_results.append((medicine, str(possible_path)))
                    actual_path = possible_path
                    pdf_found = True
                    print(f"PDF found: {medicine.medicament_name} -> {actual_path}")
                    break

            if not pdf_found:
                print(f"PDF not found for {medicine.medicament_name}")
                print(f"  Original path:   {doc_path}")
                print(f"  Normalized path: {normalized_path}")
                print("  Tried:")
                for p in possible_paths:
                    print(f"   - {p} {'OK' if p.exists() else 'MISSING'}")

        print(f"Valid PDFs found: {len(valid_results)}")
        return valid_results

    except Exception as e:
        print(f"Error retrieving medicines: {e}")
        import traceback
        traceback.print_exc()
        return []


def get_medicine_statistics():
    """
    Print basic statistics about medicines in the database:
    - Total count
    - Count of authorised medicines
    - Count of authorised medicines with documents
    - Distribution by Medicine_Status
    """
    if not Medicine:
        print("Warning: Medicine model not available.")
        return

    try:
        total = session.query(Medicine).count()

        # Consider multiple capitalizations of the status field
        authorized_variants = ['Authorised', 'authorised', 'AUTHORISED']
        authorized = session.query(Medicine).filter(
            Medicine.Medicine_Status.in_(authorized_variants)
        ).count()

        with_docs = session.query(Medicine).join(Document).filter(
            Medicine.Medicine_Status.in_(authorized_variants)
        ).count()

        # Group-by statistics for Medicine_Status
        status_counts = session.query(
            Medicine.Medicine_Status,
            func.count(Medicine.id)
        ).group_by(Medicine.Medicine_Status).all()

        print("DATABASE STATISTICS:")
        print(f"  Total medicines:                 {total}")
        print(f"  Authorised medicines:            {authorized}")
        print(f"  Authorised with documents:       {with_docs}")
        print("  Breakdown by status:")
        for status, count in status_counts:
            print(f"    - {status or 'Undefined'}: {count}")

    except Exception as e:
        print(f"Error computing statistics: {e}")
        import traceback
        traceback.print_exc()


def find_medicine_by_name(name: str):
    """
    Look up a medicine by its name.

    Parameters:
    - name: Medicine name string.

    Returns:
    - Medicine instance if found, else None.
    """
    if not Medicine or not name or not name.strip():
        return None

    try:
        clean_name = name.replace("_", " ").replace("-", " ")
        result = session.query(Medicine).filter(
            func.lower(Medicine.medicament_name) == func.lower(clean_name)
        ).first()

        if not result:
            result = session.query(Medicine).filter(
                func.lower(Medicine.medicament_name).like(f"%{clean_name.lower()}%")
            ).first()

        return result
    except Exception as e:
        print(f"Database search error for '{name}': {e}")
        return None


def build_superprompt(medicine_name: str, base_prompt: str) -> str:
    """
    Construct an enriched prompt that includes the medicine metadata.

    Parameters:
    - medicine_name: Name of the medicine to look up.
    - base_prompt: Base prompt string to augment.

    Returns:
    - The base prompt followed by a DRUG INFORMATION block. If the medicine
      cannot be found, returns the base prompt unchanged.
    """
    medicine = find_medicine_by_name(medicine_name)

    if not medicine:
        print(f"Medicine '{medicine_name}' not found in database.")
        return base_prompt

    medicine_info = json.dumps({
        "drug_information": {
            "id": medicine.id,
            "drug_name": medicine.medicament_name,
            "ema_product_number": medicine.EMA_product_number or "Not specified",
            "medicine_status": medicine.Medicine_Status or "Not specified",
            "therapeutic_indication": medicine.Therapeutic_indication or "Not specified",
            "international_nonproprietary_name": medicine.INN or "Not specified",
            "active_substance": medicine.Active_substance or "Not specified",
            "therapeutic_area": medicine.Therapeutic_area or "Not specified",
            "pharmacotherapeutic_group": medicine.Pharmacotherapeutic_group or "Not specified",
            "atc_code": medicine.ATC_code or "Not specified",
            "opinion": medicine.Opinion or "Not specified"
        }
    }, ensure_ascii=False, indent=2)

    return base_prompt + "\n\nDRUG INFORMATION:\n" + medicine_info + "\n"


def close_session():
    """
    Close the global database session if it exists.
    """
    if 'session' in globals():
        session.close()
