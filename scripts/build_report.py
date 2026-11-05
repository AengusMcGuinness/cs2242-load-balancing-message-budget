#!/usr/bin/env python3
"""Build the current report and reject unresolved references or overflow."""
import argparse,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--texmf',type=Path,help='Optional local TeX package tree')
a=p.parse_args();env=os.environ.copy()
if a.texmf:env['TEXINPUTS']=str(a.texmf.resolve()/'tex/latex')+'//:'+env.get('TEXINPUTS','')
for number in range(1,4):
    result=subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','report.tex'],cwd=ROOT/'docs',env=env,text=True,capture_output=True)
    if result.returncode:
        print(result.stdout[-8000:]);raise SystemExit(result.returncode)
    print(f'LaTeX pass {number}/3 completed')
log=(ROOT/'docs/report.log').read_text()
issues=[line for line in log.splitlines() if re.search(r'Overfull|undefined references|Reference .* undefined',line)]
if issues:
    print('\n'.join(issues));raise SystemExit('Report layout/reference check failed')
print('Built docs/report.pdf with resolved references and no overfull boxes')
