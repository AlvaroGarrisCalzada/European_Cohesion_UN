"""
European Country Cohesion Analysis in UN General Assembly Voting
By US Presidential Period

Measures:
  1. Pairwise Agreement Rate — % of shared votes where two countries vote the same
  2. Cohesion Score — Each country's average agreement with ALL other European countries
  3. Cluster analysis — Which European countries diverge from the European consensus

Interactive map: color intensity = cohesion with European group
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pycountry
import os
import warnings
warnings.filterwarnings('ignore')

BASE_DIR = '/Users/alvarogarriscalzada/Desktop/Quant Analysis/UN'
os.chdir(BASE_DIR)

# ── European countries (ISO-3 codes) ─────────────────────────────────────────
# EU-27 + UK + EFTA + Candidate/Balkan states for completeness
EUROPE_CODES = {
    # EU-27
    'AUT': 'Austria', 'BEL': 'Belgium', 'BGR': 'Bulgaria', 'HRV': 'Croatia',
    'CYP': 'Cyprus', 'CZE': 'Czechia', 'DNK': 'Denmark', 'EST': 'Estonia',
    'FIN': 'Finland', 'FRA': 'France', 'DEU': 'Germany', 'GRC': 'Greece',
    'HUN': 'Hungary', 'IRL': 'Ireland', 'ITA': 'Italy', 'LVA': 'Latvia',
    'LTU': 'Lithuania', 'LUX': 'Luxembourg', 'MLT': 'Malta', 'NLD': 'Netherlands',
    'POL': 'Poland', 'PRT': 'Portugal', 'ROU': 'Romania', 'SVK': 'Slovakia',
    'SVN': 'Slovenia', 'ESP': 'Spain', 'SWE': 'Sweden',
    # UK
    'GBR': 'United Kingdom',
    # EFTA
    'NOR': 'Norway', 'ISL': 'Iceland', 'CHE': 'Switzerland', 'LIE': 'Liechtenstein',
    # Balkans & Candidates
    'SRB': 'Serbia', 'MNE': 'Montenegro', 'MKD': 'North Macedonia',
    'ALB': 'Albania', 'BIH': 'Bosnia & Herzegovina',
    # Other European
    'UKR': 'Ukraine', 'MDA': 'Moldova', 'GEO': 'Georgia',
    'AND': 'Andorra', 'MCO': 'Monaco', 'SMR': 'San Marino',
    # Historical
    'GER': 'Germany (pre-unification)', 'CSK': 'Czechoslovakia',
    'DDR': 'East Germany', 'YUG': 'Yugoslavia', 'SCG': 'Serbia & Montenegro',
}

# Subregion tags for visualization
EU27_CODES = {'AUT','BEL','BGR','HRV','CYP','CZE','DNK','EST','FIN','FRA','DEU',
              'GRC','HUN','IRL','ITA','LVA','LTU','LUX','MLT','NLD','POL','PRT',
              'ROU','SVK','SVN','ESP','SWE'}
EFTA_CODES = {'NOR','ISL','CHE','LIE'}
CANDIDATE_CODES = {'SRB','MNE','MKD','ALB','BIH','UKR','MDA','GEO'}

def get_subregion(code):
    if code in EU27_CODES: return 'EU-27'
    if code == 'GBR': return 'UK'
    if code in EFTA_CODES: return 'EFTA'
    if code in CANDIDATE_CODES: return 'Candidate/Eastern'
    return 'Other European'

# ── Presidency definitions ───────────────────────────────────────────────────
presidencies = [
    ('Reagan',   1981, 1988, '1981-1988'),
    ('Bush_Sr',  1989, 1992, '1989-1992'),
    ('Clinton',  1993, 2000, '1993-2000'),
    ('Bush_Jr',  2001, 2008, '2001-2008'),
    ('Obama',    2009, 2016, '2009-2016'),
    ('Trump_I',  2017, 2020, '2017-2020'),
    ('Biden',    2021, 2024, '2021-2024'),
    ('Trump_II', 2025, 2030, '2025-present'),
]

# ── Load raw voting data ─────────────────────────────────────────────────────
print("Loading raw voting data...")
df_raw = pd.read_csv('2026_02_06_ga_voting.csv', 
                      usecols=['undl_id', 'ms_code', 'ms_vote', 'date'])
df_raw['date'] = pd.to_datetime(df_raw['date'], errors='coerce')
df_raw['year'] = df_raw['date'].dt.year

vote_map = {'Y': 1, 'N': -1, 'A': 0, 'X': np.nan}
df_raw['vote_encoded'] = df_raw['ms_vote'].map(vote_map)
print(f"Loaded {len(df_raw)} vote records, years {df_raw['year'].min()}-{df_raw['year'].max()}")

# ── Compute cohesion per presidency ──────────────────────────────────────────
print("\nComputing European cohesion by presidency...\n")

all_results = []
presidency_summaries = []

for pres_name, start_yr, end_yr, label in presidencies:
    print(f"--- {pres_name} ({label}) ---")
    
    df_pres = df_raw[(df_raw['year'] >= start_yr) & (df_raw['year'] <= end_yr)].copy()
    if len(df_pres) == 0:
        print("  No data, skipping.")
        continue
    
    # Filter to European countries present in this period
    european_in_data = [c for c in EUROPE_CODES if c in df_pres['ms_code'].unique()]
    df_eu = df_pres[df_pres['ms_code'].isin(european_in_data)]
    
    if len(european_in_data) < 5:
        print(f"  Only {len(european_in_data)} European countries, skipping.")
        continue
    
    print(f"  {len(european_in_data)} European countries, {df_eu['undl_id'].nunique()} resolutions")
    
    # Build vote matrix: countries x resolutions
    matrix = df_eu.pivot_table(index='ms_code', columns='undl_id', 
                                values='vote_encoded', aggfunc='first')
    
    eu_countries = matrix.index.tolist()
    n = len(eu_countries)
    
    # ── Pairwise agreement matrix ────────────────────────────────────────
    # Agreement = fraction of shared (non-NaN) votes where both countries voted the same
    agreement_matrix = pd.DataFrame(np.nan, index=eu_countries, columns=eu_countries)
    
    mat_vals = matrix.values
    for i in range(n):
        for j in range(i, n):
            # Shared votes: both non-NaN
            valid = ~np.isnan(mat_vals[i]) & ~np.isnan(mat_vals[j])
            if valid.sum() < 10:
                continue
            agree = (mat_vals[i][valid] == mat_vals[j][valid]).mean()
            agreement_matrix.iloc[i, j] = agree
            agreement_matrix.iloc[j, i] = agree
    
    # ── Per-country cohesion score ───────────────────────────────────────
    # = average agreement with all other European countries
    for country in eu_countries:
        others = [c for c in eu_countries if c != country]
        agreements_with_others = agreement_matrix.loc[country, others].dropna()
        
        if len(agreements_with_others) == 0:
            continue
        
        cohesion = agreements_with_others.mean()
        cohesion_std = agreements_with_others.std()
        min_agree = agreements_with_others.min()
        max_agree = agreements_with_others.max()
        min_partner = agreements_with_others.idxmin()
        max_partner = agreements_with_others.idxmax()
        
        # Agreement with EU-27 specifically
        eu27_others = [c for c in others if c in EU27_CODES]
        eu27_agree = agreement_matrix.loc[country, eu27_others].dropna().mean() if eu27_others else np.nan
        
        # Compute deviation from European median vote per resolution
        # (how often does this country break from the European majority?)
        country_votes = matrix.loc[country]
        eu_median_votes = matrix.median(axis=0)  # median European vote per resolution
        valid_both = country_votes.notna() & eu_median_votes.notna()
        if valid_both.sum() > 0:
            dissent_rate = (country_votes[valid_both] != eu_median_votes[valid_both].round()).mean()
        else:
            dissent_rate = np.nan
        
        subregion = get_subregion(country)
        
        all_results.append({
            'country': country,
            'country_name': EUROPE_CODES.get(country, country),
            'presidency': pres_name,
            'presidency_label': f'{pres_name.replace("_", " ")} ({label})',
            'subregion': subregion,
            'cohesion_score': cohesion,
            'cohesion_std': cohesion_std,
            'min_agreement': min_agree,
            'max_agreement': max_agree,
            'least_aligned_with': min_partner,
            'most_aligned_with': max_partner,
            'eu27_agreement': eu27_agree,
            'dissent_rate': dissent_rate,
            'n_european_partners': len(agreements_with_others),
        })
    
    # Presidency-level summary
    eu27_in = [c for c in eu_countries if c in EU27_CODES]
    if len(eu27_in) > 1:
        eu27_pairs = []
        for i, c1 in enumerate(eu27_in):
            for c2 in eu27_in[i+1:]:
                val = agreement_matrix.loc[c1, c2]
                if not np.isnan(val):
                    eu27_pairs.append(val)
        eu27_avg = np.mean(eu27_pairs) if eu27_pairs else np.nan
        eu27_min = np.min(eu27_pairs) if eu27_pairs else np.nan
    else:
        eu27_avg = eu27_min = np.nan
    
    all_pairs = []
    for i in range(n):
        for j in range(i+1, n):
            val = agreement_matrix.iloc[i, j]
            if not np.isnan(val):
                all_pairs.append(val)
    
    presidency_summaries.append({
        'presidency': pres_name,
        'label': label,
        'n_countries': len(eu_countries),
        'n_resolutions': df_eu['undl_id'].nunique(),
        'avg_agreement_all': np.mean(all_pairs) if all_pairs else np.nan,
        'std_agreement_all': np.std(all_pairs) if all_pairs else np.nan,
        'min_agreement_all': np.min(all_pairs) if all_pairs else np.nan,
        'eu27_avg_agreement': eu27_avg,
        'eu27_min_agreement': eu27_min,
    })
    
    print(f"  All-Europe avg agreement: {np.mean(all_pairs):.3f}")
    print(f"  EU-27 avg agreement: {eu27_avg:.3f}")

# ── Create DataFrames ────────────────────────────────────────────────────────
df_results = pd.DataFrame(all_results)
df_summary = pd.DataFrame(presidency_summaries)

df_results.to_csv('european_cohesion_by_presidency.csv', index=False)
df_summary.to_csv('european_cohesion_summary.csv', index=False)

print(f"\nTotal records: {len(df_results)}")
print(f"\n{df_summary.to_string()}")

# ══════════════════════════════════════════════════════════════════════════════
# INTERACTIVE MAP
# ══════════════════════════════════════════════════════════════════════════════
print("\n\nBuilding interactive European cohesion map...")

# ── Color scale function ─────────────────────────────────────────────────────
# Low cohesion = warm/red, High cohesion = cool/blue-green (EU-like colors)
eu_colorscale = [
    [0.0,  'rgb(178,24,43)'],     # very low cohesion - deep red
    [0.15, 'rgb(214,96,77)'],     # low
    [0.30, 'rgb(244,165,130)'],   # medium-low  
    [0.45, 'rgb(253,219,199)'],   # below average
    [0.55, 'rgb(209,229,240)'],   # above average
    [0.70, 'rgb(146,197,222)'],   # medium-high
    [0.85, 'rgb(67,147,195)'],    # high
    [1.0,  'rgb(5,48,97)'],       # very high cohesion - deep blue
]

# ── Build map frames ─────────────────────────────────────────────────────────
fig = go.Figure()
frames = []
slider_steps = []

# Compute global min/max for consistent color scaling
global_min = df_results['cohesion_score'].quantile(0.02)
global_max = df_results['cohesion_score'].quantile(0.98)

for idx, (pres_name, start_yr, end_yr, label) in enumerate(presidencies):
    full_label = f'{pres_name.replace("_", " ")} ({label})'
    sub = df_results[df_results['presidency'] == pres_name].copy()
    
    if len(sub) == 0:
        continue
    
    # Normalize cohesion to 0-1 for color
    sub['cohesion_norm'] = (sub['cohesion_score'] - global_min) / (global_max - global_min)
    sub['cohesion_norm'] = sub['cohesion_norm'].clip(0, 1)
    
    # Summary stats for annotation
    summ = df_summary[df_summary['presidency'] == pres_name].iloc[0]
    
    # Build hover text
    sub['hover'] = (
        '<b>' + sub['country_name'] + '</b> (' + sub['country'] + ')<br>' +
        '<span style="color:#666">' + sub['subregion'] + '</span><br>' +
        '─────────────────<br>' +
        '🤝 <b>Cohesion Score: ' + sub['cohesion_score'].round(3).astype(str) + '</b><br>' +
        '📊 EU-27 Agreement: ' + sub['eu27_agreement'].round(3).astype(str) + '<br>' +
        '🔻 Min agreement: ' + sub['min_agreement'].round(3).astype(str) + 
            ' (with ' + sub['least_aligned_with'].map(lambda x: EUROPE_CODES.get(x, x)) + ')<br>' +
        '🔺 Max agreement: ' + sub['max_agreement'].round(3).astype(str) + 
            ' (with ' + sub['most_aligned_with'].map(lambda x: EUROPE_CODES.get(x, x)) + ')<br>' +
        '⚡ Dissent rate: ' + (sub['dissent_rate'] * 100).round(1).astype(str) + '%'
    )
    
    frame_data = go.Choropleth(
        locations=sub['country'].tolist(),
        z=sub['cohesion_norm'].tolist(),
        text=sub['hover'].tolist(),
        hoverinfo='text',
        colorscale=eu_colorscale,
        zmin=0, zmax=1,
        showscale=True,
        colorbar=dict(
            title=dict(text='Cohesion', font=dict(size=13)),
            tickvals=[0, 0.25, 0.5, 0.75, 1.0],
            ticktext=[f'{global_min:.2f}', 
                      f'{global_min + 0.25*(global_max-global_min):.2f}',
                      f'{(global_min+global_max)/2:.2f}', 
                      f'{global_min + 0.75*(global_max-global_min):.2f}',
                      f'{global_max:.2f}'],
            len=0.5, y=0.5, x=1.02,
            tickfont=dict(size=11),
        ),
        marker_line_color='rgba(100,100,100,0.6)',
        marker_line_width=0.8,
    )
    
    frames.append(go.Frame(data=[frame_data], name=full_label))
    slider_steps.append({
        'args': [[full_label], {'frame': {'duration': 800, 'redraw': True}, 'mode': 'immediate'}],
        'label': pres_name.replace('_', ' '),
        'method': 'animate',
    })

# Initial trace (first presidency)
first_pres = presidencies[0][0]
first_sub = df_results[df_results['presidency'] == first_pres].copy()
first_sub['cohesion_norm'] = ((first_sub['cohesion_score'] - global_min) / (global_max - global_min)).clip(0, 1)
first_sub['hover'] = (
    '<b>' + first_sub['country_name'] + '</b> (' + first_sub['country'] + ')<br>' +
    '<span style="color:#666">' + first_sub['subregion'] + '</span><br>' +
    '─────────────────<br>' +
    '🤝 <b>Cohesion Score: ' + first_sub['cohesion_score'].round(3).astype(str) + '</b><br>' +
    '📊 EU-27 Agreement: ' + first_sub['eu27_agreement'].round(3).astype(str) + '<br>' +
    '🔻 Min: ' + first_sub['min_agreement'].round(3).astype(str) + '<br>' +
    '🔺 Max: ' + first_sub['max_agreement'].round(3).astype(str) + '<br>' +
    '⚡ Dissent: ' + (first_sub['dissent_rate']*100).round(1).astype(str) + '%'
)

fig.add_trace(go.Choropleth(
    locations=first_sub['country'].tolist(),
    z=first_sub['cohesion_norm'].tolist(),
    text=first_sub['hover'].tolist(),
    hoverinfo='text',
    colorscale=eu_colorscale,
    zmin=0, zmax=1,
    showscale=True,
    colorbar=dict(
        title=dict(text='Cohesion', font=dict(size=13)),
        tickvals=[0, 0.25, 0.5, 0.75, 1.0],
        ticktext=[f'{global_min:.2f}', 
                  f'{global_min + 0.25*(global_max-global_min):.2f}',
                  f'{(global_min+global_max)/2:.2f}', 
                  f'{global_min + 0.75*(global_max-global_min):.2f}',
                  f'{global_max:.2f}'],
        len=0.5, y=0.5, x=1.02,
        tickfont=dict(size=11),
    ),
    marker_line_color='rgba(100,100,100,0.6)',
    marker_line_width=0.8,
))

fig.frames = frames

# ── Layout (zoomed into Europe) ──────────────────────────────────────────────
fig.update_layout(
    title=dict(
        text='<b>European Cohesion in UN General Assembly Voting</b><br>'
             '<span style="font-size:14px;color:#666">Average pairwise voting agreement among European countries, by US Presidency</span>',
        x=0.5, xanchor='center', font=dict(size=22),
    ),
    geo=dict(
        scope='europe',
        showframe=False,
        showcoastlines=True,
        coastlinecolor='rgba(80,80,80,0.4)',
        projection_type='natural earth',
        landcolor='rgb(245,245,245)',
        showland=True,
        showcountries=True,
        countrycolor='rgba(180,180,180,0.4)',
        showocean=True,
        oceancolor='rgb(220,235,250)',
        showlakes=True,
        lakecolor='rgb(220,235,250)',
        lonaxis=dict(range=[-25, 50]),
        lataxis=dict(range=[34, 72]),
        resolution=50,
    ),
    paper_bgcolor='white',
    plot_bgcolor='white',
    height=750,
    width=1200,
    margin=dict(l=20, r=80, t=100, b=120),
    sliders=[{
        'active': 0,
        'currentvalue': {
            'prefix': 'US Presidency: ',
            'visible': True,
            'xanchor': 'center',
            'font': {'size': 16, 'color': '#333'},
        },
        'pad': {'b': 10, 't': 40},
        'len': 0.9, 'x': 0.05, 'xanchor': 'left',
        'y': 0, 'yanchor': 'top',
        'steps': slider_steps,
        'transition': {'duration': 400},
        'bgcolor': '#e0e0e0',
        'activebgcolor': '#003399',
        'bordercolor': '#ccc',
        'font': {'size': 11},
    }],
    updatemenus=[{
        'buttons': [
            {'args': [None, {'frame': {'duration': 1500, 'redraw': True}, 'fromcurrent': True, 'transition': {'duration': 600}}],
             'label': '▶ Play', 'method': 'animate'},
            {'args': [[None], {'frame': {'duration': 0, 'redraw': True}, 'mode': 'immediate', 'transition': {'duration': 0}}],
             'label': '⏸ Pause', 'method': 'animate'},
        ],
        'direction': 'left', 'pad': {'r': 10, 't': 60}, 'showactive': False,
        'type': 'buttons', 'x': 0.05, 'xanchor': 'left', 'y': 0.06, 'yanchor': 'top',
        'bgcolor': 'rgba(255,255,255,0.9)', 'bordercolor': '#003399',
        'font': {'size': 13, 'color': '#333'},
    }],
    showlegend=False,
)

map_html = fig.to_html(full_html=False, include_plotlyjs=False, div_id='cohesion-map')

# ══════════════════════════════════════════════════════════════════════════════
# BAR CHART — Overall European cohesion trend
# ══════════════════════════════════════════════════════════════════════════════
fig_trend = go.Figure()

fig_trend.add_trace(go.Bar(
    x=[r['label'] for r in presidency_summaries],
    y=[r['avg_agreement_all'] for r in presidency_summaries],
    name='All European',
    marker_color='rgba(5,48,97,0.7)',
    text=[f"{r['avg_agreement_all']:.3f}" for r in presidency_summaries],
    textposition='outside',
    textfont=dict(size=11),
))

fig_trend.add_trace(go.Bar(
    x=[r['label'] for r in presidency_summaries],
    y=[r['eu27_avg_agreement'] for r in presidency_summaries],
    name='EU-27 Only',
    marker_color='rgba(0,51,153,0.9)',
    text=[f"{r['eu27_avg_agreement']:.3f}" if not np.isnan(r['eu27_avg_agreement']) else 'N/A' 
          for r in presidency_summaries],
    textposition='outside',
    textfont=dict(size=11),
))

fig_trend.add_trace(go.Scatter(
    x=[r['label'] for r in presidency_summaries],
    y=[r['min_agreement_all'] for r in presidency_summaries],
    name='Min pair (weakest link)',
    mode='lines+markers',
    line=dict(color='rgb(178,24,43)', width=2, dash='dot'),
    marker=dict(size=8, color='rgb(178,24,43)'),
))

fig_trend.update_layout(
    title=dict(
        text='<b>European Voting Cohesion Trend Across US Presidencies</b>',
        x=0.5, xanchor='center', font=dict(size=18),
    ),
    yaxis=dict(title='Average Pairwise Agreement', range=[0, 1], tickformat='.0%',
               gridcolor='rgba(200,200,200,0.3)'),
    xaxis=dict(title='US Presidency Period'),
    barmode='group',
    height=450, width=1200,
    margin=dict(l=60, r=40, t=80, b=60),
    paper_bgcolor='white', plot_bgcolor='white',
    legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='center', x=0.5),
)

trend_html = fig_trend.to_html(full_html=False, include_plotlyjs=False, div_id='trend-chart')

# ══════════════════════════════════════════════════════════════════════════════
# COUNTRY RANKING CHART (animated per presidency)
# ══════════════════════════════════════════════════════════════════════════════
fig_rank = go.Figure()
frames_rank = []
slider_steps_rank = []

for idx, (pres_name, start_yr, end_yr, label) in enumerate(presidencies):
    full_label = f'{pres_name.replace("_", " ")} ({label})'
    sub = df_results[df_results['presidency'] == pres_name].copy()
    if len(sub) == 0:
        continue
    
    sub = sub.sort_values('cohesion_score', ascending=True)
    
    colors = []
    for _, row in sub.iterrows():
        if row['subregion'] == 'EU-27':
            colors.append('rgba(0,51,153,0.8)')
        elif row['subregion'] == 'UK':
            colors.append('rgba(0,36,125,0.8)')
        elif row['subregion'] == 'EFTA':
            colors.append('rgba(67,147,195,0.8)')
        elif row['subregion'] == 'Candidate/Eastern':
            colors.append('rgba(214,96,77,0.8)')
        else:
            colors.append('rgba(150,150,150,0.8)')
    
    frame_data = go.Bar(
        x=sub['cohesion_score'].tolist(),
        y=sub['country_name'].tolist(),
        orientation='h',
        marker_color=colors,
        text=sub['cohesion_score'].round(3).astype(str).tolist(),
        textposition='outside',
        textfont=dict(size=10),
        hovertemplate='<b>%{y}</b><br>Cohesion: %{x:.3f}<extra></extra>',
    )
    
    frames_rank.append(go.Frame(data=[frame_data], name=full_label))
    slider_steps_rank.append({
        'args': [[full_label], {'frame': {'duration': 600, 'redraw': True}, 'mode': 'immediate'}],
        'label': pres_name.replace('_', ' '),
        'method': 'animate',
    })

# Initial
first_sub_rank = df_results[df_results['presidency'] == first_pres].sort_values('cohesion_score', ascending=True)
colors_init = []
for _, row in first_sub_rank.iterrows():
    if row['subregion'] == 'EU-27': colors_init.append('rgba(0,51,153,0.8)')
    elif row['subregion'] == 'UK': colors_init.append('rgba(0,36,125,0.8)')
    elif row['subregion'] == 'EFTA': colors_init.append('rgba(67,147,195,0.8)')
    elif row['subregion'] == 'Candidate/Eastern': colors_init.append('rgba(214,96,77,0.8)')
    else: colors_init.append('rgba(150,150,150,0.8)')

fig_rank.add_trace(go.Bar(
    x=first_sub_rank['cohesion_score'].tolist(),
    y=first_sub_rank['country_name'].tolist(),
    orientation='h',
    marker_color=colors_init,
    text=first_sub_rank['cohesion_score'].round(3).astype(str).tolist(),
    textposition='outside',
    textfont=dict(size=10),
))

fig_rank.frames = frames_rank

fig_rank.update_layout(
    title=dict(
        text='<b>European Country Cohesion Ranking</b><br>'
             '<span style="font-size:13px;color:#666">Avg pairwise agreement with all other European countries</span>',
        x=0.5, xanchor='center', font=dict(size=18),
    ),
    xaxis=dict(title='Cohesion Score', range=[0.3, 1.0], gridcolor='rgba(200,200,200,0.3)'),
    yaxis=dict(autorange=True, tickfont=dict(size=10)),
    height=900, width=1200,
    margin=dict(l=180, r=80, t=100, b=120),
    paper_bgcolor='white', plot_bgcolor='white',
    sliders=[{
        'active': 0,
        'currentvalue': {'prefix': 'Presidency: ', 'visible': True, 'xanchor': 'center', 'font': {'size': 14, 'color': '#333'}},
        'pad': {'b': 10, 't': 40}, 'len': 0.9, 'x': 0.05, 'xanchor': 'left',
        'y': 0, 'yanchor': 'top', 'steps': slider_steps_rank,
        'transition': {'duration': 400}, 'bgcolor': '#e0e0e0',
        'activebgcolor': '#003399', 'bordercolor': '#ccc', 'font': {'size': 11},
    }],
    updatemenus=[{
        'buttons': [
            {'args': [None, {'frame': {'duration': 1200, 'redraw': True}, 'fromcurrent': True, 'transition': {'duration': 500}}],
             'label': '▶ Play', 'method': 'animate'},
            {'args': [[None], {'frame': {'duration': 0, 'redraw': True}, 'mode': 'immediate', 'transition': {'duration': 0}}],
             'label': '⏸ Pause', 'method': 'animate'},
        ],
        'direction': 'left', 'pad': {'r': 10, 't': 60}, 'showactive': False,
        'type': 'buttons', 'x': 0.05, 'xanchor': 'left', 'y': 0.06, 'yanchor': 'top',
        'bgcolor': 'rgba(255,255,255,0.9)', 'bordercolor': '#003399',
        'font': {'size': 13, 'color': '#333'},
    }],
)

rank_html = fig_rank.to_html(full_html=False, include_plotlyjs=False, div_id='rank-chart')

# ══════════════════════════════════════════════════════════════════════════════
# BUILD COMBINED HTML
# ══════════════════════════════════════════════════════════════════════════════
print("Assembling HTML...")

# Summary stats table
stats_rows = ""
for s in presidency_summaries:
    stats_rows += f"""
    <tr>
        <td style="font-weight:600">{s['presidency'].replace('_',' ')}</td>
        <td>{s['label']}</td>
        <td>{s['n_countries']}</td>
        <td>{s['n_resolutions']}</td>
        <td style="font-weight:600">{s['avg_agreement_all']:.3f}</td>
        <td>{s['std_agreement_all']:.3f}</td>
        <td style="font-weight:600;color:#003399">{s['eu27_avg_agreement']:.3f}</td>
        <td style="color:#b2182b">{s['min_agreement_all']:.3f}</td>
    </tr>"""

# Top divergent countries per presidency
divergent_html = ""
for pres_name, _, _, label in presidencies:
    sub = df_results[df_results['presidency'] == pres_name].copy()
    if len(sub) == 0:
        continue
    bottom5 = sub.nsmallest(5, 'cohesion_score')
    top5 = sub.nlargest(5, 'cohesion_score')
    
    divergent_html += f"""
    <div class="pres-card">
        <h3>{pres_name.replace('_',' ')} <span style="color:#999">({label})</span></h3>
        <div class="two-col">
            <div>
                <h4 style="color:#b2182b">🔻 Least Cohesive</h4>
                <ol>{''.join(f'<li><b>{r["country_name"]}</b> — {r["cohesion_score"]:.3f}</li>' for _, r in bottom5.iterrows())}</ol>
            </div>
            <div>
                <h4 style="color:#053061">🔺 Most Cohesive</h4>
                <ol>{''.join(f'<li><b>{r["country_name"]}</b> — {r["cohesion_score"]:.3f}</li>' for _, r in top5.iterrows())}</ol>
            </div>
        </div>
    </div>"""

combined_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>European Cohesion in UN Voting</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: #f0f2f5; color: #333; }}
        
        .header {{
            background: linear-gradient(135deg, #003399 0%, #004bb5 50%, #0066cc 100%);
            color: white; padding: 35px 40px; text-align: center;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
        }}
        .header h1 {{ font-size: 28px; margin-bottom: 10px; }}
        .header p {{ font-size: 15px; opacity: 0.85; max-width: 800px; margin: 0 auto; line-height: 1.5; }}
        .eu-stars {{ font-size: 36px; margin-bottom: 10px; }}
        
        .tabs {{
            display: flex; justify-content: center; gap: 5px;
            padding: 20px 20px 0; background: #f0f2f5;
        }}
        .tab-btn {{
            padding: 12px 28px; border: 2px solid #ccc; border-bottom: none;
            background: #fff; cursor: pointer; font-size: 14px; font-weight: 600;
            border-radius: 10px 10px 0 0; color: #666; transition: all 0.3s;
        }}
        .tab-btn:hover {{ background: #e8eeff; color: #003399; }}
        .tab-btn.active {{ background: white; color: #003399; border-color: #003399; border-bottom-color: white; }}
        
        .tab-content {{ display: none; background: white; padding: 15px; margin: 0 20px;
            border-radius: 0 0 10px 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.08); }}
        .tab-content.active {{ display: block; }}
        
        .stats-table {{
            width: 100%; border-collapse: collapse; margin: 20px 0;
        }}
        .stats-table th {{
            background: linear-gradient(135deg, #003399, #0066cc);
            color: white; padding: 13px 14px; font-size: 12px;
            text-transform: uppercase; letter-spacing: 0.5px;
        }}
        .stats-table td {{ padding: 11px 14px; border-bottom: 1px solid #eee; font-size: 13px; text-align: center; }}
        .stats-table tr:hover {{ background: #f0f4ff; }}
        
        .pres-card {{
            background: #fafbfd; border: 1px solid #e0e4ef; border-radius: 8px;
            padding: 20px; margin: 12px 0;
        }}
        .pres-card h3 {{ margin-bottom: 12px; color: #003399; }}
        .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
        .two-col h4 {{ margin-bottom: 8px; font-size: 14px; }}
        .two-col ol {{ padding-left: 20px; font-size: 13px; line-height: 1.8; }}
        
        .metric-cards {{
            display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px;
            padding: 20px; margin: 0 20px 20px;
        }}
        .metric-card {{
            background: white; border-radius: 10px; padding: 20px; text-align: center;
            box-shadow: 0 2px 10px rgba(0,0,0,0.06); border-top: 3px solid #003399;
        }}
        .metric-card .value {{ font-size: 28px; font-weight: 700; color: #003399; }}
        .metric-card .label {{ font-size: 12px; color: #888; margin-top: 5px; }}
        
        .footer {{ text-align: center; padding: 25px; color: #999; font-size: 12px; }}
        
        .insight-box {{
            background: linear-gradient(135deg, #f7f8fc, #eef1fb);
            border-left: 4px solid #003399; padding: 18px 24px; margin: 20px;
            border-radius: 0 8px 8px 0; font-size: 14px; line-height: 1.7;
        }}
        .insight-box b {{ color: #003399; }}
    </style>
</head>
<body>
    <div class="header">
        <div class="eu-stars">🇪🇺</div>
        <h1>European Cohesion in UN General Assembly Voting</h1>
        <p>How united do European countries vote at the UN? This analysis measures pairwise voting agreement 
        among European nations across US presidential administrations (1981–2025), revealing patterns of 
        convergence, divergence, and the evolving European consensus.</p>
    </div>
    
    <div class="metric-cards">
        <div class="metric-card">
            <div class="value">{df_summary['avg_agreement_all'].mean():.1%}</div>
            <div class="label">Average European Agreement (All Presidencies)</div>
        </div>
        <div class="metric-card">
            <div class="value">{df_summary['eu27_avg_agreement'].mean():.1%}</div>
            <div class="label">Average EU-27 Agreement</div>
        </div>
        <div class="metric-card">
            <div class="value">{df_summary['avg_agreement_all'].max():.1%}</div>
            <div class="label">Peak Cohesion ({df_summary.loc[df_summary['avg_agreement_all'].idxmax(), 'presidency'].replace('_',' ')})</div>
        </div>
        <div class="metric-card">
            <div class="value">{df_summary['avg_agreement_all'].min():.1%}</div>
            <div class="label">Lowest Cohesion ({df_summary.loc[df_summary['avg_agreement_all'].idxmin(), 'presidency'].replace('_',' ')})</div>
        </div>
    </div>
    
    <div class="tabs">
        <button class="tab-btn active" onclick="switchTab('map')">🗺️ Cohesion Map</button>
        <button class="tab-btn" onclick="switchTab('trend')">📈 Trend</button>
        <button class="tab-btn" onclick="switchTab('ranking')">🏆 Country Ranking</button>
        <button class="tab-btn" onclick="switchTab('stats')">📋 Statistics</button>
        <button class="tab-btn" onclick="switchTab('divergent')">🔍 Most/Least Cohesive</button>
    </div>
    
    <div class="tab-content active" id="tab-map">
        {map_html}
    </div>
    
    <div class="tab-content" id="tab-trend">
        {trend_html}
        <div class="insight-box">
            <b>📊 Reading the trend:</b> The bars show average pairwise agreement — if all European countries 
            vote identically, it would be 1.0. The <b>EU-27 bars</b> (dark blue) are typically higher than 
            the all-European average, reflecting deeper institutional coordination. The <b>red dotted line</b> 
            shows the weakest pair — the most disagreeing pair of European countries in each period.
        </div>
    </div>
    
    <div class="tab-content" id="tab-ranking">
        {rank_html}
        <div class="insight-box">
            <b>🏆 Color legend:</b> 
            <span style="color:rgba(0,51,153,1)">■</span> EU-27 &nbsp;&nbsp;
            <span style="color:rgba(0,36,125,1)">■</span> UK &nbsp;&nbsp;
            <span style="color:rgba(67,147,195,1)">■</span> EFTA &nbsp;&nbsp;
            <span style="color:rgba(214,96,77,1)">■</span> Candidate/Eastern &nbsp;&nbsp;
            <span style="color:rgba(150,150,150,1)">■</span> Other
        </div>
    </div>
    
    <div class="tab-content" id="tab-stats">
        <table class="stats-table">
            <thead>
                <tr>
                    <th>Presidency</th><th>Period</th><th>Countries</th><th>Resolutions</th>
                    <th>Avg Agreement</th><th>Std Dev</th><th>EU-27 Avg</th><th>Min Pair</th>
                </tr>
            </thead>
            <tbody>{stats_rows}</tbody>
        </table>
    </div>
    
    <div class="tab-content" id="tab-divergent">
        {divergent_html}
    </div>
    
    <div class="footer">
        <p>Data: UN General Assembly Voting Records | Analysis: European Cohesion across US Presidential Periods</p>
        <p>Cohesion Score = average pairwise voting agreement with all other European countries in each period</p>
        <p>Generated: February 2026 | Hover for details | Use slider to navigate presidencies</p>
    </div>
    
    <script>
        function switchTab(tab) {{
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById('tab-' + tab).classList.add('active');
            setTimeout(() => {{
                window.dispatchEvent(new Event('resize'));
                try {{ Plotly.Plots.resize(document.getElementById('cohesion-map')); }} catch(e) {{}}
                try {{ Plotly.Plots.resize(document.getElementById('trend-chart')); }} catch(e) {{}}
                try {{ Plotly.Plots.resize(document.getElementById('rank-chart')); }} catch(e) {{}}
            }}, 100);
        }}
    </script>
</body>
</html>"""

output_path = os.path.join(BASE_DIR, 'european_cohesion_map.html')
with open(output_path, 'w', encoding='utf-8') as f:
    f.write(combined_html)

print(f"\n{'='*70}")
print(f"✅ Interactive European cohesion map saved to:")
print(f"   {output_path}")
print(f"{'='*70}")

# Print key findings
print("\n📊 KEY FINDINGS:")
print(f"\n{'Presidency':<14} {'Avg Agreement':>14} {'EU-27 Avg':>12} {'Min Pair':>10} {'N':>5}")
print("-" * 60)
for s in presidency_summaries:
    print(f"{s['presidency']:<14} {s['avg_agreement_all']:>14.3f} {s['eu27_avg_agreement']:>12.3f} {s['min_agreement_all']:>10.3f} {s['n_countries']:>5}")
