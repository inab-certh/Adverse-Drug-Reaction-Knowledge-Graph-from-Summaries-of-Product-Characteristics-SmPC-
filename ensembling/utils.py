# utils.py

import sys
from pathlib import Path
current_dir = Path(__file__).parent
parent_dir = current_dir.parent
sys.path.append(str(parent_dir))

from mistralai import Mistral
import google.generativeai as genai
from main_logic.database_utils import find_medicine_by_name
import json
from pathlib import Path
from typing import Union, Dict, Any
from main_logic.rdf_validation import *
import re

base_prompt = "prompt.txt"
INPUT_DIR = "input"
OUTPUT_DIR_GOOD = "output_good"
OUTPUT_DIR_BAD = "output_bad"


def get_medecine_infos(medicine_name: str) -> str:
    """Build a prompt enriched with information about the medicine."""
    medicine = find_medicine_by_name(medicine_name)
    
    if not medicine:
        print(f"Medicine '{medicine_name}' not found in database.")
        return None
    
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

    return f"\n\nDRUG INFORMATION:\n" + medicine_info + "\n"


def save_text_to_file(
    content: Union[str, Dict[str, Any]], 
    filename: str, 
    file_format: str = "txt",
    output_dir: str = "output"
) -> bool:
    """
    Save content to a local file in the specified format.
    """
    try:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        if file_format.lower() == "json":
            file_path = output_path / f"{filename}.json"
            json_content = {"content": content} if isinstance(content, str) else content
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(json_content, f, ensure_ascii=False, indent=2)
                
        elif file_format.lower() == "txt":
            file_path = output_path / f"{filename}.txt"
            text_content = json.dumps(content, ensure_ascii=False, indent=2) if isinstance(content, dict) else str(content)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(text_content)
                
        elif file_format.lower() == "ttl":
            file_path = output_path / f"{filename}.ttl"
            if isinstance(content, dict):
                ttl_content = str(content.get("content")) if "content" in content else json.dumps(content, ensure_ascii=False, indent=2)
            else:
                ttl_content = str(content)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(ttl_content)
                
        else:
            print(f"Unsupported format: {file_format}. Use 'txt', 'json', or 'ttl'.")
            return False
        
        print(f"File saved: {file_path}")
        return True
        
    except Exception as e:
        print(f"Error while saving file: {e}")
        return False


def send2api_google(enhanced_prompt):
    genai.configure(api_key="key here")
    model = genai.GenerativeModel('gemini-2.5-flash')
    model.temperature = 0.1
    response = model.generate_content(enhanced_prompt)
    response_wo_turtle = remove_turtle_beacons(response.text)
    return response_wo_turtle


def send2api_mistral(enhanced_prompt):
    api_key = "key here"
    model_name = "mistral-medium-2508"

    client = Mistral(api_key=api_key)

    chat_response = client.chat.complete(
        model=model_name,
        temperature=0.1,
        messages=[
            {
                "role": "user",
                "content": enhanced_prompt,
            },
        ]
    )
    response_wo_turtle = remove_turtle_beacons(chat_response.choices[0].message.content)
    return response_wo_turtle


def get_ocr_text_for_medicine(medicine_name: str, ocr_results_dir: str = None):
    """
    Retrieve OCR text for a given medicine.
    """
    if ocr_results_dir is None:
        current_dir = Path(__file__).parent
        possible_paths = [
            current_dir / "../ocr_related/ocr_results",
            current_dir.parent / "ocr_related/ocr_results", 
            Path("./ocr_related/ocr_results"),
            Path("../ocr_related/ocr_results"),
        ]
        
        ocr_dir = None
        for path in possible_paths:
            if path.exists():
                ocr_dir = path
                break
        
        if ocr_dir is None:
            raise FileNotFoundError(f"OCR directory not found. Paths tested: {[str(p) for p in possible_paths]}")
    else:
        ocr_dir = Path(ocr_results_dir)
    
    if not ocr_dir.exists():
        raise FileNotFoundError(f"OCR directory not found: {ocr_dir.absolute()}")
    
    print(f"OCR directory found: {ocr_dir.absolute()}")
    
    normalized_name = medicine_name.lower().replace(" ", "_").replace("-", "_").replace("(", "").replace(")", "")
    
    ocr_files = list(ocr_dir.glob(f"{normalized_name}_section4.8_*.json"))
    if not ocr_files:
        ocr_files = list(ocr_dir.glob(f"*{normalized_name}*_section4.8_*.json"))
    
    if not ocr_files:
        available_files = list(ocr_dir.glob("*.json"))
        available_names = [f.name for f in available_files[:10]]
        raise FileNotFoundError(
            f"No OCR file found for '{medicine_name}' (normalized: '{normalized_name}')\n"
            f"Available files ({len(available_files)}): {available_names}"
        )
    
    ocr_file = ocr_files[0]
    print(f"OCR file found: {ocr_file.name}")
    
    try:
        with open(ocr_file, 'r', encoding='utf-8') as f:
            ocr_data = json.load(f)
        
        extracted_text = extract_text_from_ocr_data(ocr_data)

        if extracted_text:
            return extracted_text
        else:
            print("Section 4.8 not found, returning full text.")
            return extracted_text
            
    except Exception as e:
        raise RuntimeError(f"OCR read error for {medicine_name}: {e}")


def extract_text_from_ocr_data(ocr_data: dict) -> str:
    """
    Extract text between sections "4.8 Undesirable effects" and "4.9 Overdose".
    If not found, return all available OCR text.
    """
    extracted_texts = []

    def extract_recursive(data, path=""):
        if isinstance(data, dict):
            for key, value in data.items():
                if key.lower() in ['text', 'content', 'page_text', 'extracted_text', 'ocr_text', 'full_text', 'markdown']:
                    if isinstance(value, str) and value.strip():
                        extracted_texts.append(value.strip())
                elif isinstance(value, (dict, list)):
                    extract_recursive(value, f"{path}.{key}" if path else key)
                elif isinstance(value, str) and len(value) > 50:
                    extracted_texts.append(value.strip())

        elif isinstance(data, list):
            for i, item in enumerate(data):
                extract_recursive(item, f"{path}[{i}]")

    extract_recursive(ocr_data)
    full_text = "\n".join(extracted_texts)
    extracted = extract_section(full_text)

    if extracted:
        return extracted

    extracted_texts = []
    extract_recursive(ocr_data)
    if extracted_texts:
        return "\n".join(extracted_texts)

    return ""


def extract_section(full_text):
    """
    Extract text content between "4.8 Undesirable effects" and "4.9 Overdose".
    If "4.9 Overdose" does not exist, return everything after "4.8".
    """
    pattern_with_overdose = re.compile(
        r'4\.8\s+Undesirable\s+effects(.*?)(?=4\.9\s+overdose)',
        re.IGNORECASE | re.DOTALL
    )
    
    pattern_without_overdose = re.compile(
        r'4\.8\s+Undesirable\s+effects(.*)',
        re.IGNORECASE | re.DOTALL
    )
    
    match = pattern_with_overdose.search(full_text)
    if match:
        return match.group(1).strip()
    
    match = pattern_without_overdose.search(full_text)
    if match:
        return match.group(1).strip()
    
    return None 


def build_enhanced_prompt_with_ocr(base_prompt: str, medicine_name: str, ocr_results_dir: str = None) -> str:
    """
    Build an enriched prompt that includes OCR text and medicine metadata.
    """
    print(f"Building enriched prompt with OCR for: {medicine_name}")
    
    ocr_text = get_ocr_text_for_medicine(medicine_name, ocr_results_dir)
    
    enhanced_prompt = f"""{base_prompt}, DRUG INFORMATIONS : {get_medecine_infos(medicine_name)}, OCR TEXT: {ocr_text}
"""
    print(enhanced_prompt)
    return enhanced_prompt
