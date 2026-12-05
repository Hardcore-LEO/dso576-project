#!/usr/bin/env python3
"""Read-only validation for scope, coverage, and score composition."""
import argparse, collections, csv, hashlib, json, math, posixpath, re, shutil, subprocess, sys, zipfile
from pathlib import Path
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

KEY=('release','AREA','OCC_CODE'); SOURCE=KEY+('area_class','AREA_TITLE','OCC_TITLE','job_exposure','claude_usage_pct','TOT_EMP','A_MEAN','employment_change_pct'); REQ=('job_exposure','TOT_EMP','A_MEAN','employment_change_pct'); COMPONENTS=('exposure_contribution','employment_contribution','wage_contribution','outlook_contribution'); NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}; REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def finite(v): return type(v) in (int,float) and math.isfinite(v)
def eligible(r): return all(finite(r.get(k)) for k in REQ) and r['job_exposure']>=0 and r['TOT_EMP']>0 and r['A_MEAN']>0
def key(r): return tuple(r[k] for k in KEY)
def title(r): return 'Data Scientist' if r.get('OCC_CODE')=='15-2051' and r.get('OCC_TITLE')=='Data Scientists' else r.get('OCC_TITLE')
def close(a,b): return math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12) if finite(a) and finite(b) else a==b

def load_xlsx(path):
    with zipfile.ZipFile(path) as z:
        w=ET.fromstring(z.read('xl/workbook.xml')); sh=next((s for s in w.findall('m:sheets/m:sheet',NS) if s.get('name')=='cleaned_data'),None)
        if sh is None: raise ValueError('Missing cleaned_data sheet')
        rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels')); target=next(r.get('Target') for r in rels if r.get('Id')==sh.get(REL)); target=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist(): shared=[''.join(t.text or '' for t in si.findall('.//m:t',NS)) for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        table=[]
        for row in ET.fromstring(z.read(target)).findall('m:sheetData/m:row',NS):
            vals={}
            for c in row.findall('m:c',NS):
                col=re.match(r'[A-Z]+',c.get('r')).group(); v=c.find('m:v',NS); typ=c.get('t','n')
                if c.find('m:f',NS) is not None: raise ValueError('Unexpected formula in source')
                if typ=='inlineStr': val=''.join(t.text or '' for t in c.findall('.//m:t',NS))
                elif v is None or v.text is None: val=None
                elif typ=='s': val=shared[int(v.text)]
                elif typ=='n': val=float(v.text)
                elif typ=='str': val=v.text
                else: raise ValueError('Unsupported source cell type: '+typ)
                vals[col]=val
            if any(v is not None for v in vals.values()): table.append(vals)
        if not table: raise ValueError('Empty workbook')
        header=table.pop(0)
        if len(header)!=len(set(header.values())) or not set(SOURCE)<=set(header.values()): raise ValueError('Missing or duplicate source headers')
        return [{name:row.get(col) for col,name in header.items()} for row in table]

def load_html(path):
    text=path.read_text(encoding='utf-8'); scripts=re.findall(r'<script\b([^>]*)>(.*?)</script>',text,re.S|re.I); payloads=[json.loads(s) for attrs,s in scripts if re.search(r'\bid=["\']embedded-data["\']',attrs)]
    if len(payloads)!=1: raise ValueError('Expected exactly one embedded-data script')
    data=payloads[0]; required=set(SOURCE+('priority_score','global_rank','score_status')+COMPONENTS)
    if len(data['columns'])!=len(set(data['columns'])) or not required<=set(data['columns']): raise ValueError('Missing or duplicate embedded columns')
    if any(len(r)!=len(data['columns']) for r in data['rows']): raise ValueError('Embedded row width mismatch')
    return text,data,[dict(zip(data['columns'],r)) for r in data['rows']],next((s for _,s in scripts if 'const D=JSON.parse' in s),None)

def expected_composition(rows,limit=None):
    ordered=sorted((r for r in rows if r['score_status']=='Scored'),key=lambda r:(-r['priority_score'],r['AREA'],r['OCC_CODE'])); out=[]; seen=set()
    for r in ordered:
        if r['OCC_CODE'] in seen: continue
        seen.add(r['OCC_CODE']); out.append(r)
        if limit and len(out)==limit: break
    return out

def check(results,name,passed,detail): results.append({'check':name,'status':'NOT VERIFIED' if passed is None else 'PASS' if passed else 'FAIL','detail':detail})

HARNESS=r'''const vm=require('vm'),fs=require('fs'),inp=JSON.parse(fs.readFileSync(0,'utf8')),els={},charts={};function make(id){if(els[id])return els[id];const e={id,value:'',textContent:'',innerHTML:'',hidden:false,disabled:false,open:false,handlers:{},dataset:{},addEventListener(k,f){this.handlers[k]=f},querySelector(k){return make(id+' '+k)},querySelectorAll(){return []},setAttribute(){}};els[id]=e;return e}make('embedded-data').textContent=JSON.stringify(inp.payload);const document={getElementById:make,createElement:()=>({click(){},setAttribute(){}})},URL={createObjectURL:()=>'',revokeObjectURL(){}},Blob=function(){};const ctx=vm.createContext({document,Plotly:{newPlot(id,data,layout){if(id==='record-components')charts[id]={data,layout}},react(id,data,layout){if(id==='record-components')charts[id]={data,layout}}},URL,Blob,setTimeout(){},Intl,Math,Set,Map,Number,String});try{vm.runInContext(inp.code,ctx,{timeout:15000});const snap=()=>JSON.stringify(charts['record-components']);const before=snap();let filters=[];for(const expr of ["commit({occupation:new Set([rows[0].OCC_CODE]),area:new Set(),range:null})","commit({occupation:new Set(),area:new Set([rows[0].AREA]),range:null})","commit({occupation:new Set(),area:new Set(),range:{min:10000,max:null}})","resetFilters()"]) {let accepted=vm.runInContext(expr,ctx);filters.push({expression:expr,accepted,unchanged:snap()===before,rows:vm.runInContext('filtered.length',ctx)})}console.log(JSON.stringify({charts,filters}))}catch(e){console.error(e.stack||String(e));process.exit(1)}'''

def self_test():
    base={'job_exposure':0,'TOT_EMP':1,'A_MEAN':1,'employment_change_pct':0,'score_status':'Scored','priority_score':0,'global_rank':1,'OCC_TITLE':'x','AREA':'1','release':'r'}
    assert eligible(base) and not eligible({**base,'TOT_EMP':0}) and not eligible({**base,'job_exposure':-1}) and not eligible({**base,'A_MEAN':float('inf')}) and not eligible({**base,'employment_change_pct':None})
    rows=[]
    for code,score,area in [('b',90,'2'),('a',90,'1'),('a',80,'2')]: rows.append({**base,'OCC_CODE':code,'priority_score':score,'global_rank':len(rows)+1,**{c:score/4 for c in COMPONENTS}})
    assert [r['OCC_CODE'] for r in expected_composition(rows)]==['a','b'] and expected_composition(list(reversed(rows)),2)[0]['OCC_CODE']=='a'
    assert expected_composition(rows,2)[0]['AREA']=='1' and [r['OCC_CODE'] for r in expected_composition(rows,2)] != ['b','a']
    bad=dict(rows[0]); bad['exposure_contribution'] += 1; assert not math.isclose(sum(bad[c] for c in COMPONENTS),bad['priority_score'],rel_tol=1e-9,abs_tol=1e-9)
    assert expected_composition([])==[] and len(expected_composition(rows,20))==2
    print('PASS: eligibility boundaries, missing/zero/nonfinite values, repeated occupations, unsorted input, ties, deduplication, contribution totals, and empty/short composition fixtures.')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--html',type=Path); p.add_argument('--source',type=Path); p.add_argument('--out',type=Path); p.add_argument('--self-test',action='store_true'); p.add_argument('--scope-only',action='store_true',help='Compatibility flag; composition checks remain required'); a=p.parse_args()
    if a.self_test: self_test(); return 0
    if not a.html: p.error('--html required; --source optional')
    text,d,rows,app=load_html(a.html); checks=[]; cfg=d['config']
    if cfg.get('score_version')!='v2.0': raise ValueError('Unsupported score version')
    keys=[key(r) for r in rows]; check(checks,'SCOPE-01 Embedded unique, nonblank string record keys',len(keys)==len(set(keys)) and all(all(isinstance(v,str) and v.strip() for v in k) for k in keys),{'records':len(rows),'duplicate_keys':len(rows)-len(set(keys))})
    if a.source is None: check(checks,'Workbook to embedded source reconciliation',None,'No workbook supplied')
    else:
        source=load_xlsx(a.source); src={key(r):r for r in source}; em={key(r):r for r in rows}; common=set(src)&set(em); mismatches={c:sum(not (title(src[k])==title(em[k]) if c=='OCC_TITLE' else close(src[k][c],em[k][c])) for k in common) for c in SOURCE}; check(checks,'SCOPE-02 Workbook to embedded source reconciliation',len(src)==len(source)==len(em) and set(src)==set(em) and not any(mismatches.values()),{'source_rows':len(source),'matched_keys':len(common),'source_only':len(set(src)-set(em)),'embedded_only':len(set(em)-set(src)),'mismatches_by_field':mismatches,'approved_title_normalizations':sum(title(r)!=r['OCC_TITLE'] for r in source)})
    eligible_rows=[r for r in rows if eligible(r)]; scored=[r for r in rows if r['score_status']=='Scored']; missing={c:sum(r.get(c) is None for r in rows) for c in ('job_exposure','claude_usage_pct','TOT_EMP','A_MEAN','employment_change_pct')}; invalid=[key(r) for r in rows if (r['score_status']=='Scored')!=eligible(r) or (eligible(r) and (not finite(r['priority_score']) or not 0<=r['priority_score']<=100 or not finite(r['global_rank']) or r['global_rank']<1)) or (not eligible(r) and (r['priority_score'] is not None or r['global_rank'] is not None))]; check(checks,'COVERAGE-01 v2.0 eligibility, score bounds, null unscored scores/ranks',not invalid,{'eligible':len(eligible_rows),'scored':len(scored),'violations':invalid[:20],'violation_count':len(invalid)})
    areas={r['AREA'] for r in rows}; occupations={r['OCC_CODE'] for r in rows}; releases=sorted({r['release'] for r in rows}); coverage=len(eligible_rows)/len(rows) if rows else None; area_classes=collections.defaultdict(set)
    for r in rows: area_classes[r['AREA']].add(r['area_class'])
    config_ok=bool(rows) and releases==[cfg.get('release')] and cfg.get('reference_count')==len(eligible_rows) and cfg.get('source_count')==len(rows) and close(cfg.get('record_coverage'),coverage) and json.loads(cfg['missing_counts_json'])==missing and {r['AREA'] for r in d['areas']}==areas and len(d['areas'])==len(areas) and all(len(v)==1 for v in area_classes.values()); check(checks,'COVERAGE-02 Scope counts, release, areas, occupations, missingness and coverage',config_ok,{'records':len(rows),'eligible':len(eligible_rows),'unscored':len(rows)-len(eligible_rows),'coverage':coverage,'areas':len(areas),'occupations':len(occupations),'release':releases,'missing':missing})
    bad_sums=[key(r) for r in eligible_rows if not all(finite(r[c]) for c in COMPONENTS) or not math.isclose(sum(r[c] for c in COMPONENTS),r['priority_score'],rel_tol=1e-9,abs_tol=1e-9)]; check(checks,'COMP-01 Contribution fields and totals',not bad_sums,{'fields':COMPONENTS,'violations':bad_sums[:20],'violation_count':len(bad_sums)})
    ids=['record-components','metrics','coverage','missing-table']; check(checks,'COMP-02 Priority score composition markup',all(re.search(r'id=["\']'+i+r'["\']',text) for i in ids),{'required_ids':ids}); options=set(re.findall(r'<option\s+value=["\']([^"\']+)',text));
    for label,value,check_id in [('Top 20','20','CTRL-01'),('Top 50','50','CTRL-02'),('All','all','CTRL-03')]: check(checks,check_id+' Composition control '+label,value in options,{'required_value':value,'available_values':sorted(options)})
    expected=expected_composition(rows); eligible_occupations={r['OCC_CODE'] for r in eligible_rows}; selected_ok=all(r['priority_score']==max(x['priority_score'] for x in scored if x['OCC_CODE']==r['OCC_CODE']) for r in expected); rank_ok=all(expected[i]['priority_score']>=expected[i+1]['priority_score'] for i in range(len(expected)-1)); check(checks,'COMP-03 Occupation deduplication and highest-ranked area',selected_ok,{'total_distinct_occupations':len(occupations),'distinct_eligible_scored_occupations':len(eligible_occupations),'selected_count':len(expected),'highest_area_ok':selected_ok}); check(checks,'COMP-04 Descending unrounded priority-score ordering',rank_ok,{'descending_score_order_ok':rank_ok,'first_codes':[r['OCC_CODE'] for r in expected[:12]]}); check(checks,'COMP-05 Fixed Top 12 composition selection',len(expected)>=12 and len({r['OCC_CODE'] for r in expected[:12]})==12,{'expected_count':min(12,len(expected)),'codes':[r['OCC_CODE'] for r in expected[:12]]})
    isolated=None; node=shutil.which('node')
    if node and app:
        try:
            proc=subprocess.run([node,'-e',HARNESS],input=json.dumps({'payload':d,'code':app}),capture_output=True,text=True,timeout=30,check=True); isolated=json.loads(proc.stdout); traces=isolated['charts']['record-components']['data']; top=expected[:12]; bycode={r['OCC_CODE']:r for r in top}; codes=[r['OCC_CODE'] for r in top]; trace_ok=len(traces)==4 and traces[0]['y']==codes and all(t['x']==[bycode[c][COMPONENTS[i]] for c in codes] and t['customdata']==[[bycode[c]['OCC_TITLE'],bycode[c]['AREA_TITLE'],bycode[c]['global_rank'],bycode[c]['priority_score']] for c in codes] for i,t in enumerate(traces)); check(checks,'COMP-06 Actual score-composition traces',trace_ok,{'trace_count':len(traces),'actual_codes':traces[0]['y'],'expected_codes':codes}); check(checks,'FILTER-01 Actual unrelated-filter independence',all(x['unchanged'] for x in isolated['filters']),isolated['filters'])
        except (subprocess.SubprocessError,ValueError,KeyError,TypeError) as e: check(checks,'COMP-06 Actual score-composition traces',None,str(e))
    else:
        check(checks,'COMP-06 Actual score-composition traces',None,'Node.js or application script unavailable')
        check(checks,'FILTER-01 Actual unrelated-filter independence',None,'Node.js and browser evidence unavailable')
    check(checks,'PRESENT-01 Browser rendering and interaction',None,'Browser evidence is required; isolated traces do not prove browser rendering')
    summary={'records':len(rows),'eligible':len(eligible_rows),'unscored':len(rows)-len(eligible_rows),'coverage':coverage,'areas':len(areas),'occupations':len(occupations),'eligible_occupations':len(eligible_occupations),'missing':missing,'release':releases,'score_version':cfg['score_version']}; report={'generated_utc':datetime.now(timezone.utc).isoformat(),'inputs':{'html':a.html.name,'html_sha256':sha(a.html),'source':a.source.name if a.source else None,'source_sha256':sha(a.source) if a.source else None},'summary':summary,'expected_score_composition':[{'OCC_CODE':r['OCC_CODE'],'OCC_TITLE':r['OCC_TITLE'],'AREA':r['AREA'],'AREA_TITLE':r['AREA_TITLE'],'global_rank':r['global_rank'],'priority_score':r['priority_score'],**{c:r[c] for c in COMPONENTS}} for r in expected],'checks':checks,'isolated_js_evidence':isolated};
    if a.out:
        a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        with (a.out.parent/'expected-score-composition.csv').open('w',newline='',encoding='utf-8') as f:
            fields=['OCC_CODE','OCC_TITLE','AREA','AREA_TITLE','global_rank','priority_score']+list(COMPONENTS); writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(report['expected_score_composition'])
        (a.out.parent/'chart-validation.json').write_text(json.dumps({'summary':summary,'checks':[c for c in checks if 'composition' in c['check'].lower() or 'control' in c['check'].lower()],'isolated_js_evidence':isolated},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'summary':summary,'checks':[{k:v for k,v in c.items() if k!='detail'} for c in checks]},indent=2)); return 1 if any(c['status']=='FAIL' for c in checks) else 0

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError,StopIteration,zipfile.BadZipFile,ET.ParseError) as e: print('INPUT ERROR:',e,file=sys.stderr); sys.exit(2)
