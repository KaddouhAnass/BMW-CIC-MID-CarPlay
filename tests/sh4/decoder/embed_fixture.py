"""Embed a locally generated fixture, never an externally supplied media file."""
import sys
from pathlib import Path
data = Path(sys.argv[1]).read_bytes()
if not 0 < len(data) <= 8 * 1024 * 1024:
    raise SystemExit("Unexpected fixture length")
with Path(sys.argv[2]).open("w") as f:
    f.write("#include <stddef.h>\n#include <stdint.h>\nconst uint8_t r02e_fixture[]={\n")
    for i in range(0, len(data), 24):
        f.write(",".join(map(str, data[i:i+24])) + ",\n")
    f.write("};\nconst size_t r02e_fixture_len=sizeof(r02e_fixture);\n")
