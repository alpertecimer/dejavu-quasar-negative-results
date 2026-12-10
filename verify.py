"""Offline packet-integrity and published-result check. Standard library only."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    for row in (ROOT/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        sha, name = row.split('  ', 1)
        path = (ROOT/name).resolve()
        require(path.is_relative_to(ROOT) and path.is_file(), 'Missing '+name)
        require(hashlib.sha256(path.read_bytes()).hexdigest()==sha, 'Changed '+name)
    print('Release files match the included checksums.')
    data = json.loads((ROOT/'time_delay/expected.json').read_bytes())
    eligible = [k for k,v in data.items() if v['status']=='eligible']
    require(set(eligible)=={'13','16','17','18'}, 'Wrong eligible ranks')
    for method,expected in [('pearson',1),('dispersion',2)]:
        n = sum(data[k]['windows']['first']['forward'][method]['k']<=1 for k in eligible)
        require(n==expected, method)
        for order in ('forward','reverse'):
            require(data['13']['windows']['first'][order][method]['k']<=1,'Rank 13')
    print('01 | Saved lag scores: 4 eligible, 1 Pearson and 2 dispersion crossings.')
    def run(*args):
        return subprocess.check_output([sys.executable,'-I','-B',*args],cwd=ROOT,text=True,encoding='utf-8')
    print(run('seeing/replay.py').strip())
    counts=json.loads((ROOT/'seeing/derived_counts.json').read_bytes())['conditional_depth_cells']
    for suffix,target in [('sharp',233),('broad',185)]:
        cells=[v for k,v in counts.items() if k.endswith('_'+suffix)]
        require(sum(c['n'] for c in cells)==236 and sum(c['both'] for c in cells)==target,'Availability')
    img=json.loads(run('imaging/reproduce.py','--json'))
    require(not img['passed'],'The reported scientific gate must fail')
    for key,n in [('original',0),('local',3),('patch5',34)]:
        c=img['methods'][key]['controls']
        require((c['n'],c['localized'])==(112,n),'Localization failed to reproduce')
    print('03 | Imaging: 0, 3 and 34 localized out of 112, below the 56 target.')
    print('Offline verification passed. No raw observations were downloaded or refitted.')


if __name__=='__main__':
    main()
