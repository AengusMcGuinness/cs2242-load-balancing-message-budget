#!/usr/bin/env python3
"""Independent Poppler/raster check of Figure 4 at T=10 and T=25.

Uses raster tick detection and black-pixel centroids; does not use MuPDF
vector drawings, the legacy stroke indices, or legacy curve coordinates.
Broad response bands identify the visually separated curves only.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
URL='https://www.eecs.harvard.edu/~michaelm/NEWWORK/postscripts/oldinfo-jver-submit.pdf'
BANDS={
    ('random',10):(9.7,10.3),('stale2',10):(4.85,5.55),
    ('time_based',10):(4.2,4.82),('record_insert',10):(2.8,3.4),
    ('random',25):(9.7,10.3),('stale2',25):(7.6,8.7),
    ('time_based',25):(5.3,6.4),('record_insert',25):(3.2,4.0),
}


def read_raster(paper,page,dpi):
    with tempfile.TemporaryDirectory() as temporary:
        prefix=Path(temporary)/'page'
        subprocess.run(['pdftoppm','-f',str(page),'-l',str(page),'-r',str(dpi),'-gray','-png','-singlefile',str(paper),str(prefix)],check=True)
        return np.array(Image.open(prefix.with_suffix('.png')).convert('L'))


def curve_fits(raster,xfit,yfit,policy,t,low,high):
    fits=[]
    for width in (.6,.8,1.0):
        for threshold in (64,128,192):
            x=np.polyval(xfit,t)
            x0=int(np.floor(x-width*xfit[0]));x1=int(np.ceil(x+width*xfit[0]))
            y0=int(np.floor(np.polyval(yfit,high)));y1=int(np.ceil(np.polyval(yfit,low)))
            centroids=[]
            for col in range(x0,x1+1):
                ink=np.flatnonzero(raster[y0:y1+1,col]<threshold)+y0
                if len(ink):centroids.append((col,float(ink.mean())))
            if len(centroids)<8:raise ValueError('Too few ink columns for a local curve fit')
            xx,yy=np.array(centroids).T;fit=np.polyfit(xx,yy,1)
            value=float((np.polyval(fit,x)-yfit[1])/yfit[0])
            fits.append(dict(policy=policy,interval=t,half_window=width,black_threshold=threshold,ink_columns=len(xx),estimate=value))
    return fits


def centers(indices):
    return np.array([run.mean() for run in np.split(indices,np.flatnonzero(np.diff(indices)>1)+1) if len(run)])


def journal_check(paper,output,dpi,author):
    # Journal PDF page 8, printed page 13. Its scanned plot has thick ticks.
    raster=read_raster(paper,8,dpi);scale=dpi/72
    x0,x1=round(170*scale),round(370*scale);y0,y1=round(100*scale),round(260*scale)
    region=raster[y0:y1,x0:x1]<128
    axis_columns=np.flatnonzero(region.mean(axis=0)>.8)+x0
    axis_x=(axis_columns.min()+axis_columns.max())/2
    horizontal=np.flatnonzero(region[:,round(185*scale)-x0:round(355*scale)-x0].mean(axis=1)>.8)+y0
    axis_y=centers(horizontal)[-1]
    x_ticks=centers(np.flatnonzero(raster[round(axis_y+2*scale),x0:x1]<128)+x0)
    y_ticks=centers(np.flatnonzero(raster[y0:y1,round(axis_x-2*scale)]<128)+y0)
    if len(x_ticks)!=6 or len(y_ticks)!=7:raise ValueError('Recheck journal plot tick detection')
    xfit=np.polyfit(np.arange(0,26,5),x_ticks,1);yfit=np.polyfit(np.arange(12,-1,-2),y_ticks,1)
    rows=[];fits=[]
    bands={p:band for (p,t),band in BANDS.items() if t==25}
    bands['round_robin']=(5.0,5.3)
    for policy,(low,high) in bands.items():
        group=curve_fits(raster,xfit,yfit,policy,25,low,high);fits.extend(group)
        estimates=[r['estimate'] for r in group];median=float(np.median(estimates))
        previous=next((r['raster_estimate'] for r in author if r['policy']==policy and r['interval']==25),'')
        rows.append(dict(policy=policy,interval=25,journal_raster_estimate=median,method_min=min(estimates),method_max=max(estimates),
                         author_raster_estimate=previous,journal_minus_author=median-previous if previous!='' else ''))
    for filename,data in (('journal_extraction.csv',rows),('journal_fits.csv',fits)):
        with (output/filename).open('w',newline='') as f:
            w=csv.DictWriter(f,data[0]);w.writeheader();w.writerows(data)
    metadata=dict(source='https://www.eecs.harvard.edu/~michaelm/postscripts/tpds2000.pdf',
                  sha256=hashlib.sha256(paper.read_bytes()).hexdigest(),page_pdf=8,page_printed=13,dpi=dpi,
                  x_ticks_pixels=x_ticks.tolist(),y_ticks_pixels=y_ticks.tolist(),x_fit=xfit.tolist(),y_fit=yfit.tolist(),
                  bands={p:list(b) for p,b in bands.items()},method='same raster-centroid method; scanned journal version; method range is not a confidence interval')
    (output/'journal_method.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print('Journal time-based T=25:',next(r['journal_raster_estimate'] for r in rows if r['policy']=='time_based'))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--paper',type=Path,required=True)
    parser.add_argument('--journal',type=Path,help='Optional final journal PDF for a separate T=25 source-version check')
    parser.add_argument('--output',type=Path,default=ROOT/'results/full/fig4_audit')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    dpi=600;scale=dpi/72
    raster=read_raster(args.paper,15,dpi)
    # Tick marks cross these two scanlines, separate from labels/curves.
    x_ticks=np.flatnonzero(raster[round(308*scale),round(155*scale):round(375*scale)]<128)+round(155*scale)
    y_ticks=np.flatnonzero(raster[round(145*scale):round(310*scale),round(157*scale)]<128)+round(145*scale)
    if len(x_ticks)!=6 or len(y_ticks)!=8:raise ValueError('Recheck tick scanlines for this PDF/rendering')
    xfit=np.polyfit(np.arange(0,26,5),x_ticks,1)
    yfit=np.polyfit(np.arange(14,-1,-2),y_ticks,1)
    legacy={(r['policy'],float(r['interval'])):float(r['published_approx']) for r in csv.DictReader((ROOT/'results/full/fig4_digitized/comparison.csv').open())}
    rows=[];fits=[]
    for (policy,t),(low,high) in BANDS.items():
        group=curve_fits(raster,xfit,yfit,policy,t,low,high);fits.extend(group)
        estimates=[r['estimate'] for r in group]
        median=float(np.median(estimates))
        rows.append(dict(policy=policy,interval=t,legacy_vector_estimate=legacy[policy,t],raster_estimate=median,
                         raster_minus_vector=median-legacy[policy,t],method_min=min(estimates),method_max=max(estimates)))
    for filename,data in (('raster_extraction.csv',rows),('raster_fits.csv',fits)):
        with (args.output/filename).open('w',newline='') as f:
            w=csv.DictWriter(f,data[0]);w.writeheader();w.writerows(data)
    metadata=dict(source=URL,sha256=hashlib.sha256(args.paper.read_bytes()).hexdigest(),page_printed=15,dpi=dpi,
                  renderer=subprocess.run(['pdftoppm','-v'],capture_output=True,text=True,check=True).stderr.splitlines()[0],
                  x_ticks_pixels=x_ticks.tolist(),y_ticks_pixels=y_ticks.tolist(),x_fit=xfit.tolist(),y_fit=yfit.tolist(),
                  bands=[dict(policy=p,interval=t,low=lo,high=hi) for (p,t),(lo,hi) in BANDS.items()],
                  method='median of local pixel-centroid linear fits; three windows and three thresholds; method range is not a confidence interval')
    (args.output/'raster_method.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print('Raster/vector maximum absolute difference:',max(abs(r['raster_minus_vector']) for r in rows))
    if args.journal:journal_check(args.journal,args.output,dpi,rows)


if __name__=='__main__':main()
