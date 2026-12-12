import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mockenv
ROOT = mockenv.ROOT
L = mockenv.load()

# The test sections are files in tests/sections/ (the name starts with the order number). They run in that
# order in this one namespace, so each section sees the Lua states, helpers and Python variables of the
# sections before it, exactly as when this was a single file. A failing section shows its file and line
# in the traceback.
SECTIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sections")
for _name in sorted(os.listdir(SECTIONS)):
    if _name.endswith(".py"):
        _path = os.path.join(SECTIONS, _name)
        with open(_path, encoding="utf-8") as _f:
            exec(compile(_f.read(), _path, "exec"), globals())
