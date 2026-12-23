import pandas as pd, numpy as np, json
CL='/home/claude/zippto/data_clean'; RAW='/home/claude/data'
pd.set_option('display.width',250); pd.set_option('display.max_columns',40)
d=pd.read_csv(f'{CL}/orders_econ.csv',parse_dates=['created_ist','date'])
cs=json.load(open(f'{RAW}/cost_sheet.json'))
n=d[d.is_night]; day=d[~d.is_night]
# --- headline P&L night
tot=dict(orders=len(n),gmv=n.net_gmv.sum(),net_rev=n.net_revenue.sum(),rider=n.rider_cost.sum(),pack=n.packaging.sum(),store=n.store_cost.sum(),cm=n.cm.sum())
print('NIGHT P&L',{k:round(v) for k,v in tot.items()})
print('CM before store cost / order', (n.cm+n.store_cost).mean())
# by band x city
b=d[d.post].groupby(['band','city']).agg(orders=('order_id','size'),gmv=('net_gmv','sum'),aov=('net_gmv','mean'),net_rev=('net_revenue','mean'),rider=('rider_cost','mean'),pack=('packaging','mean'),store=('store_cost','mean'),cm=('cm','mean')).round(1)
b.to_csv(f'{CL}/m2_band_city.csv'); print(b.loc['Night (00-04)'])
# --- breakeven orders per store-night
sn=n.groupby(['store_id','date']).size()
contrib=(n.cm+n.store_cost).mean(); print('avg orders/store-night',sn.mean(),'breakeven',2300/contrib)
print('by city contrib pre-store', (n.assign(c=n.cm+n.store_cost).groupby('city').c.mean()).round(1).to_dict(), n.groupby('city').apply(lambda x:x.groupby(['store_id','date']).size().mean()).round(1).to_dict())
for g in ['control','free_delivery']:
    x=n[n.experiment_group==g]; c=(x.cm+x.store_cost).mean(); s=x.groupby(['store_id','date']).size().mean(); print(g,'pre-store CM',round(c,1),'orders/store-night',round(s,1),'breakeven',round(2300/c,1) if c>0 else 'never')
# --- sensitivities for night CM/order
base=n.cm.mean()
sens={'Base case':base,
 'Refund = full goods loss (100% of refunded GMV, not just 22% margin)': base-(n.refund_amt*(1-cs['gross_margin_on_goods'])).mean(),
 'Ignore refunds entirely':(n.cm+cs['gross_margin_on_goods']*n.refund_amt).mean(),
 'No store cost (marginal view)':(n.cm+n.store_cost).mean(),
 'Ignore discounts (promo funded by brand)':(n.cm+cs['gross_margin_on_goods']*n.discount).mean(),
 'Fee 25 for everyone (counterfactual: no free group)':(n.cm - n.delivery_fee + 25).mean()}
sens=pd.Series(sens).round(2); print(sens); sens.to_csv(f'{CL}/m2_sensitivity.csv')
# --- night vs day KPIs
def kpi(x):
    return pd.Series(dict(orders=len(x),aov=x.net_gmv.mean(),cm=x.cm.mean(),ontime=(x.delivered_minutes<=x.promised_minutes).mean(),refund_rate=x.is_refunded.mean(),promo_share=x.promo_code.notna().mean()))
print(d[d.post].groupby('is_night').apply(kpi).round(3))
# cancellations incl cancelled
allo=pd.read_csv(f'{CL}/orders_clean.csv'); print(allo[allo.post].groupby('is_night').is_cancelled.mean())
# --- bonus: night users vs day ordering (observational + experiment cut)
c=pd.read_csv(f'{CL}/customers_exp.csv'); 
c['night_user']=c.night_orders>0
print(c.groupby('night_user').agg(n=('customer_id','size'),pre=('pre_orders','mean'),day_post=('day_orders','mean')).round(3))
# diff-in-diff style: day orders post vs pre per week, night users vs not
pre_weeks=8; post_weeks=8
c['day_pre_pw']=c.pre_orders/pre_weeks; c['day_post_pw']=c.day_orders/post_weeks
print(c.groupby('night_user')[['day_pre_pw','day_post_pw']].mean().assign(chg=lambda x:x.day_post_pw/x.day_pre_pw-1).round(4))
# among control only (no fee treatment): night users change
print(c[c.free==0].groupby('night_user')[['day_pre_pw','day_post_pw']].mean().assign(chg=lambda x:x.day_post_pw/x.day_pre_pw-1).round(4))
# first-night adoption by customer day-ordering propensity
c['pre_q']=pd.qcut(c.pre_orders.rank(method='first'),4,labels=['Q1 low','Q2','Q3','Q4 high'])
print(c.groupby('pre_q').agg(conv=('conv','mean'),freq=('night_orders','mean')).round(3))
# --- repeat rate among night customers
rep=c[c.night_orders>0]; print('night repeat (>=2 night orders)',(rep.night_orders>=2).mean())
print(rep.groupby('experiment_group').night_orders.apply(lambda s:(s>=2).mean()))
# --- forecast
dd=n.groupby('date').size().rename('orders').asfreq('D',fill_value=0)
print(dd.describe(), dd.tail(8).values)
dd.to_csv(f'{CL}/night_daily.csv')
