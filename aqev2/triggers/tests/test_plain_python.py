"""The live monitor runs on GitHub on plain Python: no numpy, pandas, requests or pyarrow. 22 Dec 2026: the first run after the merge failed because
execution_list.py pulled numpy in through setups.py; every test here had numpy installed, so none saw it."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CODE = """
import sys
class Block:
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in ('numpy', 'pandas', 'requests', 'pyarrow'):
            raise ModuleNotFoundError('not on GitHub: ' + name)
sys.meta_path.insert(0, Block())
sys.path.insert(0, 'aqev2/triggers')
import monitor
import trade_cockpit.block, trade_cockpit.engine, trade_cockpit.weather_table
print('ok')
"""


def test_the_monitor_and_the_cockpit_load_without_numpy_or_pandas():
    r = subprocess.run([sys.executable, "-c", CODE], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr[-800:]
