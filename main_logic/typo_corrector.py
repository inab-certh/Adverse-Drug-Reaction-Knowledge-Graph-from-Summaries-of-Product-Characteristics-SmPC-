import re
import difflib
from typing import Dict, List, Set, Tuple
from rdflib import Graph
from config import REQUIRED_CLASSES_EXACT, OPTIONAL_CLASSES_EXACT, ALL_VALID_CLASSES
import json
import datetime

# ---------------------------------------------------------------------------
# Common, observed class-name variations to normalize when fixing TTL files.
# Add new variants here as you discover them; the correct canonical key is the
# dict key and the list contains accepted variants that should be normalized to it.
# ---------------------------------------------------------------------------
COMMON_TYPOS = {
    # Core classes with observed variations
    "InternationalNonproprietaryName": [
        "InternationalNonproprietaryName",
        "InternationalNonProprietaryName",
        "International_Nonproprietary_Name",
        "InternationalNonproprietary_Name",
        "InternationalNonproprietaryname",
        "InternationalNonProprietaryname"
    ],
    "SystemOrganClass": [
        "SystemOrganClass",
        "System_Organ_Class",
        "SystemOrgan_Class",
        "System_OrganClass",
        "SystemOrganclass",
        "SystemorganClass"
    ],
    "AdverseReaction": [
        "AdverseReaction",
        "Adverse_Reaction",
        "AdverseReactions",
        "Adverse_Reactions"
    ],
    "ActiveSubstance": [
        "ActiveSubstance",
        "Active_Substance",
        "ActiveSubstances",
        "Active_Substances"
    ],
    "TherapeuticIndication": [
        "TherapeuticIndication",
        "Therapeutic_Indication",
        "TherapeuticIndications",
        "Therapeutic_Indications"
    ],
    "TherapeuticArea": [
        "TherapeuticArea",
        "Therapeutic_Area",
        "TherapeuticAreas",
        "Therapeutic_Areas"
    ],
    "PharmacotherapeuticGroup": [
        "PharmacotherapeuticGroup",
        "Pharmacotherapeutic_Group",
        "PharmacotherapeuticGroups"
    ]
}

# File path used to persist newly learned corrections across runs.
LEARNED_CORRECTIONS_FILE = "learned_corrections.json"


class TypoCorrector:
    """
    Utility class to detect and correct class-name typos in Turtle files.

    Behavior:
      - Uses a known list of acceptable class names (from config).
      - Applies learned corrections saved on disk (round-trips in JSON).
      - Normalizes common variants defined in COMMON_TYPOS.
      - Falls back to similarity-based matching if needed.
      - Provides helpers to correct in-memory TTL content or files in place.

    Note:
      There are two definitions of 'correct_class_name' in this module.
      In Python, the second definition (further below) overrides the first.
      We keep both here for traceability but the latter is the effective one.
    """
    def __init__(self):
        self.all_valid_classes = ALL_VALID_CLASSES
        self.learned_corrections = self.load_learned_corrections()

    def load_learned_corrections(self) -> Dict[str, str]:
        """Load previously learned corrections from JSON; return empty dict if not found."""
        try:
            with open(LEARNED_CORRECTIONS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def save_learned_corrections(self):
        """Persist learned corrections to JSON."""
        with open(LEARNED_CORRECTIONS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.learned_corrections, f, ensure_ascii=False, indent=2)

    def find_best_match(self, typo: str, candidates: Set[str], threshold: float = 0.8) -> str:
        """
        Heuristically find the best candidate for a given typo among known class names.

        Strategy:
          - Skip candidates that are substrings inside longer class names (to avoid over-correction).
          - Skip candidates whose length differs by more than 50% of the shorter one.
          - Compute similarity via a weighted combo of SequenceMatcher ratio and normalized Levenshtein.
          - Return the first candidate above the given threshold with the highest combined score.
        """
        best_match = None
        best_ratio = 0.0

        for candidate in candidates:
            # Avoid correcting if the candidate is a substring within the longer typo (e.g., "AdverseReaction" inside "SeriousAdverseReaction")
            if candidate.lower() in typo.lower() and len(typo) > len(candidate):
                continue

            # Avoid extreme length mismatches (> 50%)
            length_diff = abs(len(typo) - len(candidate))
            if length_diff > min(len(typo), len(candidate)) * 0.5:
                continue

            # Similarity metrics
            ratio1 = difflib.SequenceMatcher(None, typo.lower(), candidate.lower()).ratio()

            # Normalized Levenshtein-based ratio
            max_len = max(len(typo), len(candidate))
            if max_len > 0:
                lev_distance = self.levenshtein_distance(typo.lower(), candidate.lower())
                ratio2 = 1 - (lev_distance / max_len)
            else:
                ratio2 = 1.0

            # Weighted combination (tune weights as needed)
            combined_ratio = (ratio1 * 0.7) + (ratio2 * 0.3)

            if combined_ratio > best_ratio and combined_ratio >= threshold:
                best_ratio = combined_ratio
                best_match = candidate

        return best_match

    def correct_class_name(self, class_name: str) -> Tuple[str, bool]:
        """
        First (shadowed) version of class-name correction — kept for reference.

        The second version below overrides this definition at runtime.
        """
        # 1) Already valid
        if class_name in self.all_valid_classes:
            return class_name, False

        # 2) Classes explicitly protected from correction
        protected_classes = {
            "SeriousAdverseReaction",
            "MildAdverseReaction",
            "ModerateAdverseReaction",
            "SevereAdverseReaction",
            "DrugRelatedAdverseReaction",
            "UnexpectedAdverseReaction"
        }
        if class_name in protected_classes:
            print(f"Info - Protected class not corrected: {class_name}")
            return class_name, False

        # 3) Learned corrections
        if class_name in self.learned_corrections:
            correction = self.learned_corrections[class_name]
            print(f"Applied learned correction: {class_name} -> {correction}")
            return correction, True

        # 4) Common typo corrections
        for correct_class, variants in COMMON_TYPOS.items():
            if class_name in variants:
                print(f"Applied common correction: {class_name} -> {correct_class}")
                return correct_class, True

        # 5) Similarity-based correction (stricter threshold)
        best_match = self.find_best_match(class_name, self.all_valid_classes, threshold=0.8)
        if best_match:
            print(f"Applied similarity-based correction: {class_name} -> {best_match}")
            self.learned_corrections[class_name] = best_match
            self.save_learned_corrections()
            return best_match, True

        # 6) No correction
        print(f"Info - No correction found for: {class_name}")
        return class_name, False

    def levenshtein_distance(self, s1: str, s2: str) -> int:
        """
        Compute the Levenshtein edit distance between two strings.

        This is a classic dynamic programming implementation with O(len(s1)*len(s2)) time.
        """
        if len(s1) < len(s2):
            return self.levenshtein_distance(s2, s1)

        if len(s2) == 0:
            return len(s1)

        previous_row = list(range(len(s2) + 1))
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row

        return previous_row[-1]

    def correct_class_name(self, class_name: str) -> Tuple[str, bool]:
        """
        Effective class-name correction method (overrides the earlier definition).

        Order of checks:
          1) Already valid -> no change.
          2) Apply learned corrections, if any.
          3) Normalize using common typo variants.
          4) Similarity-based fallback with default threshold.
          5) Otherwise, return the original class name unchanged.
        """
        # 1) Already valid
        if class_name in self.all_valid_classes:
            return class_name, False

        # 2) Learned corrections
        if class_name in self.learned_corrections:
            correction = self.learned_corrections[class_name]
            print(f"Applied learned correction: {class_name} -> {correction}")
            return correction, True

        # 3) Common variants
        for correct_class, variants in COMMON_TYPOS.items():
            if class_name in variants:
                print(f"Applied common correction: {class_name} -> {correct_class}")
                return correct_class, True

        # 4) Similarity-based fallback (default threshold from find_best_match)
        best_match = self.find_best_match(class_name, self.all_valid_classes)
        if best_match:
            print(f"Applied similarity-based correction: {class_name} -> {best_match}")
            # Persist this learning for future runs
            self.learned_corrections[class_name] = best_match
            self.save_learned_corrections()
            return best_match, True

        # 5) Nothing to correct
        print(f"No correction found for: {class_name}")
        return class_name, False

    def correct_ttl_content(self, ttl_content: str) -> Tuple[str, List[str]]:
        """
        Correct class names in the provided TTL text.

        Returns:
            corrected_content (str): The TTL content after replacements.
            corrections_applied (List[str]): Human-readable list of corrections performed.
        """
        corrections_applied = []
        corrected_content = ttl_content

        # Regex to detect statements of the form ':Instance a :Class'
        class_pattern = r':(\w+)\s+a\s+:(\w+)'

        for match in re.finditer(class_pattern, ttl_content):
            instance_name = match.group(1)
            class_name = match.group(2)

            corrected_class, was_corrected = self.correct_class_name(class_name)

            if was_corrected:
                old_declaration = f":{instance_name} a :{class_name}"
                new_declaration = f":{instance_name} a :{corrected_class}"
                corrected_content = corrected_content.replace(old_declaration, new_declaration)

                corrections_applied.append(f"{class_name} -> {corrected_class}")

        return corrected_content, corrections_applied

    def validate_and_correct_file(self, file_path: str) -> Dict[str, any]:
        """
        Validate and correct a TTL file in-place.

        Steps:
          - Read the file content.
          - Apply class-name corrections.
          - If any changes were made, write the corrected content back.
          - Return a summary dict with counts and details.
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                original_content = f.read()

            corrected_content, corrections = self.correct_ttl_content(original_content)

            # Persist changes only if corrections were applied
            if corrections:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(corrected_content)

                print(f"{len(corrections)} corrections applied:")
                for correction in corrections:
                    print(f"   - {correction}")

            return {
                "corrections_applied": len(corrections),
                "corrections_list": corrections,
                "file_corrected": len(corrections) > 0
            }

        except Exception as e:
            print(f"Error during correction: {e}")
            return {
                "corrections_applied": 0,
                "corrections_list": [],
                "file_corrected": False,
                "error": str(e)
            }


# Global, ready-to-use instance
typo_corrector = TypoCorrector()
