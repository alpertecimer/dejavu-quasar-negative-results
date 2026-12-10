"""Recompute E04 / PH06b scores and simulated null maxima from 60 local FITS inputs."""
import argparse, csv, hashlib, json
from pathlib import Path
from itertools import product
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

BASE = Path(__file__).resolve().parent
LEDGER = BASE.parent / "imaging"
F = np.fft.fftfreq(63)/.262

def render(kernel,x,y=0,h=0):
    def phase(v):
        return np.exp(-2j*np.pi*F*np.asarray(v)-2*np.pi**2*F**2*np.asarray(h)**2)
    grid = kernel*phase(x)[...,None,:]*phase(y)[...,:,None]
    return np.fft.ifft2(grid).real[...,19:44,19:44].reshape(grid.shape[:-2]+(625,))

def nuisance(k,xy,h):
    cols=[np.ones(625)]
    for x,y in xy:
        p=render(k,x,y)
        a,b,c,d=[render(k,x+u,y+v) for u,v in [(.01,0),(-.01,0),(0,.01),(0,-.01)]]
        cols.extend([p,a-b,c-d,a+b+c+d-4*p])
        if h:
            cols.append(render(k,x,y,h))
    return np.column_stack(cols)

def kernel_grid(k):
    if k.shape==(31,31):
        expanded=np.pad(k,16)
        assert np.array_equal(expanded[16:47,16:47],k)
        assert np.isclose(expanded.sum(dtype=float),k.sum(dtype=float),atol=1e-10)
        return expanded
    assert k.shape==(63,63)
    return k

GRID=list(product([i/10 for i in range(2,9)],[i*.15 for i in range(-4,5)],[.25,.45,.70,0.]))
PLACES=list(product([.37,.63],[0.,-.35,.35]))
LEVELS=[(10,10),(30,30),(15,30)]
CASES=[('blank',0.,0.,0.,0,0)]
CASES += [('point',f,t,0.,30,30) for f,t in PLACES]
CASES += [('host',f,0.,h,30,30) for f,h in product([0.,1.],[.35,.65])]
CASES += [('extended',f,t,h,r,z) for (f,t),h,(r,z) in product(PLACES,[.35,.55],LEVELS)]


def sky(ab,specs):
    origin=ab[0]
    scale=np.array([np.cos(np.deg2rad(ab[:,1].mean())),1.])*3600
    axis=(ab[1]-origin)*scale
    normal=np.array([-axis[1],axis[0]])/np.linalg.norm(axis)
    return origin+np.array([f*axis+t*normal for f,t,h in specs])/scale

POSITIONS=list(product([.32,.59],[-.47,-.23,.23,.47]))
TESTS=CASES+[('point',f,t,0.,30,30) for f,t in POSITIONS]+[
    ('host',f,0.,h,30,30) for f,h in product([0.,1.],[.40,.60])]+[
    ('extended',f,t,h,r,30) for (f,t),h,r in product(POSITIONS,[.38,.58],[30,15])]
NEG=[i for i,c in enumerate(CASES) if c[0]!='extended']


def mad(x):
    return float(1.4826*np.median(np.abs(x-np.median(x))))


def scales(im,iv,origin,psf):
    x,y=origin
    valid=(iv>0)&np.isfinite(iv)&np.isfinite(im)
    valid[y-12:y+13,x-12:x+13]=False
    median=float(np.median(im[valid]))
    values=np.zeros_like(im,dtype=float)
    values[valid]=(im[valid]-median)*np.sqrt(iv[valid])
    mask=np.lib.stride_tricks.sliding_window_view(valid,(7,7)).all(axis=(-2,-1))
    if mask.sum()<100:
        raise ValueError('too few outer windows')
    windows=np.lib.stride_tricks.sliding_window_view(values,(7,7))[mask]
    core=psf[28:35,28:35]
    smooth=mad(windows.reshape(-1,49)@(core.ravel()/np.linalg.norm(core)))
    pixel=mad(values[valid])
    if not (np.isfinite([smooth,pixel]).all() and min(smooth,pixel)>0):
        raise ValueError('invalid field scale')
    return dict(local=smooth,pixel=pixel,windows=int(mask.sum()),pixels=int(valid.sum()),sky=median)

POS=list(product([.41,.68],[-.39,-.19,.19,.39]))
NEW=[('extended',f,t,h,30,30) for f,t in POS for h in [.32,.52]]
NEW += [('point',f,t,0.,30,30) for f,t in POS]
NEW += [('host',f,0.,h,30,30) for f,h in product([0.,1.],[.30,.55])]
ALL=TESTS+NEW
SIZES=[5,3,7]
N=256
DIFF=np.flatnonzero([h>0 for f,t,h in GRID])
POINT=np.flatnonzero([h==0 for f,t,h in GRID])


def patches(image,iv,origin,size,rng):
    x,y=origin
    good=np.isfinite(image)&np.isfinite(iv)&(iv>0)
    good[y-12:y+13,x-12:x+13]=False
    outer=np.zeros_like(image,dtype=float)
    outer[good]=(image[good]-np.median(image[good]))*np.sqrt(iv[good])
    def windows(a):
        return np.lib.stride_tricks.sliding_window_view(a,(size,size))
    pool=windows(outer)[windows(good).all(axis=(-2,-1))]
    n=(25+size-1)//size
    pick=rng.integers(len(pool),size=(N,n,n))
    sims=pool[pick].transpose(0,1,3,2,4).reshape(N,n*size,n*size)
    return sims[:,:25,:25].reshape(N,625),len(pool)

def csv_rows(name):
    with (LEDGER/name).open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def band(s,paths,index,rng):
    psf=kernel_grid(fits.getdata(paths['psf'])).astype(float)
    kernel=np.fft.fft2(psf/psf.sum())
    with fits.open(paths['native']) as hd:
        im,iv=[h.data.astype(float) for h in hd[1:]]
        wcs=WCS(hd[1].header).celestial
    ab=np.array([[c['ra'],c['dec']] for c in s['components']])
    pix=wcs.all_world2pix(ab,0)
    origin=np.rint(pix.mean(0)).astype(int)
    x,y=origin
    scale=scales(im,iv,origin,psf)["local"]
    data,var=[a[y-12:y+13,x-12:x+13].flatten() for a in [im,iv]]
    ok=(var>0)&np.isfinite(var)&np.isfinite(data)
    w=np.sqrt(var[ok])
    q,_=np.linalg.qr(nuisance(kernel,(pix-origin)*.262,.5)[ok]*w[:,None])
    def templates(spec):
        coords=(wcs.all_world2pix(sky(ab,spec),0)-origin)*.262
        return np.column_stack([render(kernel,*p,a[2])[ok]*w for p,a in zip(coords,spec,strict=True)])
    bank=templates(GRID)
    bank-=q@(q.T@bank)
    bank/=np.linalg.norm(bank,axis=0)
    add=templates([c[1:4] for c in ALL])
    add*=np.array([c[4+index] for c in ALL])/np.linalg.norm(add,axis=0)
    shift=add.T@bank
    measured=shift+(data[ok]*w)@bank
    null={}
    for size in SIZES:
        sims,count=patches(im,iv,origin,size,rng)
        null[size]=(sims[:,ok]@bank,count)
    return measured,shift[NEG],null,scale


def search(a,b):
    v=2*np.minimum(np.maximum(a,0)**2,np.maximum(b,0)**2)
    return v[...,DIFF].max(axis=-1)-v[...,POINT].max(axis=-1),DIFF[v[...,DIFF].argmax(axis=-1)]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache",type=Path,help="Folder containing PH03/ and PH04/ FITS snapshots")
    cache=parser.parse_args().cache.resolve()
    if not __debug__:
        raise SystemExit("Run without -O so verification is enabled")
    config=json.loads((BASE/"geometry.json").read_text(encoding="utf-8"))
    manifest=json.loads((LEDGER/"archive_manifest.json").read_text(encoding="utf-8"))
    paths={}
    for row in manifest["inputs"]:
        p=(cache/row["phase"]/row["path"]).resolve()
        if not p.is_relative_to(cache) or not p.is_file():
            raise SystemExit("Missing local FITS file: "+row["path"])
        if p.stat().st_size!=row["bytes"] or hashlib.sha256(p.read_bytes()).hexdigest()!=row["sha256"]:
            raise SystemExit("Snapshot differs: "+p.name)
        paths.setdefault((row["system"],row["band"]),{})[row["kind"]]=p
    ledger={(r["field"],int(r["case"])):r for r in csv_rows("trials.csv")}
    maxima={(r["field"],int(r["patch_size_pixels"]),int(r["draw"])):float(r["max_score"]) for r in csv_rows("null_maxima.csv")}
    assert len(ledger)==15*39 and len(maxima)==15*3*256 and len(config)==15
    ids=[int(c["case"]) for c in csv_rows("cases.csv")]
    for i,s in enumerate(config):
        name=s["name"]
        rng=np.random.default_rng(46021+i)
        r,z=[band(s,paths[name,b],j,rng) for j,b in enumerate("rz")]
        for size in SIZES:
            scores,_=search(r[2][size][0][:,None,:]+r[1],z[2][size][0][:,None,:]+z[1])
            expected=[maxima[name,size,j] for j in range(N)]
            np.testing.assert_allclose(scores.max(axis=1),expected,rtol=1e-7,atol=1e-6)
        for key,x,y in [("original",1.,1.),("local",r[3],z[3])]:
            scores,best=search(r[0]/x,z[0]/y)
            np.testing.assert_allclose(scores[ids],[float(ledger[name,j][key+"_score"]) for j in ids],rtol=1e-7,atol=1e-6)
            for j,c in enumerate(ALL):
                if j in ids and c[0]=="extended":
                    f,t,_=GRID[best[j]]
                    error=float(np.hypot((f-c[1])*s["sep"],t-c[2]))
                    assert np.isclose(error,float(ledger[name,j][key+"_error_arcsec"]),atol=1e-7)
    print("Verified 60 FITS hashes, 585 published trials in two score variants and 11,520 simulated maxima.")


if __name__=="__main__":
    main()
