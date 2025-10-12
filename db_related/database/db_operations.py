# db_operations.py

from typing import List, Optional, Type, TypeVar
from sqlalchemy.orm import Session
from ..utils.debug_tools import DebugTools

T = TypeVar('T')


class DatabaseOperations:
    @staticmethod
    @DebugTools.execution_timer
    def bulk_insert(session: Session, objects: List[T]) -> bool:
        try:
            session.bulk_save_objects(objects)
            return True
        except Exception as e:
            print(f"Debug - Bulk insert error: {str(e)}")
            return False

    @staticmethod
    def get_by_id(session: Session, model: Type[T], id_value: str) -> Optional[T]:
        try:
            return session.query(model).filter(model.id == id_value).first()
        except Exception as e:
            print(f"Debug - Get by ID error: {str(e)}")
            return None

    @staticmethod
    def update_object(session: Session, model: Type[T], id_value: str,
                     update_data: dict) -> bool:
        try:
            result = session.query(model).filter(model.id == id_value).update(update_data)
            return result > 0
        except Exception as e:
            print(f"Debug - Update error: {str(e)}")
            return False

    @staticmethod
    def delete_object(session: Session, model: Type[T], id_value: str) -> bool:
        try:
            result = session.query(model).filter(model.id == id_value).delete()
            return result > 0
        except Exception as e:
            print(f"Debug - Delete error: {str(e)}")
            return False