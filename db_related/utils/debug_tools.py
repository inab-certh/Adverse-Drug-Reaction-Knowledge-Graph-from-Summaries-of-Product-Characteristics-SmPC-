# debug_tools.py

from typing import Any, Callable
import time
from functools import wraps


class DebugTools:
    @staticmethod
    def print_data_info(data: Any, label: str = "") -> None:
        print(f"Debug - {label}")
        print(f"Type: {type(data)}")
        print(f"Content: {str(data)}")

    @staticmethod
    def execution_timer(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            result = func(*args, **kwargs)
            end_time = time.time()
            print(f"Debug - Function {func.__name__} took {end_time - start_time:.4f} seconds")
            return result
        return wrapper

    @staticmethod
    def check_dataframe_content(df: 'pd.DataFrame', columns: list) -> bool:
        try:
            missing_columns = [col for col in columns if col not in df.columns]
            if missing_columns:
                print(f"Debug - Missing columns: {missing_columns}")
                return False
            return True
        except Exception as e:
            print(f"Debug - Error checking DataFrame: {str(e)}")
            return False

    @staticmethod
    def validate_data_types(data: Any, expected_type: type) -> bool:
        is_valid = isinstance(data, expected_type)
        if not is_valid:
            print(f"Debug - Type mismatch: Expected {expected_type}, got {type(data)}")
        return is_valid