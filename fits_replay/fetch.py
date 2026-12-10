"""Optional, bounded retrieval of exact Legacy Surveys products. Stops at first mismatch."""
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
import argparse, hashlib, json, time


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    cache=parser.parse_args().cache.resolve()
    base=Path(__file__).resolve().parents[1]
    if cache.is_relative_to(base):
        raise SystemExit('Choose a cache outside the release.')
    records=json.loads((base/'imaging/archive_manifest.json').read_bytes())['inputs']
    if len(records)!=60:
        raise SystemExit('Unexpected manifest length')
    opener=build_opener(NoRedirect())
    previous=False
    for r in records:
        url=urlsplit(r['url'])
        if url.scheme!='https' or url.netloc!='www.legacysurvey.org' or url.path not in ['/viewer/coadd-psf/','/viewer/fits-cutout']:
            raise SystemExit('Unexpected archive endpoint')
        p=(cache/r['phase']/r['path']).resolve()
        if not p.is_relative_to(cache) or p.suffix!='.fits' or r['bytes']>262144:
            raise SystemExit('Unexpected path or size')
        exists=p.exists()
        if exists:
            if p.stat().st_size!=r['bytes']:
                raise SystemExit('Unexpected existing length: '+p.name)
            data=p.read_bytes()
        else:
            if previous:
                time.sleep(2)
            previous=True
            with opener.open(r['url'],timeout=15) as response:
                data=response.read(262145)
        if len(data)!=r['bytes'] or hashlib.sha256(data).hexdigest()!=r['sha256']:
            raise SystemExit('Different snapshot: '+p.name)
        if not exists:
            p.parent.mkdir(exist_ok=True,parents=True)
            with p.open('xb') as stream:
                stream.write(data)
    print('60 exact FITS inputs verified.')


if __name__=='__main__':
    main()
