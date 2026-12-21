"""Readable training diagnostics. All curves come from the recorded CSV files."""
from pathlib import Path
import csv,math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from statistics import mean
root=Path(__file__).resolve().parent
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
zh=FontProperties(fname=font) if Path(font).is_file() else FontProperties(family='Noto Sans CJK SC')
palette={'ctm':'#086999','ctm12':'#71849a','cmm':'#ae4929','gru':'#08755b','transformer':'#7742af'}
names={'ctm':'CTM 64','ctm12':'CTM 12','cmm':'CMM','gru':'GRU','transformer':'Transformer'}
fig,axes=plt.subplots(2,2,figsize=(13.4,9.1))
fig.subplots_adjust(left=.077,right=.965,top=.775,bottom=.118,wspace=.18,hspace=.385)
fig.patch.set_facecolor('#f9fafc')
fig.text(.055,.934,'Genesis   /   S18',size=15,color='#086999',weight='bold')
fig.text(.055,.881,'训练量增加后，模型学到了什么？',fontproperties=zh,fontsize=23,color='#152739')
handles=[]
for key,color in palette.items():
    rows=list(csv.DictReader((root/'runs'/f'{key}.csv').open()))
    val=[r for r in rows if r['bpc'] and int(r['step'])>0]
    tr=[float(r['loss'])/math.log(2) for r in rows[1:]]
    xs=[int(r['step']) for r in val]
    vals=[[mean(tr[i:i+100]) for i in range(0,len(tr),100)],
          [float(r['bpc']) for r in val],
          [100*int(r['han_correct'])/int(r['han']) for r in val],
          [100*int(r['comma'])/int(r['known']) for r in val]]
    style='--' if key=='ctm12' else '-'
    handles.append(Line2D([],[],color=color,lw=2.5,ls=style,label=names[key]))
    for i,(ax,values) in enumerate(zip(axes.flat,vals)):
        ax.plot([min(len(tr),100*(j+1)) for j in range(len(values))] if not i else xs,values,
                color=color,lw=1.85,ls=style,marker='o' if i else None,ms=3.7)
for i,(ax,title) in enumerate(zip(axes.flat,['训练损失 · 每 100 次更新平均，位 / 字符','验证损失 · 位 / 已知字符','验证集汉字命中率','验证集中首选逗号的比例'])):
    ax.set_title(title,fontproperties=zh,fontsize=13,pad=11,loc='left',color='#142d40')
    ax.set_xticks(range(0,5001,1000))
    ax.set_xlim(-40,5060)
    ax.grid(axis='y',color='#dde6ee',lw=.8)
    for edge in ax.spines.values():
        edge.set_visible(False)
    ax.tick_params(axis='both',length=0,pad=6,labelsize=10,colors='#425969')
    if i>=2:
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_: f'{x:g}%'))
fig.legend(handles=handles,ncol=5,loc='upper left',bbox_to_anchor=(.045,.87),frameon=False,fontsize=11)
fig.text(.055,.037,'横轴为参数更新次数。主实验使用种子 42，验证集取自《儒林外史》。训练损失含未知字符，验证损失排除未知字符。',fontproperties=zh,fontsize=11,color='#425969')
fig.savefig(root/'learning.png',dpi=144)
