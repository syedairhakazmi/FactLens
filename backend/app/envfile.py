"""reads settings and API keys from backend/.env into the environment

why: a key set with `setx` or typed into a terminal is easy to lose or to leave in the wrong terminal. backend/.env is one local file
next to the code. it is ignored by git (see .gitignore), so keys in it are not committed; backend/.env.example is the committed
template without secrets.

format: one NAME=value per line. blank lines and lines starting with # are ignored, an `export ` prefix is allowed, matching quotes
around a value are removed, and an unquoted value stops at " #". a name with an empty value is skipped, so a placeholder line such as
GROQ_API_KEY= never clears a key that is set elsewhere.

precedence: a value in .env REPLACES a value of the same name already in the environment (for example an older key saved with setx).
FACTLENS_NO_DOTENV=1 switches the loading off (the unit tests do this).

values are never printed or logged: load_env_file returns only the NAMES it set.
"""

import os
import re

_NAME = re.compile (r"^[A-Za-z_][A-Za-z0-9_]*$")

def parse (text):
    # {name: value} for the usable lines of an .env file's text
    found = {}
    for raw_line in (text or "").splitlines ():
        line = raw_line.strip ()
        if len (line) == 0 or line.startswith ("#"):
            continue
        if line.startswith ("export "):
            line = line [len ("export "):].lstrip ()
        if "=" not in line:
            continue
        name, value = line.split ("=", 1)
        name, value = name.strip (), value.strip ()
        if not _NAME.match (name):
            continue
        if len (value) >= 2 and value [0] == value [-1] and value [0] in "\"'":
            value = value [1:-1]
        elif " #" in value:
            value = value.split (" #", 1) [0].rstrip ()
        if len (value) == 0:
            continue
        found [name] = value
    return found

def load_env_file (path, override = True):
    # puts the settings of the file at `path` into os.environ and returns the names it set (never the values). a missing or
    # unreadable file sets nothing
    try:
        with open (path, "r", encoding = "utf-8-sig") as file:
            settings = parse (file.read ())
    except OSError:
        return []
    names = []
    for name, value in settings.items ():
        if override or name not in os.environ:
            os.environ [name] = value
            names.append (name)
    return names

def load_default ():
    # backend/.env, unless FACTLENS_NO_DOTENV=1
    if os.environ.get ("FACTLENS_NO_DOTENV", "0") == "1":
        return []
    return load_env_file (os.path.join (os.path.dirname (os.path.dirname (os.path.abspath (__file__))), ".env"))
