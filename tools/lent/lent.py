"""Greffon pytest pour l'outil compilé avec ASan : les attentes de Playwright à 30 s au lieu de 5."""
from playwright.sync_api import expect

expect.set_options(timeout=30_000)
