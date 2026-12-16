# Vercel runs this file as the API. It hands every /api request to the same code `python -m tactibench serve` uses.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tactibench.api import Handler


class handler(Handler):
    pass
