import os

from cryptography.fernet import Fernet

os.environ.setdefault("JOBAGENT_ENCRYPTION_KEY", Fernet.generate_key().decode())
os.environ["JOBAGENT_DB_URL"] = "sqlite:///./test_jobagent.db"
if os.path.exists("test_jobagent.db"):
    os.remove("test_jobagent.db")
os.environ.setdefault("JOBAGENT_SECRET_KEY", "test-secret")
