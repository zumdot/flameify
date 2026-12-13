# Shared paths for the test scripts. Run every script from any folder: python3 tests/<script>.py
import os, pathlib
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, '..', 'index.html'))   # the tool itself
TOOL = pathlib.Path(SRC).as_uri()                                  # file:// URL of the tool
OUT = os.path.join(HERE, 'out')                                    # screenshots and scratch files
os.makedirs(OUT, exist_ok=True)
