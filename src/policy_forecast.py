import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
CL='/home/claude/zippto/data_clean'
pd.set_option('display.width',250)
d=pd.read_csv(f'{CL}/orders_econ.csv',parse_dates=['created_ist','date']); n=d[d.is_night]
c=pd.read_csv(f'{CL}/customers_exp.csv')
# city x group
t=n.groupby(['city','experiment_group']).agg(orders=('order_id','size'),cm=('cm','mean'),pre_store=('cm',lambda s:0)).drop(columns='pre_store')
t['cm_pre_store']=n.assign(x=n.cm+n.store_cost).groupby(['city','experiment_group']).x.mean()
print(t.round(1))
# steady-state policy scenarios per city, per night (use last 4 weeks, weeks 13-16)
L=n[n.week>=13]; nights=L.date.nunique(); cust=c.groupby(['city','experiment_group']).size().unstack()
rows=[]
for city in ['Bengaluru','Mumbai','Gurugram','Hyderabad']:
    ctrl=L[(L.city==city)&(L.experiment_group=='control')]
    opos=len(ctrl)/nights/cust.loc[city,'control']      # orders per customer per night, control-rate
    orders_all=opos*cust.loc[city].sum()                 # per night if everyone on 25 fee
    pre=(ctrl.cm+ctrl.store_cost).mean()
    free=L[(L.city==city)&(L.experiment_group=='free_delivery')]
    free_orders=len(free)/nights/cust.loc[city,'free_delivery']*cust.loc[city].sum()
    free_pre=(free.cm+free.store_cost).mean()
    for stores in [4,2,1]:
        rows.append(dict(city=city,stores=stores,orders_per_night_fee25=orders_all,cm_per_night_fee25=orders_all*pre-2300*stores,
                         orders_per_night_free=free_orders,cm_per_night_free=free_orders*free_pre-2300*stores))
P=pd.DataFrame(rows); print(P.round(0).to_string()); P.to_csv(f'{CL}/policy_scenarios.csv',index=False)
print(P[P.stores==4][['cm_per_night_fee25','cm_per_night_free']].sum(), P[P.stores==2][['cm_per_night_fee25']].sum())
# forecast: daily night orders, dow + level; backtest on last 28d
from statsmodels.tsa.holtwinters import ExponentialSmoothing
dd=pd.read_csv(f'{CL}/night_daily.csv',index_col=0,parse_dates=True).orders.asfreq('D')
def fc(train,h):
    m=ExponentialSmoothing(train,trend=None,seasonal='add',seasonal_periods=7,initialization_method='estimated').fit()
    return m.forecast(h)
tr,te=dd[:-28],dd[-28:]
f=fc(tr,28); naive=pd.Series(tr[-7:].values.tolist()*4,index=te.index)
mape=lambda a,b:(abs(a-b)/a).mean()*100
print('backtest MAPE ETS',mape(te,f),'seasonal-naive',mape(te,naive),'weekly total err ETS',(f.sum()-te.sum())/te.sum()*100)
m=ExponentialSmoothing(dd,trend=None,seasonal='add',seasonal_periods=7,initialization_method='estimated').fit()
F=m.forecast(28); resid=(dd-m.fittedvalues).std()
out=pd.DataFrame({'date':F.index,'forecast':F.values,'lo80':F.values-1.28*resid*np.sqrt(1+np.arange(28)*0.02),'hi80':F.values+1.28*resid*np.sqrt(1+np.arange(28)*0.02)})
out.to_csv(f'{CL}/night_forecast.csv',index=False)
w=out.groupby(((out.date-out.date.min()).dt.days//7)+1).agg(forecast=('forecast','sum'),lo=('lo80','sum'),hi=('hi80','sum')); print(w.round(0)); print(dd.groupby((dd.index-dd.index.min()).days//7).sum().values)
