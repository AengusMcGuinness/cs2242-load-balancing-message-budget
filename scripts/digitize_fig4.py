#!/usr/bin/env python3
"""Extract Figure 4's vector strokes from Mitzenmacher's author PDF.

Requires PyMuPDF (tested 1.26.7). The published plot has filled stroke polygons,
not source data points. This extracts approximate centre lines, interpolates
across dash gaps, and retains a conservative 0.10-unit reading allowance.
It reports discrepancies rather than fitting a tolerance to the simulation.
"""
import argparse,csv,hashlib,json,os
from pathlib import Path
import numpy as np
import pymupdf

URL='https://www.eecs.harvard.edu/~michaelm/NEWWORK/postscripts/oldinfo-jver-submit.pdf'
# Zero-based page 14 (printed page 15), verified against caption and legend.
RANGES={'random':(16,28),'stale2':(28,52),'time_based':(52,80),'record_insert':(80,100)}


def main():
    p=argparse.ArgumentParser();p.add_argument('--paper',type=Path,required=True)
    p.add_argument('--summary',type=Path,default=Path('results/full/fig4_exact/summary.csv'))
    p.add_argument('--output',type=Path,default=Path('results/full/fig4_digitized'))
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    page=pymupdf.open(a.paper)[14];drawings=page.get_drawings()
    if 'Record-Insert' not in page.get_text() or len(drawings)!=111:
        raise ValueError('Unexpected PDF layout; recheck page and stroke indices')
    x_ticks=np.array([(drawings[i]['rect'].x0+drawings[i]['rect'].x1)/2 for i in range(10,16)])
    y_ticks=np.array([(drawings[i]['rect'].y0+drawings[i]['rect'].y1)/2 for i in range(1,9)])
    xfit=np.polyfit(np.arange(0,26,5),x_ticks,1)
    yfit=np.polyfit(np.arange(0,15,2),y_ticks,1)
    simulation=list(csv.DictReader(a.summary.open()));output=[];strokes={}
    for policy,(start,end) in RANGES.items():
        points=[];strokes[policy]=[]
        for drawing in drawings[start:end]:
            r=drawing['rect'];strokes[policy].append(list(r))
            # Horizontal rectangles or six-vertex filled diagonal stroke pieces.
            if len(drawing['items'])==1:
                points.extend([(r.x0,(r.y0+r.y1)/2),(r.x1,(r.y0+r.y1)/2)])
            else:
                half_width=.768/2
                points.extend([(r.x0,r.y1-half_width),(r.x1,r.y0+half_width)])
        points.sort();xs,ys=zip(*points)
        for t in (2,5,10,15,20,25):
            x=np.polyval(xfit,t)
            y=np.interp(x,xs,ys)
            digitized=(y-yfit[1])/yfit[0]
            matches=[r for r in simulation if r['policy']==policy and (policy=='random' or float(r['interval'])==t)]
            assert len(matches)==1
            r=matches[0];value=float(r['mean']);half=2.262*float(r['mean_se'])
            output.append(dict(policy=policy,interval=t,published_approx=digitized,
                reading_allowance=.10,simulation_mean=value,simulation_half_width=half,
                difference=value-digitized,within_reading_allowance=int(abs(value-digitized)<=.10+half)))
    with (a.output/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,output[0]);w.writeheader();w.writerows(output)
    (a.output/'extraction.json').write_text(json.dumps(dict(source=URL,
        sha256=hashlib.sha256(a.paper.read_bytes()).hexdigest(),page_zero_based=14,
        x_ticks=x_ticks.tolist(),y_ticks=y_ticks.tolist(),x_fit=xfit.tolist(),y_fit=yfit.tolist(),
        curve_stroke_ranges=RANGES,stroke_rectangles=strokes,reading_allowance=.10),indent=2)+'\n')
    os.environ.setdefault('MPLCONFIGDIR',str(a.output/'.mplconfig'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(7,4))
    for policy in RANGES:
        series=[r for r in output if r['policy']==policy]
        line=ax.plot([r['interval'] for r in series],[r['published_approx'] for r in series],linestyle='--',label=policy+' published')[0]
        ax.errorbar([r['interval'] for r in series],[r['simulation_mean'] for r in series],yerr=[r['simulation_half_width'] for r in series],marker='o',color=line.get_color(),label=policy+' simulation')
    ax.set(xlabel='Report interval T',ylabel='Mean response time');ax.legend(fontsize=7,ncol=2);ax.grid(alpha=.2);fig.tight_layout()
    fig.savefig('docs/figures/fig4_numerical.pdf');plt.close(fig)
    for policy in RANGES:
        series=[r for r in output if r['policy']==policy]
        print(policy,'max absolute difference',max(abs(r['difference']) for r in series),
            'within reading allowance',sum(r['within_reading_allowance'] for r in series),'/',len(series))


if __name__=='__main__':main()
