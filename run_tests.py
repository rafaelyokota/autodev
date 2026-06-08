#!/usr/bin/env python3
"""Roda todos os testes sem dependência de pytest."""
import subprocess
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
result = subprocess.run([sys.executable, "tests/test_all.py"], env={**os.environ, "PYTHONPATH": "."})
sys.exit(result.returncode)
