"""Docker: saudável se o collector gravou e recebeu dados há menos de 3 minutos."""
import json
import os
import pathlib
import sys
import time

s = json.loads((pathlib.Path(os.environ.get("EDGELAB_DATA", "data")) / "live" / "status.json").read_text())
sys.exit(time.time() * 1000 - min(s["updated_at"], s["last_message"]) > 180_000)
