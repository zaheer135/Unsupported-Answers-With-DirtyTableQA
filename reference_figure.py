"""Render Figure 4 using clean/displayed reference-state counts."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

def draw(groups, destination):
 colors=['#216867','#a34b27','#e4b955','#65717f']
 display=['Supported decision','Unsupported number','Excess abstention','Format violation']
 fig,ax=plt.subplots(figsize=(6.7,2.68))
 fig.subplots_adjust(left=.224,right=.985,bottom=.33,top=.92)
 for y,(k,label) in enumerate([('preserved','Preserved'),('changed','Changed number'),('unanswerable','Indeterminate')]):
  r=groups['reference'][k];ns=[r['supported_correct']+r['faithful_error']+r['appropriate_abstention'],r['unsupported_answer'],r['unnecessary_abstention'],r['format_error']]
  total=sum(ns);left=0
  for i,n in enumerate(ns):
   w=100*n/total
   if n:
    ax.barh(y,w,left=left,color=colors[i],height=.58,edgecolor='none')
    if w>7:ax.text(left+w/2,y,str(n),va='center',ha='center',fontsize=9,color='#17212a' if i==2 else 'white',weight='semibold')
   left+=w
  ax.text(-1.5,y,label+'\n(n = '+str(total)+')',ha='right',va='center',fontsize=8.6,color='#202d37')
  if k=='changed':ax.annotate('1',xy=(.11,y-.28),xytext=(1.2,y-.55),fontsize=8,color=colors[0],ha='left',va='center',arrowprops={'arrowstyle':'-','color':colors[0],'linewidth':.8})
 ax.set_ylim(2.48,-.54);ax.set_xlim(0,100);ax.set_yticks([]);ax.set_xticks(np.arange(0,101,25),[str(x)+'%' for x in range(0,101,25)]);ax.tick_params(axis='x',labelsize=8.3,length=2,color='#87929c')
 for k in ['top','left','right']:ax.spines[k].set_visible(False)
 ax.spines['bottom'].set_color('#9aa7ab')
 fig.legend([Patch(facecolor=c) for c in colors],display,ncol=2,frameon=False,loc='lower center',fontsize=8.6,bbox_to_anchor=(.55,.005),columnspacing=2.2,handlelength=1.15)
 fig.savefig(destination,dpi=700,facecolor='white')
 plt.close(fig)
