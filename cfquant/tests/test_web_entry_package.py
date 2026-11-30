"""Direct source launches must not mix an embedded runtime's older wheel."""
from pathlib import Path
import json
import subprocess
import sys
import pytest


@pytest.mark.parametrize('entry', ['cfquant_web_server.py', 'main.py'])
def test_isolated_web_entry_selects_adjacent_package_before_first_import(tmp_path, entry):
    source_root = Path(__file__).resolve().parents[2]
    stale = tmp_path / "installed" / "cfquant"
    stale.mkdir(parents=True)
    (stale / "__init__.py").write_text("", encoding="utf-8")
    code = '''
import importlib.abc, importlib.machinery, json, pathlib, runpy, sys
sys.path.insert(0, STALE_ROOT)
class FirstImport(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'cfquant':
            spec = importlib.machinery.PathFinder.find_spec(fullname, path)
            print(json.dumps(str(pathlib.Path(spec.origin).resolve()), ensure_ascii=True))
            raise SystemExit(0)
sys.meta_path.insert(0, FirstImport())
runpy.run_path(ENTRY, run_name='__main__')
'''.replace("STALE_ROOT", ascii(str(stale.parent))).replace(
        "ENTRY", ascii(str(source_root / entry)))
    result = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path,
                            capture_output=True, text=True, encoding="utf-8", timeout=15)
    assert result.returncode == 0, result.stderr
    assert Path(json.loads(result.stdout.strip())) == source_root / "cfquant" / "__init__.py"


@pytest.mark.parametrize('entry', ['main.py', 'module'])
def test_python_entry_uses_cli_without_pip_even_with_invalid_index(tmp_path, entry):
    import os
    root = Path(__file__).resolve().parents[2]
    code = '''import runpy, sys
def guard(event, args):
    if event == 'subprocess.Popen' and '-m' in args[1] and 'pip' in args[1]:
        raise AssertionError('Startup tried to run pip')
sys.addaudithook(guard)
sys.path.insert(0, sys.argv[1])
entry=sys.argv[2]
sys.argv=[entry, '--dry-run', '--home', sys.argv[3], '--no-auto-start-qmt']
if entry == 'module':
    runpy.run_module('cfquant',run_name='__main__')
else:
    runpy.run_path(entry,run_name='__main__')
'''
    selected = str(root / entry) if entry != 'module' else entry
    env = dict(os.environ, CFQUANT_PIP_INDEX_URL='http://127.0.0.1:1/simple', PYTHONIOENCODING='utf-8')
    result = subprocess.run([sys.executable, '-I', '-c', code, str(root), selected, str(tmp_path / 'state')],
                            cwd=tmp_path, env=env, capture_output=True, text=True, encoding='utf-8', timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'CFQUANT_HOME=' in result.stdout
