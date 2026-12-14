#!/usr/bin/env python3
"""Plot ADI_SA.mag (placed + routed) to report/fig/layout.pdf"""
import os, sys
sys.argv=[sys.argv[0],'--check-only']
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
here=os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(here,'route_adi_sa.py')).read().split('# ================================================================ self check')[0])
fig,ax=plt.subplots(figsize=(7.2,5.6))
sty={'nwell':('#fff3d6',1.0,0),'metal1':('#9a9a9a',0.9,1),'metal2':('#1f3a6e',0.55,2),'metal3':('#d98a00',0.7,3)}
for dv in devs.values():
    for r in dv.rects.get('nwell',[]): ax.add_patch(Rectangle((r[0]/U,r[1]/U),(r[2]-r[0])/U,(r[3]-r[1])/U,fc=sty['nwell'][0],ec='#d9b86c',lw=.4,zorder=0))
for lay in ('metal1','metal2','metal3'):
    c,a,z=sty[lay]
    rs=[r for dv in devs.values() for r in dv.rects.get(lay,[])] if lay=='metal1' else []
    rs+= [r for r,_ in R[lay]]
    for r in rs: ax.add_patch(Rectangle((r[0]/U,r[1]/U),(r[2]-r[0])/U,(r[3]-r[1])/U,fc=c,alpha=a,ec='none',zorder=z))
for n,dv in devs.items():
    ax.text(dv.cx/U,dv.cy/U,n[1:],ha='center',va='center',fontsize=7,color='k',zorder=9,bbox=dict(fc='w',ec='none',alpha=.7,pad=.5))
ax.set_aspect('equal'); ax.autoscale_view(); ax.set_xlim(-24,24); ax.set_ylim(-8,31)
ax.set_xlabel('x [$\\mu$m]'); ax.set_ylabel('y [$\\mu$m]')
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([0],[0],c='#9a9a9a',lw=6,label='met1'),Line2D([0],[0],c='#1f3a6e',lw=6,alpha=.6,label='met2'),Line2D([0],[0],c='#d98a00',lw=6,alpha=.7,label='met3'),Line2D([0],[0],c='#fff3d6',lw=6,label='nwell')],fontsize=7,loc='lower right',ncol=2)
plt.tight_layout(); plt.savefig(os.path.join(here,'..','report','fig','layout.pdf')); print('ok')
