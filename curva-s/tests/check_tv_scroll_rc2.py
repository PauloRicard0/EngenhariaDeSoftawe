"""Compatibilidade: o teste RC2 foi substituído pela paginação sem rolagem interna."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("check_tv_pagination_browser.py")),run_name="__main__")
