import pandas as pd, numpy as np, json
from scipy import stats
CL='/home/claude/zippto/data_clean'; RAW='/home/claude/data'
d=pd.read_csv(f'{CL}/orders_econ.csv',parse_dates=['created_ist','date'])
cu=pd.read_csv(f'{RAW}/customers.csv'); ex=pd.read_csv(f'{RAW}/experiment_assignment.csv')
c=cu.merge(ex,on='customer_id'); c['free']=(c.experiment_group=='free_delivery').astype(int)
n=d[d.is_night]
g=n.groupby('customer_id').agg(night_orders=('order_id','size'),night_gmv=('net_gmv','sum'),night_cm=('cm','sum'),night_rev=('net_revenue','sum'))
c=c.merge(g,on='customer_id',how='left').fillna({'night_orders':0,'night_gmv':0,'night_cm':0,'night_rev':0}); c['conv']=(c.night_orders>0).astype(int)
dy=d[~d.is_night&d.post].groupby('customer_id').agg(day_orders=('order_id','size'),day_cm=('cm','sum'))
c=c.merge(dy,on='customer_id',how='left').fillna({'day_orders':0,'day_cm':0})
pre=d[~d.post].groupby('customer_id').size().rename('pre_orders'); c=c.merge(pre,on='customer_id',how='left').fillna({'pre_orders':0})
res=[]
def diff(name,x1,x0,kind='mean'):
    m1,m0=x1.mean(),x0.mean(); se=np.sqrt(x1.var(ddof=1)/len(x1)+x0.var(ddof=1)/len(x0)); dlt=m1-m0
    t,p=stats.ttest_ind(x1,x0,equal_var=False)
    res.append(dict(metric=name,control=m0,free_delivery=m1,diff=dlt,ci_lo=dlt-1.96*se,ci_hi=dlt+1.96*se,rel_pct=100*dlt/m0 if m0 else np.nan,p_value=p))
f,k=c[c.free==1],c[c.free==0]
diff('Night conversion (share of customers with >=1 night order)',f.conv,k.conv)
diff('Night orders per customer (frequency)',f.night_orders,k.night_orders)
a1,a0=c[(c.free==1)&(c.conv==1)],c[(c.free==0)&(c.conv==1)]
diff('Night orders per converting customer',a1.night_orders,a0.night_orders)
n1,n0=n[n.experiment_group=='free_delivery'],n[n.experiment_group=='control']
diff('Night AOV (net GMV per order, INR) [order-level]',n1.net_gmv,n0.net_gmv)
diff('Night CM per order (INR) [order-level]',n1.cm,n0.cm)
diff('Night CM per assigned customer (INR)',f.night_cm,k.night_cm)
diff('Night GMV per assigned customer (INR)',f.night_gmv,k.night_gmv)
diff('Daytime orders per customer (post period)',f.day_orders,k.day_orders)
diff('Daytime CM per customer (post)',f.day_cm,k.day_cm)
c['tot_cm']=c.night_cm+c.day_cm
diff('Total CM per customer (night+day, post)',c[c.free==1].tot_cm,c[c.free==0].tot_cm)
R=pd.DataFrame(res); R.to_csv(f'{CL}/exp_results.csv',index=False); pd.set_option('display.width',250); print(R.round(4).to_string())
# conversion z-test
p1,p0=f.conv.mean(),k.conv.mean(); pp=c.conv.mean(); z=(p1-p0)/np.sqrt(pp*(1-pp)*(1/len(f)+1/len(k))); print('conv z',z,2*(1-stats.norm.cdf(abs(z))))
# randomisation
bal=[]
bal.append(('SRM chi-sq (50/50)',stats.chisquare([len(f),len(k)]).pvalue,f'{len(f)} vs {len(k)}'))
bal.append(('City split chi-sq',stats.chi2_contingency(pd.crosstab(c.city,c.free))[1],''))
bal.append(('Pre-launch orders/customer t-test',stats.ttest_ind(f.pre_orders,k.pre_orders,equal_var=False).pvalue,f'{f.pre_orders.mean():.3f} vs {k.pre_orders.mean():.3f}'))
c['sd']=(pd.to_datetime(c.signup_date)-pd.Timestamp('2025-06-30')).dt.days
bal.append(('Signup date t-test',stats.ttest_ind(c[c.free==1].sd,c[c.free==0].sd).pvalue,f'{c[c.free==1].sd.mean():.1f} vs {c[c.free==0].sd.mean():.1f} days since 2025-06-30'))
bal.append(('Pre-launch order-count distribution KS',stats.ks_2samp(f.pre_orders,k.pre_orders).pvalue,''))
pd.DataFrame(bal,columns=['check','p_value','detail']).to_csv(f'{CL}/exp_balance.csv',index=False); print(pd.DataFrame(bal))
# novelty: weekly
wk=n.merge(c[['customer_id']],on='customer_id')
rows=[]
for w in range(9,17):
    nw=n[n.week==w]; t=nw.groupby('customer_id').size()
    cc=c.set_index('customer_id'); cc['o']=t; cc['o']=cc.o.fillna(0)
    a=cc[cc.free==1]; b=cc[cc.free==0]
    cm=nw.groupby('experiment_group').cm.mean()
    se=np.sqrt(((a.o>0).mean()*(1-(a.o>0).mean()))/len(a)+((b.o>0).mean()*(1-(b.o>0).mean()))/len(b))
    rows.append(dict(week=w,conv_free=(a.o>0).mean(),conv_ctrl=(b.o>0).mean(),conv_diff=(a.o>0).mean()-(b.o>0).mean(),conv_se=se,freq_free=a.o.mean(),freq_ctrl=b.o.mean(),freq_lift_pct=100*(a.o.mean()/b.o.mean()-1),cm_free=cm.get('free_delivery'),cm_ctrl=cm.get('control')))
W=pd.DataFrame(rows); W.to_csv(f'{CL}/exp_weekly.csv',index=False); print(W.round(4).to_string())
sl=stats.linregress(W.week,W.freq_lift_pct); print('trend freq lift %/wk',sl.slope,sl.pvalue)
sl=stats.linregress(W.week,W.conv_diff); print('trend conv diff /wk',sl.slope,sl.pvalue)
c.to_csv(f'{CL}/customers_exp.csv',index=False)
