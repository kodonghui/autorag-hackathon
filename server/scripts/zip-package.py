#!/usr/bin/env python3
"""Write the seven approved handover package files, with fixed zip entry names."""
import sys, zipfile
from pathlib import Path
source=Path(sys.argv[1])
output=Path(sys.argv[2])
names=["agent.md","role.md","reference.md","skill.md","인수인계서.md","install.sh","install.ps1"]
with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for name in names:
        info=zipfile.ZipInfo(name)
        info.compress_type=zipfile.ZIP_DEFLATED
        info.external_attr=((0o100755 if name=="install.sh" else 0o100644)<<16)
        z.writestr(info,(source/name).read_bytes())
