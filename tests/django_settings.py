"""Settings for tests: throwaway keys and data folder, set before jobagent reads them.
Needs the PostgreSQL server (docker compose up -d db); Django makes its own test database."""
import os
import tempfile

from cryptography.fernet import Fernet

os.environ["JOBAGENT_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["JOBAGENT_SECRET_KEY"] = "test-secret-" + "x" * 50
os.environ["JOBAGENT_DATA_DIR"] = tempfile.mkdtemp(prefix="jobpilot-test-")

os.environ["AI_PROVIDER"] = "off"  # never talk to a model from a test
os.environ["JOBAGENT_SCHEDULER"] = "0"

from jobagent.settings import *  # noqa: E402,F401,F403
