"""Download a speech model for the live video module (run once, needs internet).

The live module never downloads anything while it runs, it only uses models already in the Hugging Face cache. Without one you get
"NoModel: no speech model is available locally". Run this once from backend/:

    python scripts/download_speech_model.py small            # about 0.5 GB, fine on a CPU (recommended to start)
    python scripts/download_speech_model.py base             # about 0.15 GB, fastest, least accurate
    python scripts/download_speech_model.py large-v3-turbo   # about 1.6 GB, most accurate, wants a GPU or a strong CPU

The module tries large-v3-turbo, then small, then base, so any one of them is enough. Set HF_TOKEN first if downloads are slow.
Use FACTLENS_LIVE_ASR_MODEL=small to make the module try a specific one first.
"""
import sys

from faster_whisper.utils import download_model

name = sys.argv[1] if len(sys.argv) > 1 else "small"
path = download_model(name)
print("downloaded", name, "to", path)
