"""Run JobPilot in the browser: prepare the database, then serve http://127.0.0.1:8000"""
import os

from jobagent.desktop import configure_env, ensure_browser, prepare_database

if __name__ == "__main__":
    configure_env()
    prepare_database()
    try:
        ensure_browser(print)  # quick when already installed
    except Exception as e:  # job search still works; only form filling needs the browser
        print(f"Browser engine setup failed: {e}")
    import uvicorn
    uvicorn.run("jobagent.asgi:application", host=os.getenv("JOBAGENT_HOST", "127.0.0.1"), port=int(os.getenv("JOBAGENT_PORT", "8000")),
                lifespan="off")
