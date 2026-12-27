"""Read supplied pilot configuration without printing credentials."""
import gzip
import json
import re
from pathlib import Path

raw = gzip.decompress(Path(r"D:\Downloads\SIG_JE_405_FMB140_260209.cfg").read_bytes()).decode("utf-8-sig")
params = dict(part.split(":", 1) for part in raw.split(";") if ":" in part)
macs = {k: v for k, v in params.items() if re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}|[0-9a-fA-F]{12}", v) and set(v.replace(":", "")) != {"0"}}
result = {"source_vehicle": "SIG JE 405 (configuration template, not proof of SIG JE 401 hardware)",
          "model": params.get("FmType"), "parameter_count": len(params), "mac_parameters": macs,
          "bluetooth": {k: v for k, v in params.items() if k.isdigit() and 1100 <= int(k) <= 1200}}
from private_paths import PRIVATE
PRIVATE.mkdir(parents=True,exist_ok=True)
(PRIVATE/'tracker-profile.json').write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
