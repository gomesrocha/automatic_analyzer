#!/usr/bin/env python3

try:
    from app.domain.entities import Client
    print("Import successful!")
    print(f"Client table name: {Client.__tablename__}")
    print(f"Client fields: {list(Client.__fields__.keys())}")
except Exception as e:
    print(f"Import failed: {e}")
    import traceback
    traceback.print_exc()