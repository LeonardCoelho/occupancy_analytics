"""Pastas do projeto usadas pelo pipeline de dados."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / 'data' / 'raw'
PROCESSED_DIR = BASE_DIR / 'data' / 'processed'
CONFIG_DIR = BASE_DIR / 'data' / 'config'
