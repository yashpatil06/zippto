"""Zippto Night Owl - data cleaning pipeline. Every step logs rows before/after to dq_log.csv."""
import pandas as pd, numpy as np, json, sys
RAW = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/data'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/home/claude/zippto/data_clean'
log = []
def step(issue, rows_affected, fix, before, after, note=''):
    log.append(dict(issue=issue, rows_affected=int(rows_affected), fix=fix, rows_before=int(before), rows_after=int(after), note=note))

o = pd.read_csv(f'{RAW}/orders.csv', dtype={'promo_code': str})
n0 = len(o)
step('Raw load', 0, 'none', n0, n0)

# 1. city spellings (incl. trailing whitespace + case + aliases)
raw_city = o.city.copy()
key = o.city.str.strip().str.lower()
cmap = {'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai',
        'gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
o['city'] = key.map(cmap)
assert o.city.notna().all()
canon = {'Bengaluru','Mumbai','Gurugram','Hyderabad'}
affected = (~raw_city.isin(canon)).sum()
step('City spelled 13 ways (Bombay, BLR, Bangalore, Gurgaon, Hyd, lowercase, trailing spaces)', affected,
     'strip + lowercase + alias map to 4 canonical cities', n0, n0,
     f'distinct values 13 -> {o.city.nunique()}')

# 2. timestamps: legacy_pos is UTC ('...Z'), app is IST (naive)
ts = pd.to_datetime(o.created_at.str.replace('T',' ').str.replace('Z','', regex=False))
is_utc = o.created_at.str.endswith('Z')
assert (is_utc == (o.source_system=='legacy_pos')).all()
o['created_ist'] = ts.where(~is_utc, ts + pd.Timedelta(hours=5, minutes=30))
shift_band = ((ts.dt.hour < 4) != (o.created_ist.dt.hour < 4)) & is_utc
shift_date = (ts.dt.date != o.created_ist.dt.date) & is_utc
step('Mixed time zones: legacy_pos stamped UTC (Z), app stamped IST', is_utc.sum(),
     'legacy_pos +5:30 -> IST; all analysis in IST', n0, n0,
     f'{shift_band.sum()} legacy rows change night(00-04)/day band, {shift_date.sum()} change calendar date')

# 3. test orders
t = o.is_test | o.customer_id.str.startswith('C_TEST') | o.order_id.str.startswith('T')
before = len(o); o = o[~t].copy()
step('Test/QA orders (customer C_TEST_QA, T-ids, GMV=1)', t.sum(), 'drop', before, len(o))

# 4. duplicates: same order_id logged in both systems (identical after TZ fix)
before = len(o)
fullcols = ['order_id','customer_id','store_id','rider_id','city','created_ist','status','gmv','discount','delivery_fee','promo_code','promised_minutes','delivered_minutes']
dup_ids = o.order_id[o.order_id.duplicated(keep=False)]
same = o[o.order_id.isin(dup_ids)].groupby('order_id')[fullcols[2:]].nunique(dropna=False).max().max()
o = o.sort_values(['order_id','source_system']).drop_duplicates('order_id', keep='first')  # 'app' sorts before 'legacy_pos'
step('Duplicate order_id (double-logged; identical after UTC->IST fix)', before-len(o), 'keep 1 row per order_id (prefer app)', before, len(o),
     f'{dup_ids.nunique()} ids duplicated; max distinct values per column within a dup group = {same}')

# 5. refunds as negative rows
ref = o[o.order_id.str.endswith('-R')].copy()
ref['base_id'] = ref.order_id.str[:-2]
before = len(o); o = o[~o.order_id.str.endswith('-R')].copy()
refagg = ref.groupby('base_id').gmv.sum().rename('refund_amt').mul(-1)
o = o.merge(refagg, left_on='order_id', right_index=True, how='left')
o['refund_amt'] = o.refund_amt.fillna(0.0)
o['is_refunded'] = o.refund_amt > 0
orphans = (~ref.base_id.isin(o.order_id)).sum()
step('Refunds stored as separate negative-GMV rows ("-R" ids, +6h timestamp)', len(ref),
     'fold into parent order as refund_amt/is_refunded; not counted as orders; hour/date of parent used', before, len(o),
     f'orphan refunds (no parent): {orphans}; refund rows are partial (mean {refagg.mean():.0f} vs parent GMV)')

# 6. cancelled
before = len(o); canc = o.status=='CANCELLED'
o['is_cancelled'] = canc
step('CANCELLED orders (no delivery time)', canc.sum(), 'kept in file with flag; excluded from orders/GMV/margin; cancel rate reported separately', before, before)

# 7. features
o['hour'] = o.created_ist.dt.hour
o['date'] = o.created_ist.dt.normalize()
o['band'] = pd.cut(o.hour, [-1,3,6,11,17,21,23], labels=['00-04 Night','04-07 Early','07-12 Morning','12-18 Afternoon','18-22 Evening','22-24 Late'], right=True)
# bands: define explicit
def band(h):
    if h<4: return 'Night (00-04)'
    if h<7: return 'Early (04-07)'
    if h<12: return 'Morning (07-12)'
    if h<18: return 'Afternoon (12-18)'
    if h<22: return 'Evening (18-22)'
    return 'Late (22-24)'
o['band'] = o.hour.map(band)
o['is_night'] = o.hour<4
launch = pd.Timestamp('2026-09-28')
o['week'] = ((o.date - pd.Timestamp('2026-08-03')).dt.days//7)+1   # week 1 = 3 Aug
o['post'] = o.date>=launch

# 8. join dims
st = pd.read_csv(f'{RAW}/stores.csv'); ex = pd.read_csv(f'{RAW}/experiment_assignment.csv'); cu = pd.read_csv(f'{RAW}/customers.csv')
o = o.merge(st[['store_id','night_enabled']], on='store_id', how='left').merge(ex[['customer_id','experiment_group']], on='customer_id', how='left')
o = o.merge(cu.rename(columns={'city':'cust_city'})[['customer_id','cust_city','signup_date']], on='customer_id', how='left')
assert o.experiment_group.notna().all()

cols = ['order_id','customer_id','store_id','rider_id','city','source_system','created_ist','date','week','hour','band','is_night','post','status','is_cancelled','is_refunded','refund_amt','gmv','discount','delivery_fee','promo_code','promised_minutes','delivered_minutes','night_enabled','experiment_group','cust_city','signup_date']
o[cols].to_csv(f'{OUT}/orders_clean.csv', index=False)
pd.DataFrame(log).to_csv(f'{OUT}/dq_log.csv', index=False)
print(pd.DataFrame(log).to_string())
print(o.shape)
