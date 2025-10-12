# file_operations.py

from pathlib import Path
from typing import List, Optional
import pandas as pd


class FileOperations:
    @staticmethod
    def verify_file_exists(file_path: Path) -> bool:
        return file_path.exists() and file_path.is_file()

    @staticmethod
    def get_file_extension(file_path: Path) -> str:
        return file_path.suffix.lower()

    @staticmethod
    def read_csv_file(file_path: Path, encoding: str = "utf-8") -> Optional[pd.DataFrame]:
        try:
            assert FileOperations.verify_file_exists(file_path), f"File {file_path} not found"
            return pd.read_csv(file_path, encoding=encoding)
        except Exception as e:
            print(f"Debug - Error reading CSV: {str(e)}")
            return None

    @staticmethod
    def read_excel_file(file_path: Path) -> Optional[pd.DataFrame]:
        try:
            assert FileOperations.verify_file_exists(file_path), f"File {file_path} not found"
            return pd.read_excel(file_path)
        except Exception as e:
            print(f"Debug - Error reading Excel: {str(e)}")
            return None

    @staticmethod
    def list_files_in_directory(directory: Path, extension: str) -> List[Path]:
        try:
            return list(directory.glob(f"*.{extension}"))
        except Exception as e:
            print(f"Debug - Error listing files: {str(e)}")
            return []