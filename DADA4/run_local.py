"""Run your app on your own computer. Given.

    python run_local.py      # then open http://localhost:7861/cloud

Press Ctrl+C to stop it.
"""
import os

# These have to be set before app.py reads its settings.
os.environ.update(DADA4_WHERE="local", HOST="127.0.0.1", PORT="7861")

from app import main

print("Open http://localhost:7861/cloud")
main()
