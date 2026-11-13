import os

# stop transformers from importing tensorflow (keras 3 breaks it and models silently fail to load)
os.environ.setdefault ("USE_TF", "0")
