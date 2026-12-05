"""MSYS2-Shim fuer star-charter: os.system() ueber bash statt cmd.exe ausfuehren.

Die Python-Skripte von star-charter rufen Shell-Befehle mit POSIX-Quoting auf
(mkdir -p '...', wget '...', rm -f ...). Unter MinGW-Python landet os.system in
cmd.exe und scheitert. build_starcharter.sh setzt PYTHONPATH auf diesen Ordner,
wenn es unter MSYS2 laeuft; unter Linux/Docker wird der Shim nicht gebraucht.
"""
import os
import shutil
import subprocess
import sys

if sys.platform == "win32" and os.environ.get("MSYSTEM"):
    _bash = shutil.which("bash") or r"C:\msys64\usr\bin\bash.exe"

    def _system(command):
        return subprocess.call([_bash, "-c", command])

    os.system = _system
