import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title='USD/INR | Financial Parity', page_icon='📊', layout='wide')
st.title('USD/INR — International Financial Parity Dashboard')
st.caption('India (domestic) · United States (foreign) · INR per USD · Monthly observations')
try:
    d = pd.read_excel(Path(__file__).parent / 'INR_USD_Master_Dataset.xlsx', sheet_name='Master_Data').iloc[:, :7]
    d.columns = ['Date','Spot','India CPI','USA CPI','India yield','USA yield','Forward points']
    d['Date'] = pd.to_datetime(d['Date'])
    d = d.sort_values('Date').reset_index(drop=True)
    for c in d.columns[1:]: d[c] = pd.to_numeric(d[c], errors='coerce')
    if d.Date.duplicated().any() or not d.Date.dt.to_period('M').equals(pd.Series(pd.period_range(d.Date.iloc[0], d.Date.iloc[-1], freq='M'))):
        raise ValueError('Monthly dates must be unique and consecutive.')
except Exception as e:
    st.error(f'Cannot read master dataset: {e}'); st.stop()
s=d.Spot; i=d['India yield']/100; u=d['USA yield']/100
base=d.iloc[0]
d['PPP implied spot']=base.Spot*(d['India CPI']/base['India CPI'])/(d['USA CPI']/base['USA CPI'])
d['PPP gap (%)']=100*(s/d['PPP implied spot']-1)
d['Yield differential (pp)']=100*(i-u)
d['Next 12m spot change (%)']=100*(s.shift(-12)/s-1)
d['Carry net return (%)']=100*((1+i)*s/s.shift(-12)-(1+u))
d['Carry index']=100+d['Carry net return (%)']
d['CIRP implied forward']=s*(1+i)/(1+u)
d['Market forward proxy']=s+d['Forward points']/100
d['CIRP gap (%)']=100*(d['Market forward proxy']/d['CIRP implied forward']-1)
d['Inflation differential (pp)']=100*(d['India CPI'].pct_change(12,fill_method=None)-d['USA CPI'].pct_change(12,fill_method=None))
st.sidebar.header('Analysis period')
months=d.Date.dt.strftime('%b %Y').tolist()
a,b=st.sidebar.select_slider('Select months',options=months,value=(months[0],months[-1]))
v=d.iloc[months.index(a):months.index(b)+1]; last=v.iloc[-1]
st.sidebar.caption('PPP base: '+months[0]+'. Filters do not reset the base or the 12-month calculation window.')
st.sidebar.download_button('Download filtered calculations',v.to_csv(index=False),'parity_calculations.csv','text/csv')
def line(data,cols,y):
    fig=px.line(data,x='Date',y=cols,labels={'value':y,'variable':'Series'},template='plotly_white'); fig.update_layout(legend_title_text='',hovermode='x unified'); st.plotly_chart(fig,use_container_width=True)
t1,t2,t3=st.tabs(['PPP & Currency Misalignment','IRP & Carry Trade Tracker','Fisher Effect Diagnostic'])
with t1:
    gap=last['PPP gap (%)']; status='At parity' if abs(gap)<1e-6 else ('Undervalued' if gap>0 else 'Overvalued')
    st.subheader('Relative purchasing power parity')
    c1,c2,c3=st.columns(3); c1.metric('Actual spot',f'₹{last.Spot:.2f}'); c2.metric('PPP implied spot',f"₹{last['PPP implied spot']:.2f}"); c3.metric('PPP spot gap',f'{gap:+.2f}%')
    st.info(f'INR status in {b}: **{status}** relative to the PPP benchmark.')
    line(v,['Spot','PPP implied spot'],'INR per USD')
    st.write('A higher actual INR/USD quote than the PPP benchmark indicates a weaker rupee than implied by relative PPP. The gap measures the quote deviation, not an absolute fair-value estimate. The base month is assumed to be at parity.')
    with st.expander('Formula'): st.latex(r'S_t^{PPP}=S_0\frac{CPI_{IN,t}/CPI_{IN,0}}{CPI_{US,t}/CPI_{US,0}}'); st.latex(r'Gap_t=100(S_t/S_t^{PPP}-1)')
with t2:
    st.subheader('Uncovered interest parity and carry trade')
    valid=v.dropna(subset=['Carry index']); c1,c2,c3=st.columns(3); c1.metric('Latest yield differential',f"{last['Yield differential (pp)']:.2f} pp")
    if not valid.empty:
        z=valid.iloc[-1]; c2.metric('Latest realized carry index',f"{z['Carry index']:.2f}"); c3.metric('Net carry return',f"{z['Carry net return (%)']:+.2f}%"); st.caption('Latest completed holding period starts '+z.Date.strftime('%b %Y')+'. Index above 100 indicates positive net carry; below 100 indicates a loss.')
    else: c2.metric('Carry index','Unavailable'); c3.metric('Net carry return','Unavailable')
    line(v,['Yield differential (pp)','Next 12m spot change (%)'],'Percentage points / percent')
    st.caption('Each yield differential is matched with subsequent 12-month spot change. Positive spot change means INR depreciation. Last 12 months have no realized forward outcome.')
    line(v,['Carry index'],'Index (100 = break-even)')
    st.write('Borrowing USD and investing in INR benefits from higher Indian yields, but rupee depreciation can offset the gain. Returns exclude transaction costs and taxes. The index is per holding period, not cumulative.')
    st.subheader('Covered interest parity')
    line(v,['CIRP implied forward','Market forward proxy'],'INR per USD')
    st.metric('Latest forward quote gap',f"{last['CIRP gap (%)']:+.2f}%")
    st.caption('Market proxy = monthly spot + monthly forward points / 100. Differences do not prove executable arbitrage; quotes, timing, funding and transaction costs matter.')
    with st.expander('Formulas'):
        st.latex(r'F_t^{CIRP}=S_t(1+i_{IN,t})/(1+i_{US,t})'); st.latex(r'R_t=100[(1+i_{IN,t})S_t/S_{t+12}-(1+i_{US,t})]'); st.latex(r'Index_t=100+R_t')
with t3:
    st.subheader('Inflation and nominal interest differentials')
    f=v.dropna(subset=['Inflation differential (pp)','Yield differential (pp)']); corr=f['Inflation differential (pp)'].corr(f['Yield differential (pp)'])
    st.metric('Pearson correlation',f'{corr:.3f}' if np.isfinite(corr) else 'Unavailable')
    fig=px.scatter(f,x='Inflation differential (pp)',y='Yield differential (pp)',hover_data=['Date'],template='plotly_white'); st.plotly_chart(fig,use_container_width=True)
    st.write('This diagnostic examines whether nominal yield differences move with inflation differences, as suggested by the Fisher relationship under similar real rates. Realized year-on-year inflation is a proxy for expected inflation; correlation is not proof of the International Fisher Effect.')
    st.caption('First 12 months are unavailable because prior-year CPI was not collected.')
with st.expander('Data sources and methodology'):
    st.markdown('FRED: DEXINUS (spot), INDCPIALLMINMEI (India CPI), CPIAUCNS (US CPI), DGS1 (US one-year Treasury yield). India 364-day Treasury auction weighted average yield: FactIQ / RBI. Forward points: RBI-sourced dataset via Measure of India. Monthly averages for higher-frequency quotes; annualized yields remain in percent. India and US yield conventions differ slightly.')
    st.dataframe(v,hide_index=True,use_container_width=True)
