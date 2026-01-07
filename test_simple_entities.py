#!/usr/bin/env python3

try:
    from app.domain.entities_simple import Client, Base
    from sqlalchemy import create_engine
    
    print("Import successful!")
    
    # Test creating tables
    engine = create_engine("sqlite:///test_simple.db")
    Base.metadata.create_all(engine)
    print("Tables created successfully!")
    
    # Test creating an instance
    client = Client(name="Test", organization="test-org", pat="test-pat")
    print(f"Client created: {client}")
    
except Exception as e:
    print(f"Test failed: {e}")
    import traceback
    traceback.print_exc()