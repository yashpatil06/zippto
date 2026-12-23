"""Zippto Night Owl dashboard. Run: streamlit run dashboard/app.py"""
import pandas as pd, numpy as np, streamlit as st, plotly.express as px
from pathlib import Path
import inspect
st.set_page_config(page_title='Zippto Night Owl', layout='wide')

@st.cache_data
def load():
    return pd.read_csv(Path(__file__).parent/'orders_dashboard.csv.gz', parse_dates=['date'])
d = load()

def _supports_stretch(fn):
    """True if this Streamlit version's `fn` accepts width='stretch' (newer releases)."""
    try:
        p = inspect.signature(fn).parameters.get('width')
        return p is not None and 'stretch' in str(p.annotation)
    except Exception:
        return False
_DF_STRETCH = _supports_stretch(st.dataframe)
_FIG_STRETCH = _supports_stretch(st.plotly_chart)
def show_df(df, **kw):
    if _DF_STRETCH: st.dataframe(df, width="stretch", **kw)
    else: st.dataframe(df, use_container_width=True, **kw)
def show_fig(fig, container=None):
    c = container or st
    if _FIG_STRETCH: c.plotly_chart(fig, width="stretch")
    else: c.plotly_chart(fig, use_container_width=True)

BANDS = ['Night (00-04)','Early (04-07)','Morning (07-12)','Afternoon (12-18)','Evening (18-22)','Late (22-24)']
st.title('Zippto Night Owl: are late-night orders making or losing money?')
with st.sidebar:
    st.header('Filters')
    cities = st.multiselect('City', sorted(d.city.unique()), default=sorted(d.city.unique()))
    bands = st.multiselect('Hour band', BANDS, default=BANDS)
    wk = st.slider('Week (1 = 3 Aug; launch = week 9)', int(d.week.min()), int(d.week.max()), (int(d.week.min()), int(d.week.max())))
    grp = st.multiselect('Experiment group', ['control','free_delivery'], default=['control','free_delivery'])
    st.caption('Experiment groups only differ for NIGHT orders after 28 Sep. Day orders carry the same fee in both groups.')
f = d[d.city.isin(cities) & d.band.isin(bands) & d.week.between(*wk) & d.experiment_group.isin(grp)]
if f.empty:
    st.warning('No orders match these filters.'); st.stop()
cust = f.groupby('customer_id').size()
k = st.columns(6)
k[0].metric('Orders', f'{len(f):,}')
k[1].metric('Net GMV (₹ M)', f'{f.net_gmv.sum()/1e6:.2f}')
k[2].metric('AOV (₹)', f'{f.net_gmv.mean():,.0f}')
k[3].metric('Margin / order (₹)', f'{f.cm.mean():,.1f}')
k[4].metric('Repeat rate', f'{(cust>=2).mean():.1%}', help='Share of ordering customers with ≥2 delivered orders inside the filtered window')
k[5].metric('On-time %', f'{f.on_time.mean():.1%}', help='delivered_minutes <= promised_minutes')
st.caption('Margin = 22% × (net GMV − discount) + delivery fee − rider − packaging − night store cost (₹2,300 per store-night spread over its orders). Refunds netted; cancelled/test/duplicate rows removed.')

t1, t2, t3, t4 = st.tabs(['Trend','Unit economics','Experiment','Drill-down'])
with t1:
    w = f.groupby('week_start').agg(orders=('order_id','size'), gmv=('net_gmv','sum'), aov=('net_gmv','mean'), cm=('cm','mean'), on_time=('on_time','mean')).reset_index()
    c1, c2 = st.columns(2)
    show_fig(px.bar(w, x='week_start', y='orders', title='Orders per week'), c1)
    show_fig(px.line(w, x='week_start', y='cm', markers=True, title='Margin per order (₹)'), c2)
    show_fig(px.line(w, x='week_start', y='gmv', markers=True, title='Net GMV (₹)'), c1)
    show_fig(px.line(w, x='week_start', y='on_time', markers=True, title='On-time %'), c2)
with t2:
    parts = ['net_revenue','rider_cost','packaging','store_cost','cm']
    b = f.groupby('band')[parts+['order_id']].agg({**{p:'mean' for p in parts}, 'order_id':'size'}).reindex([x for x in BANDS if x in f.band.unique()]).round(1)
    show_df(b.rename(columns={'order_id':'orders'}))
    bc = f.groupby(['band','city']).cm.mean().reset_index()
    show_fig(px.bar(bc, x='band', y='cm', color='city', barmode='group', title='Margin per order by hour band and city (₹)', category_orders={'band':BANDS}))
with t3:
    n = f[f.is_night & f.post]
    if n.empty:
        st.info('Select the Night band and weeks ≥ 9 to see the experiment.')
    else:
        g = n.groupby(['week_start','experiment_group']).agg(orders=('order_id','size'), cm=('cm','mean')).reset_index()
        show_fig(px.line(g, x='week_start', y='orders', color='experiment_group', markers=True, title='Night orders per week by group (equal group sizes ±0.5%)'))
        show_fig(px.line(g, x='week_start', y='cm', color='experiment_group', markers=True, title='Night margin per order by group (₹)'))
        st.caption('Full statistical readout with confidence intervals is in the report (M4).')
with t4:
    lvl = st.radio('Drill by', ['city','store_id','date'], horizontal=True)
    dd = f.groupby(lvl).agg(orders=('order_id','size'), gmv=('net_gmv','sum'), aov=('net_gmv','mean'), margin_per_order=('cm','mean'), margin_total=('cm','sum'), on_time=('on_time','mean')).round(2).reset_index()
    show_df(dd, height=420)