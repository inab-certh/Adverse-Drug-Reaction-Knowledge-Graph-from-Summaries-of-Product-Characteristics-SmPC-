# Adverse Drug Reaction Knowledge Graph from Summaries of Product Characteristics (SmPC)

## Scrapping related

A web scraping tool that extracts medicine information and product characteristics from European Medicines Agency (EMA) data to build an adverse drug reaction knowledge graph.

### 1. Create and activate the virtual environment
```bash
conda create -n adr_env python=3.11
conda activate adr_env
```
## Project Structure

```
.
├── README.md
├── scraping_related/
│   ├── main.py          # Main scraper implementation
│   └── utils.py         # Utility functions for data processing
└── output/              # Generated output directory
    ├── pdf/             # Downloaded PDF files
    ├── html/            # Downloaded HTML files
    └── log.csv          # Processing logs
```

## Instructions

### 1. Install required packages
```bash
conda install -c conda-forge scrapy pandas openpyxl
```

### 2. Prepare your data
- Place your `Medicines-Output.xlsx` file in the project root directory from the ema website (https://www.ema.europa.eu/en/documents/report/medicines-output-medicines-report_en.xlsx)

- This file should contain medicine URLs and metadata

## Configuration

The scraper uses these default file paths (configurable in [`main.py`](scraping_related/main.py)):
- Input file: `../Medicines-Output.xlsx`
- Output directory: `output/`
- Log file: `output/log.csv`

### 3. Run the scraper
```bash
cd scraping_related
python main.py
```

## Database related

This module provides a comprehensive database management system for storing, processing, and retrieving medicine data and adverse drug reactions. Originally created for vector embedding purposes, it now serves multiple functions throughout the project.

### Dependencies

```bash
# Database
conda install -c conda-forge sqlalchemy

# Utils
conda install -c conda-forge pandas
```

### File Structure and Functions

#### Configuration
- **`config/database_config.py`**:  
  This file defines the `DatabaseConfig` class, which manages the database connection settings for the project.  
  It allows you to set and retrieve the database path dynamically.

#### Database Management

- **`database/db_manager.py`**:  
  Handles the creation and management of the database connection using SQLAlchemy.  
  It centralizes session handling and ensures safe transactions through context management.

  **Main functions and classes:**
  - `DatabaseManager`: Main class responsible for initializing and managing the database engine and sessions.  
  - `_initialize_engine()`: Creates the SQLAlchemy engine using the connection string from `DatabaseConfig`.  
  - `get_session()`: Provides a transactional session context (automatically commits or rolls back changes).  
  - `test_connection()`: Checks whether a valid database connection can be established.

- **`database/db_operations.py`**:  
  Contains higher-level database operations (CRUD) built on top of SQLAlchemy sessions.

  **Main functions and classes:**
  - `DatabaseOperations`: Provides static methods for inserting, retrieving, updating, and deleting records.
  - `bulk_insert(session, objects)`: Performs a bulk insertion of a list of ORM objects.
  - `get_by_id(session, model, id_value)`: Retrieves a single record by its primary key.
  - `update_object(session, model, id_value, update_data)`: Updates a record with new data.
  - `delete_object(session, model, id_value)`: Deletes a record from the database.

  Each method includes built-in debugging support via the `DebugTools.execution_timer` decorator and internal error logging.

Each method includes built-in debugging support via the `DebugTools.execution_timer` decorator and internal error logging.

  **Example:**
  ```python
  from database.db_manager import DatabaseManager
  from database.db_operations import DatabaseOperations
  from models.my_model import MyModel  # Example ORM model

  db_manager = DatabaseManager(db_config)

  with db_manager.get_session() as session:
      new_records = [MyModel(id="1", name="Test")]
      DatabaseOperations.bulk_insert(session, new_records)
  ```


## Models

- **`entities.py`**:  
  Defines the SQLAlchemy ORM models used to represent the project’s database structure.  
  Each class maps directly to a database table, enabling object-oriented interaction with the database.

  **Main components:**
  - `Base`: the declarative base class for SQLAlchemy models.
  - `Medicine`: represents medicines and their attributes, mapped to the `smpc_info` table.
  - `Document`: represents document metadata associated with each medicine, mapped to the `documents` table.

  **Key relationships:**
  - A `Medicine` can have multiple associated `Document` records (`One-to-Many` relationship).
  - The `Document` model includes a foreign key (`medicament_id`) linking it to the corresponding medicine entry.

  **Main methods:**
  - `Medicine.update_from_dict(data: dict)`: updates an existing `Medicine` instance with a dictionary of values.
  - `Document.get_full_path(base_path: str)`: returns the full file path of the document, combining the base directory and stored relative path.

  **Example:**
  ```python
  from model.entities import Medicine, Document

  # Create a new medicine instance
  med = Medicine(
      medicament_name="ExampleDrug",
      EMA_product_number="EMA12345",
      INN="ExampleSubstance",
      Therapeutic_area="Cardiology"
  )

  # Create a related document
  doc = Document(
      medicament=med,
      document_path="docs/example_drug.pdf"
  )

  # Update medicine attributes dynamically
  med.update_from_dict({"Opinion": "Positive", "Medicine_Status": "Approved"})

  # Retrieve full document path
  full_path = doc.get_full_path("/data")
  print(full_path)  # Output: /data/docs/example_drug.pdf

#### Utilities

- **`utils/debug_tools.py`**:  
  Provides utility functions for debugging and performance monitoring.  
  These helpers make it easier to inspect data, measure execution time, and validate data structures.

  **Main functions and classes:**
  - `DebugTools.print_data_info(data, label="")`: Prints detailed type and content information for debugging purposes.  
  - `DebugTools.execution_timer(func)`: Decorator that measures and logs the execution time of a function.  
  - `DebugTools.check_dataframe_content(df, columns)`: Checks if a DataFrame contains the required columns.  
  - `DebugTools.validate_data_types(data, expected_type)`: Verifies that an object is of the expected type.

  **Example:**
  ```python
  from utils.debug_tools import DebugTools
  import pandas as pd

  @DebugTools.execution_timer
  def process_data():
      df = pd.DataFrame({"col1": [1, 2, 3]})
      DebugTools.print_data_info(df, "DataFrame Info")
      DebugTools.check_dataframe_content(df, ["col1", "col2"])

  process_data()
  ```

- **`utils/file_operations.py`**:  
  Provides file-handling utilities for reading, verifying, and listing data files (CSV, Excel, etc.).

  **Main functions and classes:**
  - `FileOperations.verify_file_exists(file_path)`: Checks if a given file exists and is valid.
  - `FileOperations.get_file_extension(file_path)`: Returns the lowercase file extension.
  - `FileOperations.read_csv_file(file_path, encoding="utf-8")`: Safely reads a CSV file into a pandas DataFrame.
  - `FileOperations.read_excel_file(file_path)`: Reads an Excel file into a pandas DataFrame.
  - `FileOperations.list_files_in_directory(directory, extension)`: Lists all files with the given extension in a directory.

  **Example:**
  ```python
  from utils.file_operations import FileOperations
  from pathlib import Path

  csv_path = Path("data/medicines.csv")
  if FileOperations.verify_file_exists(csv_path):
      df = FileOperations.read_csv_file(csv_path)
      print(df.head())
  ```

- **`utils/name_normalizer.py`**:  
  Handles text normalization and cleaning for consistent naming and data extraction.  
  Useful for cleaning scraped medicine names or identifiers before database insertion.

  **Main functions and classes:**
  - `NameNormalizer.remove_special_characters(text)`: Removes punctuation and symbols.
  - `NameNormalizer.convert_to_lowercase(text)`: Converts text to lowercase.
  - `NameNormalizer.remove_extra_spaces(text)`: Trims redundant whitespace.
  - `NameNormalizer.normalize_text(text)`: Performs full normalization (special characters, lowercase, spacing).
  - `NameNormalizer.extract_medicine_id(url)`: Extracts a numeric medicine ID from a URL using regex.

  **Example:**
  ```python
  from utils.name_normalizer import NameNormalizer

  raw_name = "  Aspirin 500 mg"
  clean_name = NameNormalizer.normalize_text(raw_name)
  print(clean_name)  # Output: aspirin 500mg

  url = "https://www.ema.europa.eu/en/documents/product-information/12345_en.pdf"
  med_id = NameNormalizer.extract_medicine_id(url)
  print(med_id)  # Output: 12345
  ```

### Main

- **`main.ipynb`**:  
  This Jupyter Notebook serves as the **entry point** of the project.  
  It orchestrates the complete workflow — from data extraction and preprocessing to database storage and analysis.

  **Main functionalities:**
  - Initializes configuration and environment setup (loads file paths and database settings).  
  - Executes the web scraping routines to collect SmPC (Summary of Product Characteristics) data.  
  - Cleans and normalizes the scraped text using helper utilities (`NameNormalizer`, `FileOperations`).  
  - Loads and processes structured data using `pandas` before insertion into the database.  
  - Interacts with the database through `DatabaseManager` and `DatabaseOperations` for data persistence.  
  - Provides debug outputs and timing information using the `DebugTools` utilities.

  **Usage:**
  Open the notebook with Jupyter Lab or Jupyter Notebook:
  ```bash
  jupyter notebook main.ipynb
  ```

## OCR Related

This module handles **OCR (Optical Character Recognition)** processing for local PDF files using the **Mistral OCR API**.  

### Dependencies

```bash
# OCR processing
pip install mistralai

# File handling and data processing
pip install requests json
```

### File Structure and Functions

#### **OCR Processing**

- **`ocr_processing.py`**:  
  This module handles OCR processing for local PDF files using the Mistral OCR API.  
  It provides a complete workflow for uploading PDFs, extracting text, saving results, and keeping track of processed files to avoid duplicate work.

  **Main class:**
  - `OCRLocalProcessor`: Manages communication with the Mistral API, processes PDFs, and organizes results.

  **Key features:**
  - Initializes an output directory (`ocr_results/`) to store OCR results in JSON format
  - Maintains a log file (`processed_files.log`) to record already processed PDFs
  - Converts Mistral OCR responses into clean, JSON-serializable dictionaries
  - Automatically skips previously processed files, unless the `force=True` option is set
  - Supports batch processing of all PDFs in a given directory

  **Main methods:**
  - `process_single_pdf(pdf_path: Path)`: Uploads and processes a single PDF file through Mistral OCR, returning structured text data
  - `process_pdf_directory(input_dir: str, force: bool = False)`: Scans a folder, processes only new PDFs (or all if `force=True`), and saves results as JSON files
  - `list_pdf_files(input_dir: str)`: Lists all available PDF files in a directory
  - Internal helper methods (`_init_log_file`, `_get_processed_files`, `_log_processed_file`, `_ocr_response_to_dict`) handle setup, logging, and serialization

  **Example:**
  ```python
  from ocr_processing import OCRLocalProcessor

  processor = OCRLocalProcessor(api_key="YOUR_API_KEY")
  results = processor.process_pdf_directory("path/to/pdf_folder")
  print(results)
  ```
  Each processed file produces a `.json` output containing OCR text and metadata.

#### **Main Processing Notebook**

- **`main.ipynb`**:  
  This Jupyter Notebook provides an example of how to run the OCR pipeline using the `OCRLocalProcessor` class.  
  It demonstrates how to initialize the processor, list available PDF files, and process them automatically.

  **Workflow:**
  1. Configure the API key and input/output directories
  2. Instantiate the `OCRLocalProcessor` with these parameters
  3. List all PDFs available for processing
  4. Launch OCR processing on new files using `process_pdf_directory()`
  5. Display a summary of processed and skipped files

  **Example usage:**
  ```python
  from ocr_processing import OCRLocalProcessor

  API_KEY = "your_api_key_here"
  INPUT_DIR = "../scraping_related/output/pdf"
  OUTPUT_DIR = "./ocr_results"

  processor = OCRLocalProcessor(api_key=API_KEY, output_dir=OUTPUT_DIR)

  # List available PDFs
  pdf_files = processor.list_pdf_files(INPUT_DIR)
  print(f"Found PDF files: {pdf_files}")

  # Process new PDFs
  results = processor.process_pdf_directory(INPUT_DIR, force=False)

  # Print summary
  print("\nProcessing summary:")
  for result in results:
      print(f"- {result['file']}: {result['status']}")
  ```

### Expected Outputs

- **OCR-processed JSON files** saved under `ocr_results/`
- **A log file** (`processed_files.log`) listing all successfully processed PDFs
- **Console summary** showing each file's processing status (`OK`, `ERROR`, or `ALREADY_PROCESSED`)

### Usage Instructions

1. **Set up Mistral API access:**
   ```bash
   # Get your API key from Mistral AI platform
   export MISTRAL_API_KEY="your_api_key_here"
   ```

2. **Run OCR processing:**
   ```bash
   cd ocr_related
   jupyter notebook main.ipynb
   ```

3. **Configure processing parameters:**
   - `INPUT_DIR`: Directory containing PDF files to process
   - `OUTPUT_DIR`: Directory where OCR results will be saved
   - `force=False`: Skip already processed files (set to `True` to reprocess all)

### Key Features

- **Batch Processing**: Process multiple PDFs automatically
- **Progress Tracking**: Avoid reprocessing files with intelligent logging
- **Error Handling**: Robust error management for API failures
- **JSON Output**: Structured text extraction results
- **Configurable**: Flexible input/output directory configuration

## Main_logic

conda install conda-forge::rdflib
pip install pdfplumber
conda install conda-forge::pypdf2
pip install --upgrade google-genai

**Key configuration sections:**

- **API and Database**
  - `API_KEY`: Authentication key for the OCR or language model API (e.g., Gemini, Mistral, etc.).
  - `DATABASE_URL`: Path to the local or remote database used to store structured medicine data (SQLite in this setup).

- **File System Paths**
  - `ROOT_DIR`: Project root directory (automatically detected).
  - `PDF_DIRECTORY`: Directory containing the SmPC PDF files to be processed.
  - `OUTPUT_FOLDER`: Directory where processed RDF (TTL) files are stored.
  - `CACHE_DIR`: Local cache directory for temporary file storage.

- **RDF and Ontology Configuration**
  - `ADR`: Base namespace for the ADR (Adverse Drug Reaction) ontology.
  - `REQUIRED_CLASSES_EXACT`: Core ontology classes that must be present (e.g., `Drug`, `AdverseReaction`, `Frequency`).
  - `OPTIONAL_CLASSES_EXACT`: Secondary ontology classes that enrich the graph but are not strictly required.
  - `EXTENDED_CLASSES_VALID`: Valid subclasses that extend the core ontology (e.g., `SeriousAdverseReaction`, `VeryCommon`, `PregnantWomen`).
  - `ALL_VALID_CLASSES`: The union of all valid classes used for ontology validation.

- **Data Validation and Auto-Correction**
  - `AUTO_CORRECT_TYPOS`: Enables automatic correction of class or label typos during RDF validation.
  - `SIMILARITY_THRESHOLD`: Minimum string similarity score for auto-correction.
  - `MAX_CORRECTIONS_PER_FILE`: Maximum number of automatic corrections allowed per file.

- **Logging**
  - `LOG_FILE`: Log file for RDF structure or parsing errors.
  - `CORRECTIONS_LOG_FILE`: Log file for typo correction events.

- **Medicine Selection Filters**
  - `MEDICINE_FILTERS`: Dictionary of filtering conditions applied when selecting medicines (e.g., only `authorised` drugs).

### Database Utilities (`database_utils.py`)

This module manages database access and queries for medicine and document data using SQLAlchemy.  
It connects to the local SQLite database and provides helper functions for retrieving authorised medicines, gathering statistics, and enriching prompts with structured metadata.

**Main functions:**

- **`get_authorized_human_medicines_with_documents(limit=None)`**  
  Returns authorised medicines that have valid associated PDF documents.  
  Verifies the file paths across multiple directories.

- **`get_medicine_statistics()`**  
  Prints summary statistics: total medicines, authorised entries, and those linked with documents.

- **`find_medicine_by_name(name)`**  
  Searches for a medicine by name (case-insensitive). Returns a `Medicine` object if found.

- **`build_superprompt(medicine_name, base_prompt)`**  
  Appends structured metadata (from the database) to a text prompt.  
  Useful for LLM or OCR workflows needing drug-specific context.

- **`close_session()`**  
  Safely closes the SQLAlchemy session.

### PDF Cropping Utility (`pdf_cropper.py`)

This module detects and extracts **section 4.8 (“Undesirable effects”)** from SmPC PDF documents.  
It uses `pdfplumber` for text extraction and `PyPDF2` for creating cropped PDFs.

**Main features:**
- Detects section 4.8 by scanning PDF text line by line using robust regex patterns.
- Handles English and French headings (e.g., *“4.8 Undesirable effects”* / *“4.8 Effets indésirables”*).
- Automatically identifies where the section ends (usually at section 4.9 or 5.x).
- Extracts the corresponding pages and saves them as a new, smaller PDF.

**Key functions:**
- `find_section_pages(pdf_path)`:  
  Scans the PDF and returns page indices belonging to section 4.8.
- `extract_section_as_pdf(input_pdf_path, output_pdf_path, page_indices)`:  
  Saves selected pages into a new PDF file.
- `test_real_format_detection(pdf_path)`:  
  Diagnostic function to verify where section markers appear in a real document.
- `process_pdf_folder(input_folder, output_folder, log_file="processed_pdfs.log")`:  
  Processes all PDFs in a folder, extracts section 4.8 from each, and logs processed files to avoid duplicates.

**Example:**
```python
from pdf_cropper import process_pdf_folder

process_pdf_folder(
    input_folder="../pdfs",
    output_folder="./cropped_pdfs"
)
```

### PDF Processing with Caching (`pdf_processing.py`)

This module automates the extraction and model processing of section **4.8 (“Undesirable effects”)** from PDF documents.  
It integrates caching and fallback logic to efficiently handle repeated model runs.

**Main features:**
- Detects and crops section 4.8 using the `pdf_cropper` utility.  
- Caches cropped PDFs on disk to avoid reprocessing.  
- Falls back to the full PDF if section 4.8 is not found or extraction fails.  
- Sends the resulting PDF (cropped or full) to an AI model via `model.generate_content([...])`.

**Key function:**
- `process_pdf_with_cropping_cached(pdf_path, prompt, model, attempts=0)`  
  Handles the full workflow:
  1. Check cache for a pre-cropped section 4.8.
  2. If absent, extract and store the section in cache.
  3. Send the PDF and prompt to the model for processing.
  4. Return the model’s text output.

**Example:**
```python
from pdf_processing import process_pdf_with_cropping_cached
from gemini_api import gemini_model  # example model wrapper

response = process_pdf_with_cropping_cached(
    pdf_path=Path("../pdfs/example.pdf"),
    prompt="Summarize section 4.8 adverse reactions.",
    model=gemini_model
)
print(response)
```

### Main Processing Pipeline (`main_processor.py`)

This script is the **central pipeline** that generates RDF/Turtle knowledge graphs from authorised SmPC PDFs using **Google Gemini**.

**Overview:**
- Connects to the local SQLite database to retrieve authorised human medicines and their PDFs.
- Builds context-enriched prompts for Gemini using structured metadata.
- Extracts section 4.8 (“Undesirable effects”) via cached PDF cropping.
- Sends the processed content to Gemini for text-to-RDF generation.
- Validates, corrects, and saves RDF/Turtle outputs.
- Logs invalid results and detailed validation reports.

**Main functions:**
- `main(limit_files=1462)`  
  Orchestrates the entire pipeline:
  1. Configure Gemini and create output folders.  
  2. Retrieve authorised medicines with PDFs from the database.  
  3. Build personalized prompts and process PDFs via Gemini.  
  4. Clean, validate, and correct generated RDF.  
  5. Output valid `.ttl` files and log invalid ones.  
  6. Print run statistics and close the database session.

- `build_superprompt_from_medicine(medicine, base_prompt)`  
  Builds a JSON-structured block of metadata from a `Medicine` ORM object and appends it to the base prompt for LLM context.

**Example usage:**
```python
from main_logic.main_processor import main

# Run the full pipeline
main(limit_files=500)
```


The same logic applies for all processing_files.