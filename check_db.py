#!/usr/bin/env python3
"""Check database contents."""

import sqlite3

def check_database():
    """Check database contents."""
    try:
        conn = sqlite3.connect('data_ado_analyzer.db')
        cursor = conn.cursor()
        
        # Check clients table
        cursor.execute("SELECT COUNT(*) FROM clients")
        client_count = cursor.fetchone()[0]
        print(f"Clients: {client_count}")
        
        if client_count > 0:
            cursor.execute("SELECT id, name, is_active FROM clients")
            clients = cursor.fetchall()
            for client in clients:
                print(f"  Client {client[0]}: {client[1]} (active: {client[2]})")
        
        # Check projects table
        cursor.execute("SELECT COUNT(*) FROM projects")
        project_count = cursor.fetchone()[0]
        print(f"Projects: {project_count}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_database()