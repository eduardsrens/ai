"""Turnīra aģents: iemācītā Q tabula no q_table.json, ε = 0. Importējot neko netrenē."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nikita_core import Q_PATH, QAgent  # noqa: E402

AGENT_NAME = "Nikita Q"
_agent = QAgent.load(Q_PATH)


def act(view):
    """Darbība ar lielāko Q vērtību pašreizējā stāvoklī (0 taisni, 1 pa labi, 2 pa kreisi)."""
    return _agent.best(_agent.state(view))
