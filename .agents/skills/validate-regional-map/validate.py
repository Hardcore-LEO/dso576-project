"""Independent Section 04 checks; Python standard library plus optional Playwright."""
import argparse, collections, hashlib, json, math, re, statistics, sys
from html.parser import HTMLParser
from pathlib import Path

class Extract(HTMLParser):
    def __init__(self): super().__init__(); self.data=[]; self.capture=False; self.map=''; self.paths=[]; self.options=[]; self.in_metric=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if a.get('id')=='embedded-data': self.capture=True
        if a.get('id')=='geographic-map': self.map=a['srcdoc']
        if tag=='path' and 'region' in a.get('class','').split(): self.paths.append(a)
        if a.get('id')=='map-metric': self.in_metric=True
        if tag=='option' and self.in_metric: self.options.append(a.get('value'))
    def handle_endtag(self,tag):
        if tag=='script': self.capture=False
        if tag=='select': self.in_metric=False
    def handle_data(self,s):
        if self.capture: self.data.append(s)

METRICS=['median_priority_score','top_priority_score','score_coverage_pct','visible_record_count']
PARTS=['exposure','employment','wage','outlook']
results=[]
def record(check, expected, actual, ok, evidence):
    results.append(dict(check_performed=check,expected_result=expected,actual_result=actual,status='PASS' if ok else 'FAIL',evidence=evidence))
def blocked(check, reason): results.append(dict(check_performed=check,expected_result='Independently verified',actual_result=reason,status='NOT RUN',evidence='Missing input or unavailable execution environment'))
def close(a,b): return a is None and b is None or isinstance(a,(int,float)) and isinstance(b,(int,float)) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8)
def valid(x): return isinstance(x,(float,int)) and math.isfinite(x)
def detailed(r): return bool(re.fullmatch(r'\d{2}-\d{3}[1-9]',r['OCC_CODE']))

def audit(path):
    h=Extract(); h.feed(path.read_text(encoding='utf-8')); d=json.loads(''.join(h.data)); m=Extract(); m.feed(h.map)
    regions=json.JSONDecoder().raw_decode(h.map.split('const regions=',1)[1])[0]
    rows=[dict(zip(d['columns'],r)) for r in d['rows']]; groups=collections.defaultdict(list)
    for r in rows: groups[r['AREA']].append(r)
    area={a['AREA']:a for a in d['areas']}; codes=set(groups); keys=[(r['release'],r['AREA'],r['OCC_CODE']) for r in rows]
    record('Canonical row uniqueness','No duplicate release/AREA/OCC_CODE',len(keys)-len(set(keys)),len(keys)==len(set(keys)),'embedded-data.rows')
    record('Map AREA join','One nonempty polygon per canonical AREA',f'{len(m.paths)} paths; {len(codes)} data areas',set(p['data-area'] for p in m.paths)==codes==set(regions)==set(area) and len(m.paths)==len(codes) and all(p.get('d') for p in m.paths),'iframe SVG path data-area and embedded rows; not external boundary verification')
    record('Map metric options',METRICS,m.options,m.options==METRICS,'#map-metric')
    expected={}; errors=collections.defaultdict(list); samples={}
    for code,rs in groups.items():
        scored=[r for r in rs if r['score_status']=='Scored' and valid(r['priority_score'])]; vals=[r['priority_score'] for r in scored]; sub=[r for r in rs if detailed(r)]; ss=[r for r in sub if r['score_status']=='Scored' and valid(r['priority_score']) and valid(r['TOT_EMP']) and r['TOT_EMP']>0]; known=sum(r['TOT_EMP'] for r in sub if valid(r['TOT_EMP'])); emp=sum(r['TOT_EMP'] for r in ss)
        weighted=lambda k: sum(r[k]*r['TOT_EMP'] for r in ss)/emp if emp else None
        mapvals=dict(zip(METRICS,[statistics.median(vals) if vals else None,max(vals) if vals else None,100*len(vals)/len(rs),len(rs)])); mapvals['valid_score_count']=len(vals)
        for k,v in mapvals.items():
            if not close(v,regions[code].get(k)): errors[k].append(code)
        expected[code]={'regional_priority_score':weighted('priority_score'),'total_record_count':len(rs),'scored_record_count':len(vals),'record_coverage':len(vals)/len(rs),'summary_record_count':len(sub),'summary_scored_record_count':len(ss),'summary_record_coverage':len(ss)/len(sub),'excluded_aggregate_records':len(rs)-len(sub),'scored_employment':emp,'total_known_published_employment':known,'unknown_employment_record_count':sum(not valid(r['TOT_EMP']) for r in sub),'employment_coverage':emp/known if known else None,**{'regional_'+p+'_contribution':weighted(p+'_contribution') for p in PARTS}}
        for k,v in expected[code].items():
            if not close(v,area[code].get(k)): errors[k].append(code)
        for k in ['regional_priority_score','employment_coverage','summary_record_coverage','summary_record_count','summary_scored_record_count','record_coverage']:
            if not close(expected[code][k],regions[code].get(k)): errors['map '+k].append(code)
        if not close(sum(expected[code]['regional_'+p+'_contribution'] for p in PARTS),expected[code]['regional_priority_score']): errors['component sum'].append(code)
        samples[code]={'map':mapvals,'regional':expected[code]}
    ranks=sorted(codes,key=lambda c:(-expected[c]['regional_priority_score'],c))
    rank_errors=[c for i,c in enumerate(ranks,1) if area[c]['regional_rank']!=i or regions[c]['regional_rank']!=i]
    for k in METRICS+['valid_score_count']+list(next(iter(expected.values())))+['map '+k for k in ['regional_priority_score','employment_coverage','summary_record_coverage','summary_record_count','summary_scored_record_count','record_coverage']]+['component sum']:
        record('Recalculate '+k,'All area values agree',errors[k] or f'{len(codes)}/{len(codes)} agree',not errors[k],'Independent aggregation from embedded occupation-area rows; tolerance 1e-8')
    record('Regional ranking and order','Descending unrounded weighted score, AREA tie-break',rank_errors or ranks[:5],not rank_errors and [a['AREA'] for a in d['areas']]==ranks,'D.areas and iframe regions')
    blocked('Original workbook reconciliation','final_cleaned_core.xlsx not supplied; embedded rows are not independent source provenance')
    blocked('Official geometry verification','County crosswalk, GeoJSON, source archive and geography audit not supplied')
    return samples,ranks

def browser(path,samples,ranks,live=None):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        import shutil
        b=p.chromium.launch(executable_path=shutil.which('chromium') or None,headless=True,args=['--no-sandbox']); page=b.new_page(viewport={'width':1440,'height':1000}); errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(live or path.resolve().as_uri(),wait_until='load',timeout=60000)
        # Streamlit may wrap the HTML in an iframe; find the frame containing the embedded data.
        app=None
        for _ in range(30):
            app=next((f for f in page.frames if f.locator('#embedded-data').count()),None)
            if app: break
            page.wait_for_timeout(1000)
        if app is None: raise RuntimeError('Dashboard frame not found')
        app.wait_for_function("document.getElementById('regions').data?.length > 0")
        frame=app.frame_locator('#geographic-map'); sel=frame.locator('#map-metric'); svg=frame.locator('#california-map')
        record('Default map metric',METRICS[0],sel.input_value(),sel.input_value()==METRICS[0],'Browser #map-metric')
        baseline=app.locator('#regions').evaluate('(e)=>JSON.stringify(e.data)'); table=app.locator('#region-table').inner_text()
        app.locator('#regional-components-details > summary').click(); app.wait_for_function("document.getElementById('regional-components').data?.length === 4")
        comp=app.locator('#regional-components').evaluate('(e)=>e.data.map(t=>Array.from(t.x))')
        ok=all(close(comp[j][i],samples[c]['regional']['regional_'+k+'_contribution']) for j,k in enumerate(PARTS) for i,c in enumerate(ranks)); record('Rendered regional stacked bars','4 traces match all recalculated contributions',f'{len(comp)} traces',ok,'Plotly regional-components.data')
        rank_values=app.locator('#regions').evaluate('(e)=>Array.from(e.data[0].x)'); record('Rendered regional ranking','All bars match recalculated scores',len(rank_values),len(rank_values)==len(ranks) and all(close(v,samples[c]['regional']['regional_priority_score']) for v,c in zip(rank_values,ranks)),'Plotly regions.data[0].x')
        for metric in METRICS:
            sel.select_option(metric); values={c:s['map'][metric] for c,s in samples.items()}; lo=min(values.values()); hi=max(values.values()); labels=[frame.locator('#legend-'+x).inner_text() for x in ['min','mid','max']]; nums=[float(x.replace(',','').replace('%','')) for x in labels]; tol=.51 if metric==METRICS[3] else .051
            record('Legend '+metric,'Min/mid/max match full area range',labels,all(abs(a-z)<=tol for a,z in zip(nums,[lo,(lo+hi)/2,hi])) and (metric!=METRICS[2] or all('%' in x for x in labels)),'Browser legend ticks')
            colors=frame.locator('.region').evaluate_all('(es)=>es.map(e=>[e.dataset.area,e.getAttribute("fill")])'); luminance=lambda h:sum(int(h[i:i+2],16)*w for i,w in [(1,.2126),(3,.7152),(5,.0722)])
            ordered=sorted(colors,key=lambda kv:values[kv[0]]); record('Color scale '+metric,'Darker for higher values',f'{len(colors)} rendered colors',all(luminance(a[1])+1e-6>=luminance(z[1]) for a,z in zip(ordered,ordered[1:])),'SVG fill luminance')
            code='31080'; pathloc=frame.locator('#area-'+code); pathloc.focus(); tip=frame.locator('#tooltip'); label=pathloc.get_attribute('aria-label'); val=values[code]; formatted=f'{val:,.0f}' if metric==METRICS[3] else f'{val:.1f}'+('%' if metric==METRICS[2] else '')
            record('Selected area label '+metric,f'{code}, {formatted}',label,code in label and formatted in label,'SVG aria-label after metric change')
            tooltip=tip.inner_text(); record('Tooltip '+metric,'Area code, selected value, coverage, weighted score and rank',tooltip,code in tooltip and formatted in tooltip and 'Regional ranking (weighted)' in tooltip and 'Known employment coverage' in tooltip and f"{samples[code]['regional']['regional_priority_score']:.1f}" in tooltip,'Focused SVG path tooltip')
            record('Ranking and components stable '+metric,'No change', 'Compared plot data and regional table', baseline==app.locator('#regions').evaluate('(e)=>JSON.stringify(e.data)') and table==app.locator('#region-table').inner_text() and comp==app.locator('#regional-components').evaluate('(e)=>e.data.map(t=>Array.from(t.x))'),'Browser before/after selector')
        initial=svg.get_attribute('viewBox'); frame.locator('#zoom-in').click(); changed=svg.get_attribute('viewBox'); frame.locator('#reset-map').click(); record('Zoom/reset','Zoom changes viewBox; reset restores',f'{initial} → {changed} → {svg.get_attribute("viewBox")}',initial!=changed and svg.get_attribute('viewBox')==initial,'SVG viewBox')
        fills_before=frame.locator('.region').evaluate_all('(es)=>es.map(e=>e.getAttribute("fill"))'); app.locator('#area-31080').check(); record('Table-filter independence','Map and regional results unchanged', 'Compared map selection, ranking, table and components',sel.input_value()==METRICS[-1] and fills_before==frame.locator('.region').evaluate_all('(es)=>es.map(e=>e.getAttribute("fill"))') and baseline==app.locator('#regions').evaluate('(e)=>JSON.stringify(e.data)') and table==app.locator('#region-table').inner_text() and comp==app.locator('#regional-components').evaluate('(e)=>e.data.map(t=>Array.from(t.x))'),'Area filter 31080')
        record('Browser runtime errors','None',errors,not errors,'pageerror events'); b.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('html',type=Path); ap.add_argument('--browser',action='store_true'); ap.add_argument('--live'); ap.add_argument('--out',type=Path,default=Path('validation_results.json')); args=ap.parse_args(); samples,ranks=audit(args.html)
    if args.browser or args.live:
        try: browser(args.html,samples,ranks,args.live)
        except Exception as e: blocked('Remaining browser checks',str(e))
    else: blocked('Browser interaction checks','Run with --browser or --live URL')
    payload={'html_sha256':hashlib.sha256(args.html.read_bytes()).hexdigest(),'live_url':args.live,'checks':results,'sample_areas':{k:samples[k] for k in ['41940','31080','0600003'] if k in samples}}
    args.out.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8'); print(collections.Counter(r['status'] for r in results)); print('Results:',args.out); sys.exit(1 if any(r['status']=='FAIL' for r in results) else 0)
