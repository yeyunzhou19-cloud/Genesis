from compare import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
zh=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
palette={'ctm':'#1473ab','hybrid':'#b74327','gru':'#087857','weighted':'#7447a6','counts':'#586579'}
fig,ax=plt.subplots(2,2,figsize=(12,8.5))
fig.subplots_adjust(top=.79,bottom=.13,left=.083,right=.963,hspace=.46,wspace=.19)
fig.text(.062,.928,'Genesis    /    S19',fontsize=14,color='#1473ab',weight='bold')
fig.text(.06,.872,'完整训练一遍后，哪些预测改善了？',fontproperties=zh,fontsize=22)
labels=['CTM','CTM + CMM','GRU','加权 GRU','前缀计数']
fig.legend([Line2D([],[],color=c,lw=2,marker='o',ls='--' if k=='counts' else '-') for k,c in palette.items()],
           labels,ncol=5,frameon=False,loc='upper right',bbox_to_anchor=(.97,.881),prop=zh)
table=read('summary.csv')
for a,(doc,metric,title) in zip(ax.flat,[(0,'han','原两本书 · 汉字命中率 (%)'),(NEW,'han','新书 · 汉字命中率 (%)'),
                                      (0,'rare','原两本书 · 低频汉字命中率 (%)'),(NEW,'rare','新书 · 低频汉字命中率 (%)')]):
    for k,c in palette.items():
        if k=='counts':
            if metric=='rare':
                continue
            rows=[r for r in count_scores() if r['doc']==doc]
        else:
            rows=[r for r in table if r['kind']==k and r['mode']=='normal' and int(r['doc'])==doc]
        a.plot(STEPS,[float(r[metric]) for r in rows],color=c,lw=2,marker='o',ls='--' if k=='counts' else '-')
    a.set_title(title,fontproperties=zh,fontsize=13,loc='left',pad=10)
    a.set_xticks(STEPS,['5,000','12,500','25,156'])
    a.set_xlim(4200,26200)
    a.grid(axis='y',color='#e2e8eb')
    a.spines[:].set_visible(False)
    a.tick_params(length=0,pad=6,colors='#425467')
for row in ax:
    low=min(a.get_ylim()[0] for a in row)
    high=max(a.get_ylim()[1] for a in row)
    for a in row:
        a.set_ylim(low-.15,high+.15)
fig.text(.06,.04,'横轴为训练步数。低频组取训练词表中排名 501 至 1,999 的汉字。计数基线只统计整体汉字命中率。',fontproperties=zh,fontsize=11,color='#455468')
fig.savefig(ROOT/'learning.png',dpi=155)
