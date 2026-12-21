"""Makes `import owl` work in the tests, as it does in the competition.

The framework puts the submission directory first in `sys.path` before it
loads `player.py`; the tests do the same. `import sweepstone` works because
pytest runs from `project-work` (see its `pytest.toml`).
"""

import sys
from pathlib import Path

SUBMISSION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SUBMISSION))
