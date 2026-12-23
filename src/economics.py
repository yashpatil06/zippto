"""Contribution-margin build-up per delivered order. Reads cleaned orders, writes orders_econ.csv."""
import pandas as pd, numpy as np, json
RAW='/home/claude/data'; CL='/home/claude/zippto/data_clean'
cs=json.load(open(f'{RAW}/cost_sheet.json')); rider=pd.read_csv(f'{RAW}/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
o=pd.read_csv(f'{CL}/orders_clean.csv',parse_dates=['created_ist','date'])
d=o[~o.is_cancelled].copy()
d['net_gmv']=d.gmv-d.refund_amt                    # refunds netted
d['net_rev_goods']=cs['gross_margin_on_goods']*(d.net_gmv-d.discount)
d['net_revenue']=d.net_rev_goods+d.delivery_fee
d['rider_cost']=d.hour.map(rider)
d['packaging']=cs['packaging_cost_per_order']
# night store cost: 2300 per night-enabled store per night since launch, spread over that store-night's orders
LAUNCH=pd.Timestamp('2026-09-28'); LAST=d.date.max()
nights=pd.date_range(LAUNCH,LAST)
st=pd.read_csv(f'{RAW}/stores.csv'); ns=st[st.night_enabled]
grid=pd.MultiIndex.from_product([ns.store_id,nights],names=['store_id','date']).to_frame(index=False)
cnt=d[d.is_night].groupby(['store_id','date']).size().rename('n').reset_index()
grid=grid.merge(cnt,how='left').fillna({'n':0})
grid['cost']=cs['night_store_cost_per_store_per_night_inr']
d=d.merge(grid[['store_id','date','n']].rename(columns={'n':'sn_orders'}),how='left',on=['store_id','date'])
d['store_cost']=np.where(d.is_night,cs['night_store_cost_per_store_per_night_inr']/d.sn_orders,0.0)
d['cm']=d.net_revenue-d.rider_cost-d.packaging-d.store_cost
d.to_csv(f'{CL}/orders_econ.csv',index=False)
tot_fixed=grid.cost.sum(); alloc=d.store_cost.sum()
print('store-nights',len(grid),'zero-order store-nights',(grid.n==0).sum(),'total fixed',tot_fixed,'allocated',round(alloc),'unallocated',round(tot_fixed-alloc),'nights',len(nights),LAST)
grid.to_csv(f'{CL}/store_nights.csv',index=False)
