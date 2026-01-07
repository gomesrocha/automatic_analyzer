#!/usr/bin/env python3

from sqlmodel import SQLModel, Field

class SimpleClient(SQLModel, table=True):
    id: int = Field(primary_key=True)
    name: str

if __name__ == "__main__":
    print("Simple test successful!")
    client = SimpleClient(id=1, name="test")
    print(f"Client: {client}")