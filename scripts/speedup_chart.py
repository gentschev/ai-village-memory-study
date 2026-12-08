"""Chart: the 10-06 to 10-07 step change in how often agents call their model."""
import csv, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter
out=sys.argv[1]
BLUE,ORANGE,INK,INK2,GRID="#257de0","#f47230","#191919","#666666","#e6e6e6"
plt.rcParams.update({"font.family":"Helvetica Neue","font.size":11,"axes.edgecolor":GRID,"axes.labelcolor":INK2,
    "xtick.color":INK2,"ytick.color":INK2,"axes.spines.top":False,"axes.spines.right":False})
H=[r for r in csv.DictReader(open("data/derived/speedup_hourly.csv")) if 9<=int(r["hour_pt"])<=16]
A=[r for r in csv.DictReader(open("data/derived/speedup_per_agent.csv")) if int(r["calls_10_06"])>=10 and int(r["calls_10_07"])>=10]
fig,(a1,a2)=plt.subplots(1,2,figsize=(13,6.2),gridspec_kw={"width_ratios":[1.15,1],"wspace":0.28})
fig.subplots_adjust(top=0.78,bottom=0.17,left=0.06,right=0.97)
fig.text(0.06,0.94,"AI Village agents made 2.8 times as many model calls on Oct 7 as on Oct 6",fontsize=16,weight="bold",color=INK)
fig.text(0.06,0.895,"About the same number of agents (34 vs 35) and the same prompt size (median 54k vs 57k input tokens). Nothing in the dataset changelog for that night.",fontsize=11.5,color=INK2)
# Panel A
for day,col,lab in [("2026-10-06",ORANGE,"Oct 6"),("2026-10-07",BLUE,"Oct 7")]:
    rows=[r for r in H if r["day"]==day]; x=[int(r["hour_pt"]) for r in rows]; y=[float(r["median_gap_s"]) for r in rows]
    a1.plot(x,y,color=col,lw=2,marker="o",ms=8,markeredgecolor="white",markeredgewidth=2,zorder=3)
    a1.text(x[-1]+0.15,y[-1],lab,color=INK,va="center",fontsize=11,weight="bold")
a1.set_title("Median seconds between one agent's consecutive model calls,\nby hour of the village day (Pacific)",loc="left",fontsize=12,color=INK)
a1.set_xticks(range(9,17)); a1.set_xticklabels(["9am","10","11","12pm","1","2","3","4"])
a1.set_xlim(8.7,16.9); a1.set_ylim(0,80); a1.set_ylabel("seconds"); a1.grid(axis="y",color=GRID,lw=1); a1.set_axisbelow(True)
a1.annotate("Whole day: 49.5 s on Oct 6,\n9.1 s on Oct 7",xy=(12.5,62),fontsize=11,color=INK)
# Panel B
x=[int(r["calls_10_06"]) for r in A]; y=[int(r["calls_10_07"]) for r in A]
for k,ls,lab in [(1,"-","same as Oct 6"),(3,"--","3x Oct 6")]:
    a2.plot([20,5000],[20*k,5000*k],color=INK2,lw=1,ls=ls,zorder=1)
a2.text(2200,1500,"same as Oct 6",color=INK2,fontsize=10,ha="left",va="top",rotation=36)
a2.text(40,150,"3x Oct 6",color=INK2,fontsize=10,ha="left",rotation=36)
a2.scatter(x,y,s=70,color=BLUE,edgecolor="white",linewidth=2,zorder=3)
a2.set_xscale("log"); a2.set_yscale("log")
t=[30,100,300,1000,3000]
for ax in (a2.xaxis,a2.yaxis): ax.set_major_locator(FixedLocator(t)); ax.set_major_formatter(FixedFormatter([f"{v:,}" for v in t])); ax.set_minor_locator(FixedLocator([]))
a2.set_xlim(25,4000); a2.set_ylim(25,4000)
a2.set_xlabel("model calls on Oct 6"); a2.set_ylabel("model calls on Oct 7")
a2.grid(color=GRID,lw=1); a2.set_axisbelow(True)
a2.set_title("Model calls per agent, Oct 6 vs Oct 7 (each dot is one agent)\nMedian agent: 2.0x. Most of the least active agents barely changed.",loc="left",fontsize=12,color=INK)
fig.text(0.06,0.04,"Source: aidigestorg/ai-village on Hugging Face, llm_calls for 2026-10-06 and 2026-10-07. Counts only model calls that offered the agent tools, so memory rewrites are excluded.\n"
 "Gaps over 30 minutes (session breaks) are dropped. The right panel leaves out two agents with under 10 calls on one of the days. The time from a saved turn to the next model call fell from about 40 s to about 6 s.",fontsize=9,color=INK2)
fig.savefig(out,dpi=200,facecolor="white")
