from __future__ import annotations

import os


# Force deterministic local test behavior regardless of backend/.env defaults.
os.environ["MUSIC_PROVIDER"] = "mock"
os.environ["AGENT_PROVIDER"] = "rule"
