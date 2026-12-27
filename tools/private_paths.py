"""Private workstation data lives outside the shared project directory."""
import os
from pathlib import Path
PRIVATE=Path(os.environ.get('GOLDI_PRIVATE_DIR',str(Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'goldi-dev/private')))
