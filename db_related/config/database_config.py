# database_config.py

from dataclasses import dataclass
from typing import Optional
import os
from pathlib import Path


@dataclass
class DatabaseConfig:
    def __init__(self):
        self.database_path = None

    def set_database(self, path: str):
        self.database_path = path

    def get_connection_string(self) -> str:
        return f'sqlite:///{self.database_path}'