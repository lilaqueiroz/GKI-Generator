# -*- coding: utf-8 -*-
"""Builds the online panel (single HTML file, in Portuguese) from the report results.
Usage: python gerar_painel.py <results_folder> <last_year_config.json> [output.html]"""
import base64
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CONFIGS = os.path.join(os.path.dirname(AQUI), "configs")


def main(res, cfg_path, out=None):
    d = json.load(open(os.path.join(res, "painel_dados.json"), encoding="utf-8"))
    imgs = {}
    for k, p in d.pop("figuras", {}).items():
        p = p if os.path.exists(p) else os.path.join(res, "figuras", os.path.basename(p))
        if os.path.exists(p):
            imgs[k] = "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    base = json.load(open(os.path.join(CONFIGS, "icg_2024_baseline.json"), encoding="utf-8"))
    resc = {k: base[k]["reescala"] for k in ["IGE", "IIG", "IRM", "IGQ", "IGF", "ICG"]}
    html = TEMPLATE
    j = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    html = (html.replace("__DATA__", j(d)).replace("__IMGS__", j(imgs))
                .replace("__CFG__", j(cfg)).replace("__BASE__", j(resc)))
    out = out or os.path.join(res, "Painel_ICG.html")
    open(out, "w", encoding="utf-8").write(html)
    print("Painel:", out, f"{os.path.getsize(out) / 1e3:.0f} kB")





# HTML template of the panel (kept inside this file so the repository is Python only)
TEMPLATE = r'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel ICG 2026</title>
<style>
:root{
  --bg:#f6f5f1; --surface:#ffffff; --ink:#1d2329; --muted:#5d6670; --line:#e1ded6;
  --accent:#b3471d; --accent-soft:#f6e3d8; --c24:#8a97a6; --c25:#d08a4a; --c26:#b3471d;
  --good:#2f7d4f; --code:#f1efe9;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --bg:#15181b; --surface:#1e2226; --ink:#e8e6e1; --muted:#9aa3ac; --line:#30363c;
    --accent:#e8875a; --accent-soft:#3a2a22; --c24:#7d8a99; --c25:#c98f5c; --c26:#e8875a;
    --good:#6cc28e; --code:#262b30;
  }
}
:root[data-theme="dark"]{
  --bg:#15181b; --surface:#1e2226; --ink:#e8e6e1; --muted:#9aa3ac; --line:#30363c;
  --accent:#e8875a; --accent-soft:#3a2a22; --c24:#7d8a99; --c25:#c98f5c; --c26:#e8875a;
  --good:#6cc28e; --code:#262b30;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:24px 16px 64px}
header h1{font-size:1.6rem;margin:0 0 4px;letter-spacing:-.01em}
header p{margin:0;color:var(--muted)}
nav{display:flex;gap:4px;flex-wrap:wrap;margin:20px 0 18px;border-bottom:1px solid var(--line)}
nav button{background:none;border:0;border-bottom:2px solid transparent;color:var(--muted);padding:8px 12px;font:inherit;cursor:pointer}
nav button[aria-selected="true"]{color:var(--ink);border-bottom-color:var(--accent);font-weight:600}
section{display:none} section.on{display:block}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:16px}
.card h2{font-size:1.05rem;margin:0 0 10px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:16px}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px}
.kpi .l{color:var(--muted);font-size:.82rem}
.kpi .v{font-size:1.6rem;font-weight:650;font-variant-numeric:tabular-nums}
.kpi .s{font-size:.82rem;color:var(--muted)}
.kpi .s b{color:var(--good)}
.tbl{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.9rem}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--muted);font-weight:600;cursor:default}
th.sort{cursor:pointer} th.sort:hover{color:var(--ink)}
.pos{color:var(--good)}
.legend{display:flex;gap:14px;font-size:.85rem;color:var(--muted);margin-bottom:6px;flex-wrap:wrap}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
svg text{fill:var(--muted);font-size:11px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
select,input[type=text],input[type=number]{background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px 8px;font:inherit;max-width:100%}
input.path{flex:1;min-width:220px}
button.btn{background:var(--accent);color:#fff;border:0;border-radius:6px;padding:7px 14px;font:inherit;cursor:pointer}
button.ghost{background:none;color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px 12px;font:inherit;cursor:pointer}
img.map{width:100%;height:auto;border-radius:8px;background:#fff}
pre{background:var(--code);border-radius:8px;padding:12px;overflow:auto;max-height:420px;font-size:.8rem}
code{background:var(--code);padding:1px 5px;border-radius:4px;font-size:.88em}
.note{color:var(--muted);font-size:.87rem}
.list li{margin-bottom:4px}
.added{font-size:.85rem;margin:6px 0 0;padding-left:18px}
ol li{margin-bottom:8px}
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1 id="titulo">Índice de Conhecimento Geocientífico</h1>
  <p>Evolução em relação ao ano base 2024 (limiares fixos) · 2024 e 2025 são anos fixos · <span id="gerado"></span></p>
</header>
<nav role="tablist">
  <button role="tab" data-t="res" aria-selected="true">Resultados</button>
  <button role="tab" data-t="map">Mapas</button>
  <button role="tab" data-t="reg">UF e províncias</button>
  <button role="tab" data-t="upd">Atualizar (novo ano)</button>
  <button role="tab" data-t="how">Como usar</button>
</nav>

<section id="res" class="on">
  <div class="kpis" id="kpis"></div>
  <div class="card"><h2>Média dos índices (escala 1–10)</h2><div class="tbl"><table id="tMed"></table></div></div>
  <div class="card"><h2>Distribuição das classes do ICG (% do território)</h2>
    <div class="legend" id="legCls"></div>
    <div id="chartCls"></div></div>
  <div class="card"><h2>Área com aumento por índice</h2><div class="tbl"><table id="tGan"></table></div>
    <p class="note">Nenhum pixel regrediu: a regra de não regressão mantém cada índice ≥ ao do ano anterior.</p></div>
</section>

<section id="map">
  <div class="card">
    <div class="row"><label for="selMap">Índice</label><select id="selMap"></select></div>
    <img class="map" id="imgMap" alt="Mapa comparativo">
  </div>
</section>

<section id="reg">
  <div class="card">
    <div class="row">
      <select id="selZona"><option value="UF">Unidades da Federação</option><option value="Provincias_minerais">Províncias minerais</option></select>
      <input type="text" id="busca" placeholder="Filtrar por nome">
    </div>
    <div class="tbl"><table id="tZona"></table></div>
    <p class="note">Clique nos cabeçalhos para ordenar.</p>
  </div>
</section>

<section id="upd">
  <div class="card">
    <h2>Assistente de configuração do próximo ano</h2>
    <p class="note">Monta o arquivo <code>icg_AAAA.json</code> a partir da configuração de 2026. O ano base 2024 é mantido: os limiares de reescala não mudam, e o ano anterior entra como piso (não regressão). O cálculo roda localmente no ArcGIS Pro.</p>
    <div class="row"><label for="ano">Ano</label><input type="number" id="ano" value="2027" min="2027" style="width:100px">
      <label for="pastaAnt">Saída do ano anterior</label><input type="text" class="path" id="pastaAnt"></div>
    <div class="row"><label for="pastaNova">Saída do novo ano</label><input type="text" class="path" id="pastaNova"></div>
  </div>
  <div class="card">
    <h2>Dados novos do ano</h2>
    <p class="note">Informe o caminho de cada shapefile novo. Use <code>${BASE}</code> para a pasta ICG BR.</p>
    <div class="row">
      <select id="tipo">
        <option value="ige">IGE — carta geológica (classe fixa)</option>
        <option value="igeEsc">IGE — base de cartas com campo ESCALA</option>
        <option value="irm">IRM — entregas DEREM (campo ICG)</option>
        <option value="igq">IGQ — pontos de geoquímica</option>
        <option value="aero">IGF — aerolevantamentos (ESP_LV_M)</option>
        <option value="grav">IGF — estações gravimétricas</option>
        <option value="mt">IGF — pontos magnetotelúricos</option>
      </select>
      <select id="classe"><option>25_50K</option><option selected>100K</option><option>250K</option><option>500K</option><option>1M</option></select>
    </div>
    <div class="row"><input type="text" class="path" id="novoPath" placeholder="${BASE}/ICG_2027/DADOS 2027/..."><button class="ghost" id="add">Adicionar</button></div>
    <ul class="added" id="lista"></ul>
  </div>
  <div class="card">
    <div class="row"><button class="btn" id="copiar">Copiar JSON</button><span class="note" id="msg"></span></div>
    <pre id="saidaJson"></pre>
    <p class="note">Salve o conteúdo como <code>ICG_Calculator_2026\configs\icg_AAAA.json</code> e rode pelo aplicativo ou pela linha de comando.</p>
  </div>
</section>

<section id="how">
  <div class="card">
    <h2>Como usar a ferramenta</h2>
    <ol>
      <li><b>Instalar:</b> descompacte <code>ICG_Calculator_2026_app.zip</code> em qualquer pasta. Requer ArcGIS Pro 3.x com Spatial Analyst. Ajuste <code>base_dados</code> nas configs se a pasta ICG BR estiver em outro lugar.</li>
      <li><b>Abrir o aplicativo:</b> dê dois cliques em <code>Abrir_ICG_Calculator.bat</code>. Escolha a config, marque os índices e clique em <b>Rodar</b>.</li>
      <li><b>Atualização automática por ZIP (recomendado):</b> no aplicativo, clique em <b>Atualizar a partir de ZIP…</b>, escolha o ZIP com uma subpasta por ano (<code>2026/</code>, <code>2027/</code>…) e, dentro de cada ano, as subpastas <code>IGE</code>, <code>IIG</code>, <code>IRM</code>, <code>IGQ</code>, <code>IGF/AERO</code>, <code>IGF/GRAV</code>, <code>IGF/MT</code>, <code>IGF/SISMICA_2D</code>, <code>IGF/SISMICA_3D</code>, <code>IGF/HIPER</code>. A ferramenta calcula todos os anos em sequência, a partir do 2025 fixo, e gera a planilha, o texto, os mapas e este painel. Domínio sem dado no ano = igual ao ano anterior. Pastas de 2024 e 2025 no ZIP são ignoradas.</li>
      <li><b>Novo ano (manual):</b> no aplicativo, escolha a config do último ano e clique em <b>Novo ano a partir desta config…</b>, ou use a aba <i>Atualizar</i> desta página. Inclua os shapefiles novos e rode.</li>
      <li><b>Validar:</b> o botão <b>Validar</b> compara pixel a pixel com uma pasta de referência (ex.: reprodução exata de 2024).</li>
      <li><b>Relatório:</b> o botão <b>Relatório</b> gera a planilha comparativa, o texto, os mapas e os dados deste painel.</li>
      <li><b>No ArcGIS Pro:</b> adicione <code>ICG_Calculator.pyt</code> pelo Catálogo (Gerar, Validar, Relatório).</li>
      <li><b>Linha de comando:</b> <code>python run_icg.py configs\icg_2027.json</code> e <code>python relatorio.py configs\relatorio_2027.json</code>, usando o Python do ArcGIS Pro.</li>
    </ol>
    <h2 style="margin-top:18px">Compartilhar este painel</h2>
    <ul class="list">
      <li>Este painel é um <b>único arquivo HTML</b> (<code>Painel_ICG.html</code>) com dados e mapas embutidos. Funciona sem internet em qualquer navegador, inclusive no celular.</li>
      <li>Para enviar a quem não usa Claude: mande o arquivo por e-mail ou Teams, ou coloque numa pasta do OneDrive ou SharePoint. Quem receber deve baixar o arquivo e abrir com dois cliques.</li>
      <li>Para ter um link web: publique o arquivo num servidor da instituição (intranet ou portal), no GitHub Pages ou em outro serviço de páginas estáticas.</li>
      <li>Para ter uma versão estática: use Imprimir › Salvar como PDF no navegador.</li>
    </ul>
    <p class="note">Regras fixas: ano base 2024; valores acima do teto de 2024 = 10; um pixel com 10 em 2024 continua 10; nenhum índice regride em relação ao ano anterior.</p>
  </div>
</section>
</div>

<script>
const D = __DATA__;
const IMG = __IMGS__;
const CFG = __CFG__;
const BASE_RESC = __BASE__;
const fmt = (v,d=2)=> (v==null||isNaN(v))?'–':Number(v).toLocaleString('pt-BR',{minimumFractionDigits:d,maximumFractionDigits:d});
const anos = D.anos;
document.getElementById('gerado').textContent = 'gerado em ' + new Date(D.gerado_em).toLocaleDateString('pt-BR');

// tabs
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('nav button').forEach(x=>x.setAttribute('aria-selected',x===b));
  document.querySelectorAll('section').forEach(s=>s.classList.toggle('on',s.id===b.dataset.t));
});

// KPIs
const m = D.medias.ICG, a0=anos[0], a1=anos[anos.length-2], a2=anos[anos.length-1];
document.getElementById('titulo').textContent='Índice de Conhecimento Geocientífico — '+a2;
const COR=anos.map((_,j)=> j===anos.length-1?'var(--c26)':(j===anos.length-2?'var(--c25)':'var(--c24)'));
const OPA=anos.map((_,j)=> j>=anos.length-2?1:0.45+0.55*j/Math.max(1,anos.length-2));
document.getElementById('legCls').innerHTML=anos.map((a,j)=>`<span><i style="background:${COR[j]};opacity:${OPA[j]}"></i>${a}</span>`).join('');
const gIcg = D.ganho.find(g=>g['Índice']==='ICG' && g['Período'].endsWith(a2));
const k = [
  ['ICG médio '+a2, fmt(m[a2]), `<b>+${fmt(m[a2]-m[a0])}</b> desde ${a0} (${fmt(m[a0])})`],
  ['ICG médio '+a1, fmt(m[a1]), `+${fmt(m[a1]-m[a0])} desde ${a0}`],
  ['Classes 6–10 em '+a2, fmt(D.pct_6_10[a2],1)+'%', `${fmt(D.pct_6_10[a0],1)}% em ${a0}`],
  ['Área com ganho em '+a2, (gIcg?fmt(gIcg['Área com aumento (km²)']/1e6,2):'–')+' mi km²', gIcg?fmt(gIcg['% do território'],1)+'% do território':''],
];
document.getElementById('kpis').innerHTML = k.map(([l,v,s])=>`<div class="kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s}</div></div>`).join('');

// médias
const IND = ['ICG','IGE','IGF','IGQ','IIG','IRM'];
document.getElementById('tMed').innerHTML = `<tr><th>Índice</th>${anos.map(a=>`<th>${a}</th>`).join('')}<th>Δ ${a0}→${a2}</th><th>Δ ${a1}→${a2}</th></tr>` +
  IND.map(i=>{const r=D.medias[i];const d1=r[a2]-r[a0],d2=r[a2]-r[a1];
    return `<tr><td>${i==='ICG'?'<b>ICG</b>':i}</td>${anos.map(a=>`<td>${fmt(r[a])}</td>`).join('')}<td class="${d1>0.005?'pos':''}">${d1>0.005?'+':''}${fmt(d1)}</td><td class="${d2>0.005?'pos':''}">${d2>0.005?'+':''}${fmt(d2)}</td></tr>`}).join('');

// classes chart
(function(){
  const W=720,H=240,pl=34,pb=24,pt=8, n=10, gw=(W-pl)/n, bw=gw/(anos.length+1);
  const pct = a => { const c=D.classes_icg[a]; const t=D.pixels_total; return Array.from({length:10},(_,i)=>{const v=Array.isArray(c)?(c[i]||0):(c[String(i+1)]||0); return 100*v/t;}); };
  const P = anos.map(pct); const mx = Math.ceil(Math.max(...P.flat())/5)*5;
  const y = v => pt + (H-pt-pb)*(1-v/mx);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Distribuição das classes do ICG">`;
  for(let t=0;t<=mx;t+=5){ s+=`<line x1="${pl}" x2="${W}" y1="${y(t)}" y2="${y(t)}" stroke="var(--line)"/><text x="${pl-6}" y="${y(t)+4}" text-anchor="end">${t}</text>`; }
  for(let i=0;i<n;i++){
    P.forEach((p,j)=>{ const x=pl+i*gw+bw*0.5+j*bw; s+=`<rect x="${x}" y="${y(p[i])}" width="${bw-2}" height="${y(0)-y(p[i])}" fill="${COR[j]}" fill-opacity="${OPA[j]}" rx="2"><title>Classe ${i+1} · ${anos[j]}: ${fmt(p[i])}%</title></rect>`; });
    s+=`<text x="${pl+i*gw+gw/2}" y="${H-6}" text-anchor="middle">${i+1}</text>`;
  }
  document.getElementById('chartCls').innerHTML = s+'</svg>';
})();

// ganhos
document.getElementById('tGan').innerHTML = `<tr><th>Índice</th><th>Período</th><th>Área com aumento (km²)</th><th>% território</th><th>Aumento médio</th></tr>` +
  D.ganho.map(g=>`<tr><td>${g['Índice']}</td><td>${g['Período']}</td><td>${fmt(g['Área com aumento (km²)'],0)}</td><td>${fmt(g['% do território'])}</td><td>${g['Pixels com aumento']?'+'+fmt(g['Aumento médio onde houve ganho']):'–'}</td></tr>`).join('');

// mapas
const selMap=document.getElementById('selMap');
const nomes={ICG:'ICG (classes)',IGE:'IGE',IGF:'IGF',IGQ:'IGQ',IIG:'IIG',IRM:'IRM',ganho:'Ganho de classe do ICG'};
Object.keys(IMG).forEach(k=>selMap.add(new Option(nomes[k]||k,k)));
const showMap=()=>document.getElementById('imgMap').src=IMG[selMap.value];
selMap.onchange=showMap; showMap();

// zonas
let sortKey=null, sortDir=-1;
function drawZona(){
  const z=document.getElementById('selZona').value, q=document.getElementById('busca').value.toLowerCase();
  const rows=D.zonas[z]; const nameKey=Object.keys(rows[0])[0];
  const cols=[nameKey,'Área (km²)',...anos.map(a=>'ICG médio '+a),...anos.map(a=>'% classes 6-10 '+a),`Δ ICG ${a0}→${a2}`,`Δ ICG ${a1}→${a2}`];
  let r=rows.filter(x=>String(x[nameKey]).toLowerCase().includes(q));
  const sk=sortKey&&cols.includes(sortKey)?sortKey:`Δ ICG ${a0}→${a2}`;
  r=[...r].sort((A,B)=> typeof A[sk]==='string'? sortDir*-1*A[sk].localeCompare(B[sk]) : sortDir*(A[sk]-B[sk]));
  document.getElementById('tZona').innerHTML=`<tr>${cols.map(c=>`<th class="sort" data-k="${c}">${c.replace('% classes 6-10','% cl. 6–10')}${c===sk?(sortDir<0?' ↓':' ↑'):''}</th>`).join('')}</tr>`+
    r.map(x=>`<tr>${cols.map((c,i)=>`<td class="${c.startsWith('Δ')&&x[c]>0.005?'pos':''}">${i===0?x[c]:fmt(x[c],c.startsWith('Área')?0:(c.startsWith('%')?1:2))}</td>`).join('')}</tr>`).join('');
  document.querySelectorAll('#tZona th').forEach(th=>th.onclick=()=>{ if(sortKey===th.dataset.k) sortDir*=-1; else {sortKey=th.dataset.k; sortDir=-1;} drawZona(); });
}
document.getElementById('selZona').onchange=()=>{sortKey=null;drawZona()};
document.getElementById('busca').oninput=drawZona; drawZona();

// assistente
const novos=[];
const anoEl=document.getElementById('ano'), antEl=document.getElementById('pastaAnt'), novaEl=document.getElementById('pastaNova');
antEl.value=CFG.saida;
function sugerirSaida(){ const a=+anoEl.value; novaEl.value=CFG.saida.replace(/ICG_\d{4}$/,'ICG_'+a); }
sugerirSaida();
anoEl.oninput=()=>{sugerirSaida();gerar()}; antEl.oninput=gerar; novaEl.oninput=gerar;
document.getElementById('tipo').onchange=e=>document.getElementById('classe').style.display=e.target.value==='ige'?'':'none';
const ROT={ige:'IGE',igeEsc:'IGE (ESCALA)',irm:'IRM',igq:'IGQ',aero:'Aero',grav:'Gravimetria',mt:'MT'};
document.getElementById('add').onclick=()=>{
  const p=document.getElementById('novoPath').value.trim(); if(!p) return;
  novos.push({tipo:document.getElementById('tipo').value,classe:document.getElementById('classe').value,path:p.replace(/\\/g,'/')});
  document.getElementById('novoPath').value=''; gerar();
};
function gerar(){
  const ano=+anoEl.value, suf=String(ano).slice(-2), ant=antEl.value.trim(), sa=String(CFG.ano).slice(-2);
  const c=JSON.parse(JSON.stringify(CFG));
  const sufAnt = String(ano-1).slice(-2);
  c._descricao=`ICG ${ano} - gerado pelo assistente online a partir da config ${CFG.ano}. Ano base 2024 (limiares fixos); nao regressao em relacao a ${ano-1}.`;
  c.ano=ano; c.sufixo=suf; c.saida=novaEl.value.trim(); c.nao_regressao=true;
  c.anterior={}; ['IGE','IIG','IGF','IGQ','IRM','ICG'].forEach(i=>c.anterior[i]=`${ant}/${i.toLowerCase()}_${sufAnt}_resc.tif`);
  ['IGE','IIG','IRM','IGQ','IGF','ICG'].forEach(i=>{ if(c[i]) c[i].reescala=BASE_RESC[i]; });
  const mapaEsc={"25000":"25_50K","50000":"25_50K","100000":"100K","250000":"250K","500000":"500K","1000000":"1M"};
  novos.forEach(n=>{
    if(n.tipo==='ige') c.IGE.fontes.push({path:n.path,classe:n.classe});
    if(n.tipo==='igeEsc') c.IGE.fontes.push({path:n.path,campo:'ESCALA',mapa:mapaEsc});
    if(n.tipo==='irm') c.IRM.fontes.push({path:n.path,campo:'ICG'});
    if(n.tipo==='igq') c.IGQ.pontos_novos.fontes.push({path:n.path});
    if(n.tipo==='aero') c.IGF.aero.fontes.push({path:n.path});
    if(n.tipo==='grav') c.IGF.grav.pontos_novos.fontes.push({path:n.path});
    if(n.tipo==='mt') c.IGF.sismica_hiper_mt.mt.pontos.push({path:n.path});
  });
  document.getElementById('lista').innerHTML=novos.map((n,i)=>`<li>${ROT[n.tipo]}${n.tipo==='ige'?' '+n.classe:''}: ${n.path.replace(/</g,'&lt;')} <button class="ghost" data-i="${i}" style="padding:0 6px">×</button></li>`).join('');
  document.querySelectorAll('#lista button').forEach(b=>b.onclick=()=>{novos.splice(+b.dataset.i,1);gerar();});
  document.getElementById('saidaJson').textContent=JSON.stringify(c,null,2);
}
gerar();
{const h=location.hash.slice(1); const b=document.querySelector(`nav button[data-t="${h}"]`); if(b) b.click();}
document.getElementById('copiar').onclick=async()=>{
  const t=document.getElementById('saidaJson').textContent, msg=document.getElementById('msg');
  try{ await navigator.clipboard.writeText(t); msg.textContent='Copiado.'; }
  catch(e){ const r=document.createRange(); r.selectNodeContents(document.getElementById('saidaJson')); const s=getSelection(); s.removeAllRanges(); s.addRange(r); msg.textContent='Texto selecionado: use Ctrl+C.'; }
};
</script>
</body>
</html>
'''

if __name__ == "__main__":
    main(*sys.argv[1:])
