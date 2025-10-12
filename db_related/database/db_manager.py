# db_manager.py

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager
from typing import Generator
from config.database_config import DatabaseConfig


class DatabaseManager:
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self._engine = None
        self._session_maker = None
        self._initialize_engine()

    def _initialize_engine(self) -> None:
        try:
            connection_string = self.config.get_connection_string()
            self._engine = create_engine(connection_string)
            self._session_maker = sessionmaker(bind=self._engine)
        except Exception as e:
            print(f"Debug - Database initialization error: {str(e)}")
            raise

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        session = self._session_maker()
        try:
            yield session
            session.commit()
        except Exception as e:
            print(f"Debug - Session error: {str(e)}")
            session.rollback()
            raise
        finally:
            session.close()

    def test_connection(self) -> bool:
        try:
            with self.get_session() as session:
                session.execute("SELECT 1")
            return True
        except Exception as e:
            print(f"Debug - Connection test failed: {str(e)}")
            return False