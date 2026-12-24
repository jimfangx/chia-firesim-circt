from pathlib import Path
import json
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

row_paths = list((ROOT / '.local/config-matrix/gpio-peekpoke-before-native-20261120/rows').glob('*/result.json'))
rows = [json.loads(p.read_text()) for p in row_paths]
row = next(r for r in rows if r['target'] == 'chipyard.GPIORocketConfig')
assert row['status'] == 'compile_failed' and 'requires one UInt1 reset poke, no peeks' in row['stderr_tail']
command = row['command'].copy()
command[command.index('--output-dir') + 1] = str(work / 'pre-native-graph')
command += ['--emit-debug-snapshots', '--debug-snapshot-filter=post-fame-uart-control']
sha = matrix.digest(command[0])
assert sha == row['compiler_sha256']
with (work / 'replay.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
assert result.returncode != 0
assert 'requires one UInt1 reset poke, no peeks' in (work / 'replay.log').read_text()
assert matrix.digest(command[0]) == sha
graph = work / 'pre-native-graph/post-fame-uart-control.mlir'
assert graph.is_file()
matrix.write_json(work / 'replay.json', {'command': command, 'returncode': result.returncode,
                  'compiler_sha256': sha, 'graph_sha256': matrix.digest(graph),
                  'expected_remaining_failure': 'Native multi-port PeekPoke cycle engine is unimplemented'})
print('Actual multi-port PeekPoke prebinding graph saved', flush=True)
