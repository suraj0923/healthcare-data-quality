"""Turn report.json into the dashboard. Only aggregate counts are embedded."""
import json
import sys
from pathlib import Path

from audit import load_rules

PAGE = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Which fields need attention?</title>
<style>*{box-sizing:border-box}body{margin:auto;max-width:960px;background:#f5f6f7;color:#162538;font:16px/1.55 system-ui;padding:20px 16px}a{color:#805114}h1{font:normal 40px/1.1 Georgia}section{background:#fff;border:1px solid #dbe1e7;border-radius:12px;padding:18px;margin:18px 0;overflow-x:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:8px;text-align:right;border-bottom:1px solid #dee5ed;overflow-wrap:anywhere}td:first-child,th:first-child{text-align:left}input{max-width:100%;vertical-align:middle}footer{color:#526277;font-size:14px}</style>
<nav><b>MOHAMMED SURAJ SHAIK</b> · <a href="https://github.com/suraj0923/healthcare-data-quality">Code</a></nav>
<h1>Which fields need attention?</h1><p id="summary"></p>
<section><label>Review fields unavailable at or above <input type="range" id="limit" min="0" max="100" value="20"> <b id="label"></b></label><div id="out"></div></section>
<section><h2>Row and file checks</h2><div id="checks"></div></section>
<footer>UCI Diabetes 130-US Hospitals, 1999–2008. Aggregate counts only. Passing checks does not show that values are clinically correct.</footer>
<script>
const d=__DATA__, meaning=__MEANING__;
const el=id=>document.getElementById(id);
const num=n=>n.toLocaleString('en-US');
const table=(h,rows)=>'<table><tr>'+h.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
const fields=d.schema.map(k=>{const m=d.missing_counts[k]||0,h=d.hidden_missing_counts[k]||0;return{k,m,h,share:100*(m+h)/d.rows}}).filter(f=>f.m+f.h>0).sort((a,b)=>b.share-a.share);
el('summary').textContent=num(d.rows)+' encounters. '+num(d.failed_rows)+' failed a blocking rule. Overall result: '+d.status.toUpperCase()+'.';
function render(){const t=+el('limit').value;el('label').textContent=t+'%';
el('out').innerHTML='<p>'+fields.filter(f=>f.share>=t).length+' fields to review</p>'+table(['Field','Blank or ?','Coded unknown or not recorded','Unavailable','Action'],fields.map(f=>[f.k,num(f.m),num(f.h)+(f.h?' ('+meaning[f.k]+')':''),f.share.toFixed(2)+'%',f.share>=t?'Review':'Below limit']))}
el('limit').oninput=render;render();
const list=o=>Object.entries(o).map(([k,v])=>[k,num(v)]);
el('checks').innerHTML=table(['Check','Rows'],[...list(d.errors),...list(d.warnings)].length?[...list(d.errors),...list(d.warnings)]:[['No row rule was violated','0']])+'<p>Columns that never change: '+(d.constant_columns.join(', ')||'none')+'.</p>';
</script></html>
"""


def page(report, rules):
    meaning = {k: v["meaning"] for k, v in rules["hidden_missing"].items()}
    keys = ("schema", "rows", "failed_rows", "status", "errors", "warnings",
            "missing_counts", "hidden_missing_counts", "constant_columns")
    safe = lambda value: json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e")
    return (PAGE.replace("__DATA__", safe({k: report[k] for k in keys}))
            .replace("__MEANING__", safe(meaning)))


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "report.json"
    report = json.loads(Path(source).read_text())
    Path("docs/index.html").write_text(page(report, load_rules()), encoding="utf-8")
    print("Wrote docs/index.html")
