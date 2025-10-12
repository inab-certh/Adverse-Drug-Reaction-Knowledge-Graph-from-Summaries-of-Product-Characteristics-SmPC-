# entities.py

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
from typing import Optional

Base = declarative_base()


class Medicine(Base):
    __tablename__ = 'smpc_info'

    id = Column(Integer, primary_key=True)
    medicament_name = Column(String(255), nullable=False)
    EMA_product_number = Column(String(100))
    Medicine_Status = Column(String(50))
    Opinion = Column(Text)
    INN = Column(String(255))
    Active_substance = Column(String(255))
    Therapeutic_area = Column(String(255))
    ATC_code = Column(String(50))
    Pharmacotherapeutic_group = Column(String(255))
    Therapeutic_indication = Column(Text)
    Medicine_URL = Column(String(500), unique=True)

    # Relations
    documents = relationship("Document", back_populates="medicament")

    def update_from_dict(self, data: dict) -> None:
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)


class Document(Base):
    __tablename__ = 'documents'

    id = Column(Integer, primary_key=True)
    medicament_id = Column(Integer, ForeignKey('smpc_info.id'))
    document_path = Column(String(500), nullable=False)
    extracted_text_path = Column(String(500))

    # Relations
    medicament = relationship("Medicine", back_populates="documents")

    def get_full_path(self, base_path: str) -> Optional[str]:
        try:
            if self.document_path:
                return f"{base_path}/{self.document_path}"
            return None
        except Exception as e:
            print(f"Debug - Error getting full path: {str(e)}")
            return None