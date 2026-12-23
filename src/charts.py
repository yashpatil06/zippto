import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
CL='data_clean'; plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False})
d=pd.read_csv(f'{CL}/orders_econ.csv'); n=d[d.is_night]; day=d[(~d.is_night)&d.post]
# 1 waterfall night vs day
def wf(x): return [x.net_revenue.mean(),-x.rider_cost.mean(),-x.packaging.mean(),-x.store_cost.mean()]
fig,ax=plt.subplots(1,2,figsize=(8,3))
for a,(t,x) in zip(ax,[('Night (00-04)',n),('Daytime (07-22)',day[day.hour.between(7,21)])]):
    v=wf(x); labs=['Net revenue','Rider','Packaging','Store cost','Margin']; cum=0; 
    for i,val in enumerate(v):
        a.bar(i,val,bottom=cum if i else 0,color='#2a9d8f' if val>0 else '#e76f51'); cum+=val
    a.bar(4,cum,color='#264653'); a.set_xticks(range(5)); a.set_xticklabels(labs,rotation=30,ha='right'); a.set_title(f'{t}: ₹{cum:.1f}/order'); a.axhline(0,color='k',lw=.6); a.set_ylim(-45,150)
ax[0].set_ylabel('₹ per order'); plt.tight_layout(); plt.savefig('charts/waterfall.png',dpi=160); plt.close()
# 2 novelty
W=pd.read_csv(f'{CL}/exp_weekly.csv')
fig,ax=plt.subplots(1,2,figsize=(8,3))
ax[0].plot(W.week,W.freq_lift_pct,'o-',color='#e76f51'); ax[0].axhline(0,color='k',lw=.6); ax[0].set_title('Free-delivery lift in night orders/customer (%)'); ax[0].set_xlabel('Week (9 = launch week)')
ax[1].errorbar(W.week,W.conv_diff*100,yerr=1.96*W.conv_se*100,fmt='o-',color='#264653',capsize=3); ax[1].axhline(0,color='k',lw=.6); ax[1].set_title('Conversion diff (pp) with 95% CI'); ax[1].set_xlabel('Week')
plt.tight_layout(); plt.savefig('charts/novelty.png',dpi=160); plt.close()
# 3 margin by band
b=d[d.post].groupby('band').cm.mean().reindex(['Night (00-04)','Early (04-07)','Morning (07-12)','Afternoon (12-18)','Evening (18-22)','Late (22-24)'])
fig,ax=plt.subplots(figsize=(6,2.8)); ax.bar(range(6),b.values,color=['#e76f51']+['#2a9d8f']*5); ax.set_xticks(range(6)); ax.set_xticklabels([x.split(' ')[0]+'\n'+x.split(' ')[1] for x in b.index]); ax.set_ylabel('₹ margin / order'); ax.axhline(0,color='k',lw=.6); plt.tight_layout(); plt.savefig('charts/band.png',dpi=160); plt.close()
# 4 forecast
dd=pd.read_csv(f'{CL}/night_daily.csv',index_col=0,parse_dates=True).orders; F=pd.read_csv(f'{CL}/night_forecast.csv',parse_dates=['date'])
fig,ax=plt.subplots(figsize=(7,2.8)); ax.plot(dd.index,dd.values,color='#264653',lw=1,label='actual'); ax.plot(F.date,F.forecast,color='#e76f51',label='forecast'); ax.fill_between(F.date,F.lo80,F.hi80,color='#e76f51',alpha=.2,label='80% band'); ax.set_ylabel('night orders/day'); ax.legend(frameon=False); plt.tight_layout(); plt.savefig('charts/forecast.png',dpi=160); plt.close()
