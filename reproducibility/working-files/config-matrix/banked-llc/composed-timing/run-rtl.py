from pathlib import Path
import json,subprocess,sys
w=Path(__file__).resolve().parent;bits=sys.argv[1];cmd=json.loads((w/f'rtl-{bits}-command.json').read_text());r=subprocess.run(cmd);sys.exit(r.returncode)
