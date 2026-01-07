#!/usr/bin/env python3

try:
    from app.domain.entities_new import Client
    print("Import successful!")
    print(f"Client table name: {Client.__tablename__}")
    
    # Test creating an instance
    client = Client(name="Test", organization="test-org", pat="test-pat")
    print(f"Client created: {client}")
    print(f"Client ID: {client.id}")
    
except Exception as e:
    print(f"Import failed: {e}")
    import traceback
    traceback.print_exc()