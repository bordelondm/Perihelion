import json, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, math
T=json.load(open('tuned.json')); n=len(T); cols=6; rows=math.ceil(n/cols)
fig,axs=plt.subplots(rows,cols,figsize=(cols*3,rows*4.6))
for ax,o in zip(axs.flat,T):
  s=o['spec']; ax.set_xlim(0,900); ax.set_ylim(1400,0); ax.set_aspect('equal'); ax.set_facecolor('#0b1020'); ax.set_xticks([]); ax.set_yticks([])
  for b in s['bodies']:
    if b['t']=='moon':
      ax.add_patch(plt.Circle((b['cx'],b['cy']),b['R'],fill=False,color='#555',ls='--'))
      ax.add_patch(plt.Circle((b['cx']+b['R']*math.cos(b['ph']),b['cy']+b['R']*math.sin(b['ph'])),b['r'],color='#fc6'))
    elif b['t']=='worm':
      ax.add_patch(plt.Circle((b['x'],b['y']),b['r'],color='#a6f')); ax.add_patch(plt.Circle((b['x2'],b['y2']),b['r'],color='#6fd'))
    elif b['t']=='nebula':
      ax.add_patch(plt.Circle((b['x'],b['y']),b['r'],color='#3a8',alpha=.3))
    else:
      ax.add_patch(plt.Circle((b['x'],b['y']),b['r'],color={'planet':'#58f','repel':'#fff','hole':'#f60','rock':'#998','pulsar':'#9ff'}[b['t']]))
  for w in s['sol']['wells']: ax.add_patch(plt.Circle(w,14,color='#c6f'))
  p=o['path']; seg=[p[0]]
  for a,b2 in zip(p,p[1:]):
    if abs(a[0]-b2[0])+abs(a[1]-b2[1])>80: ax.plot([q[0] for q in seg],[q[1] for q in seg],color='#9cf',lw=1); seg=[]
    seg.append(b2)
  ax.plot([q[0] for q in seg],[q[1] for q in seg],color='#9cf',lw=1)
  for m in o['motes']: ax.plot(m['x'],m['y'],'o',color='#ff6',ms=5)
  ax.plot(o['portal']['x'],o['portal']['y'],'o',color='#6f9',ms=10,mfc='none',mew=2)
  ax.plot(*s['start'],'*',color='w'); ax.set_title(s['name']+(' (seq)' if s.get('seq') else ''),fontsize=9)
for ax in list(axs.flat)[n:]: ax.axis('off')
plt.tight_layout(); plt.savefig('levels.png',dpi=70)
