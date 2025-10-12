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
