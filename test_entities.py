#!/usr/bin/env python3

from uuid import UUID, uuid4
from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field, create_engine

class TestClient(SQLModel, table=True):
    __tablename__ = "test_clients"
    
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(max_length=255)

if __name__ == "__main__":
    engine = create_engine("sqlite:///test.db")
    SQLModel.metadata.create_all(engine)
    print("Test successful!")