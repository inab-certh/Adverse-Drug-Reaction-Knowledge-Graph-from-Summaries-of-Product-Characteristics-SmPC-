from database_utils import (
    get_authorized_human_medicines_with_documents,
    get_medicine_statistics,
    close_session
)
from pathlib import Path
import sys
from config import ROOT_DIR

# Ensure the project root is in the module search path
sys.path.append(str(ROOT_DIR))

try:
    from db_related.models.entities import Medicine, Document
    from database_utils import session
except ImportError:
    # Fallback if ORM models are not importable (e.g., during isolated tests)
    print("Unable to import Medicine/Document")
    Medicine = None
    Document = None


def test_database_integration():
    """
    End-to-end smoke test for database integration and data integrity.

    This function:
      - Prints high-level database statistics
      - Verifies that the Medicine and Document tables are reachable
      - Performs simple counts and a sample join
      - Fetches a few authorised medicines that have associated documents
      - Prints sample file path checks to verify the filesystem alignment
      - Closes the DB session at the end
    """

    print("Database integration test")
    print("=" * 60)

    # 1) Print global statistics using the helper (counts, statuses, etc.)
    print("Database statistics:")
    get_medicine_statistics()

    # 2) If ORM models are available, perform additional direct checks
    if Medicine and Document:
        print("\nDEBUG: Inspecting relationships and basic counts")

        # Count total medicines in the Medicine table
        total_medicines = session.query(Medicine).count()
        print(f"   Total medicines in Medicine: {total_medicines}")

        # Count total documents in the Document table
        total_documents = session.query(Document).count()
        print(f"   Total documents in Document: {total_documents}")

        # Count how many medicines have status 'Authorised' (exact match)
        authorized_medicines = session.query(Medicine).filter(
            Medicine.Medicine_Status == 'Authorised'
        ).count()
        print(f"   Medicines with status 'Authorised': {authorized_medicines}")

        # Show all distinct statuses present for quick sanity-check
        all_statuses = session.query(Medicine.Medicine_Status).distinct().all()
        print(f"   Distinct statuses found: {[s[0] for s in all_statuses]}")

        # Count documents that have a non-empty path
        docs_with_paths = session.query(Document).filter(
            Document.document_path.isnot(None),
            Document.document_path != ''
        ).count()
        print(f"   Documents with non-empty paths: {docs_with_paths}")

        # Show a few sample paths to verify formatting
        sample_docs = session.query(Document.document_path).filter(
            Document.document_path.isnot(None)
        ).limit(5).all()
        print(f"   Example document paths:")
        for doc in sample_docs:
            print(f"      {doc[0]}")

        # 3) Manual join test to ensure the FK relationship and joins behave as expected
        print(f"\nJoin test Medicine-Document:")
        jointure_query = session.query(Medicine, Document).join(
            Document, Medicine.id == Document.medicament_id
        ).limit(5)

        results = jointure_query.all()
        print(f"   Join results: {len(results)}")

        for medicine, document in results:
            print(f"   - {medicine.medicament_name} -> {document.document_path}")
            # Optionally check if the file exists on disk (relative/absolute path as stored)
            if document.document_path:
                full_path = Path(document.document_path)
                exists = "OK" if full_path.exists() else "MISSING"
                print(f"     File: {exists} {full_path}")

    # 4) Use the helper to fetch a few authorised medicines that have documents
    print("\nFetch authorised medicines with documents (limit 5):")
    medicines = get_authorized_human_medicines_with_documents(limit=5)

    if medicines:
        print(f"{len(medicines)} medicines found:")
        for i, (medicine, pdf_path) in enumerate(medicines, 1):
            pdf_exists = "OK" if Path(pdf_path).exists() else "MISSING"
            print(f"   {i}. {medicine.medicament_name}")
            print(f"      PDF: {Path(pdf_path).name} {pdf_exists}")
            print(f"      Full path: {pdf_path}")
            print(f"      Status: {medicine.Medicine_Status}")
            print(f"      EMA Number: {medicine.EMA_product_number or 'N/A'}")
            print(f"      INN: {medicine.INN or 'N/A'}")
            print(f"      Active substance: {medicine.Active_substance or 'N/A'}")
            print(f"      Therapeutic area: {medicine.Therapeutic_area or 'N/A'}")
            print(f"      ATC Code: {medicine.ATC_code or 'N/A'}")
            print()
    else:
        print("No medicines found")

    # 5) Cleanly close the DB session
    close_session()


if __name__ == "__main__":
    test_database_integration()
