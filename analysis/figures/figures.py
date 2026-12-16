"""Run in this folder with Python 3, Matplotlib and the two included CSV tables."""
from pathlib import Path
import csv
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
H=Path(__file__).resolve().parent
def rows(p):
    with (H/p).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
mpl.rcParams.update({"font.size":10,"font.family":"DejaVu Sans","pdf.fonttype":42,
    "axes.spines.top":False,"axes.spines.right":False,"axes.spines.bottom":False,
    "axes.spines.left":False,"text.color":"#172936","axes.labelcolor":"#172936",
    "xtick.color":"#30465C","ytick.color":"#172936"})
blue="#105B83";orange="#BA470B";grid="#dce3e8"
def save(fig,n):
    fig.savefig(H/("Fig%d.pdf"%n),metadata={"Creator":"Matplotlib","CreationDate":None},bbox_inches="tight",pad_inches=.035)
    plt.close(fig)
def label(d,m):
    return {"ledgers":"Ledger","finance":"Finance","challenge":"Challenge"}[d]+"  /  "+("Qwen" if m=="qwen8" else "Llama")
def axes(a,places,labs):
    a.set_yticks(places,labs)
    a.set_xlim(-2,102);a.set_xticks([0,25,50,75,100])
    a.tick_params(axis="both",length=0,pad=5)
    a.set_axisbelow(True);a.grid(axis="x",lw=.65,c=grid)
def figure_one():
    lookup={("challenge" if r['sample']=='challenge' else r['task'],r['model'],r['protocol']):r for r in rows('delivery.csv') if r['seed']=='all'}
    pairs=[(d,m) for d in ('ledgers','finance','challenge') for m in ('qwen8','llama8')]
    y=[6,5,3.65,2.65,1.3,.3]
    f,axs=plt.subplots(1,2,figsize=(8.55,3.45),gridspec_kw={'wspace':.16})
    for i,(h,metric) in enumerate([("Decision correct (%)","label_pct"),("All fields correct (%)","exact_pct")]):
        a=axs[i];axes(a,y,[label(*p) if not i else '' for p in pairs]);a.set_ylim(-.2,6.56)
        a.set_title(h,loc='left',weight='bold',fontsize=10.5)
        for pos,p in zip(y,pairs):
            b,e=[float(lookup[*p,x][metric]) for x in ('F3','F1')]
            a.plot([b,e],[pos,pos],lw=2.2,color='#8a9caa')
            a.plot(b,pos,'o',markeredgecolor=blue,ms=8,markeredgewidth=1.75,markerfacecolor='white',clip_on=False)
            a.plot(e,pos,'D',markeredgecolor='white',ms=5.6,markeredgewidth=.4,markerfacecolor=orange,clip_on=False)
        for h in [4.32,1.97]:a.axhline(h,color=grid,lw=.7)
    f.legend(handles=[Line2D([],[],marker='o',ls='',markeredgecolor=blue,ms=8,markeredgewidth=1.75,markerfacecolor='white',label="Numbers first"),
        Line2D([],[],marker='D',ls='',markeredgecolor='white',ms=7,markerfacecolor=orange,label="Decision first")],
        ncol=2,loc="lower center",bbox_to_anchor=(.5,-.145),frameon=False)
    save(f,1)
def figure_two():
    lookup={(r['task'],r['model'],r['condition']):r for r in rows('prefix.csv')}
    ys=[];labs=[];colors=["#155F78","#C45314","#DCE4EA"]
    f,a=plt.subplots(figsize=(8.45,3.68))
    for i,(task,model) in enumerate((d,m) for d in ('ledgers','finance') for m in ('qwen8','llama8')):
        for j,state in enumerate(['CONTROL','SPACE']):
            r=lookup[task,model,state];y=8.5-2.38*i-j*.89;ys.append(y)
            labs.append((label(task,model)+'     Digit' if j==0 else 'Space'))
            n=int(r['n']);start=0
            for field,c in zip(('exact','wrong_pass','referred'),colors):
                v=int(r[field]);w=100*v/n
                a.barh(y,w,left=start,height=.70,color=c,zorder=2)
                if v:a.text(start+w/2,y,str(v),ha='center',va='center',fontsize=9.4,
                    color='white' if c!=colors[-1] else '#142437',weight='bold')
                start+=w
            assert abs(start-100)<1e-6
    axes(a,ys,labs);a.set_ylim(-.13,9.05);a.set_xlim(0,100)
    a.set_xlabel("Share of requests (%)")
    a.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(colors,['Correct','Wrong but accepted','Referred'])],loc='lower center',bbox_to_anchor=(.5,.995),ncol=3,frameon=False,columnspacing=1.3,handlelength=1.1)
    save(f,2)
if __name__=="__main__":figure_one();figure_two()
