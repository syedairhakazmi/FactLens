import os

# settings and API keys from backend/.env (ignored by git), before anything reads the environment
from app.envfile import load_default as _load_dotenv
_load_dotenv ()

# stop transformers from importing tensorflow (keras 3 breaks it and models silently fail to load)
os.environ.setdefault ("USE_TF", "0")
