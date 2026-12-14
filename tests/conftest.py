import sys
from pathlib import Path
SKILL = Path(__file__).resolve().parents[1] / "skills" / "simplified-prompt-english"
sys.path.insert(0, str(SKILL))
