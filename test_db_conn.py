import sys
import os
import logging

# Add current dir to path
sys.path.append(os.getcwd())

from core.database import db

logging.basicConfig(level=logging.INFO)

print("Starting DB Connection Test...")
ok, msg = db.test_connection()
if ok:
    print(f"Connection OK: {msg}")
else:
    print(f"Connection FAILED: {msg}")
