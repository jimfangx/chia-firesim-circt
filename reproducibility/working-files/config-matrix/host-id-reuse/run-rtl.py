from pathlib import Path
import json,subprocess,sys
w=Path(__file__).resolve().parent;label=sys.argv[1];cmd=json.loads((w/(label+'-command.json')).read_text());p=subprocess.run(cmd);sys.exit(p.returncode)
