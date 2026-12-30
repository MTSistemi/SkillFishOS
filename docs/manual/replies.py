#!/usr/bin/env python3
"""What the helper of the Control Center answers on this machine, for the pictures.

    sudo replies.py > replies.json

Only the commands that read: nothing is changed.
"""
import json
import os
import subprocess
import sys

HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../apps/control-center/skillfish-cc-helper")
READ = ("ping", "get", "gov-get", "cpu-limits", "cpu-cores", "cpu-gov", "core-unlock", "coreunlock-efi", "cu-get", "scx")

asked = "".join(json.dumps({"cmd": c}) + "\n" for c in READ)
said = subprocess.run([sys.executable, HELPER], input=asked, capture_output=True, text=True, timeout=120).stdout.splitlines()
json.dump(dict(zip(READ, map(json.loads, said[1:]))), sys.stdout, indent=1)
