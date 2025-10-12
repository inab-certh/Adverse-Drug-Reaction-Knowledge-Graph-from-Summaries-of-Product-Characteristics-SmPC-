# name_normalizer.py

import re
from typing import Optional


class NameNormalizer:
    @staticmethod
    def remove_special_characters(text: str) -> str:
        try:
            return re.sub(r'[^a-zA-Z0-9\s]', '', text)
        except Exception as e:
            print(f"Debug - Error removing special characters: {str(e)}")
            return text

    @staticmethod
    def convert_to_lowercase(text: str) -> str:
        return text.lower()

    @staticmethod
    def remove_extra_spaces(text: str) -> str:
        return ' '.join(text.split())

    @staticmethod
    def normalize_text(text: str) -> str:
        try:
            text = NameNormalizer.remove_special_characters(text)
            text = NameNormalizer.convert_to_lowercase(text)
            text = NameNormalizer.remove_extra_spaces(text)
            return text
        except Exception as e:
            print(f"Debug - Error normalizing text: {str(e)}")
            return text

    @staticmethod
    def extract_medicine_id(url: str) -> Optional[str]:
        try:
            pattern = r'(\d+)(?=\D*$)'
            match = re.search(pattern, url)
            return match.group(1) if match else None
        except Exception as e:
            print(f"Debug - Error extracting medicine ID: {str(e)}")
            return None