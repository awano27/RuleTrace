'use strict'
const $=s=>document.querySelector(s)
const paths={
 board:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 tests:'M4 5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z M8 9l1.5 1.5 3-3 M15 9h2 M8 15l1.5 1.5 3-3 M15 15h2',
 clock:'M3 12a9 9 0 1 0 3-6.7L3 8 M3 3v5h5 M12 7v5l3 2',
 code:'M7 7l-5 5 5 5 M17 7l5 5-5 5 M14 4l-4 16',
 plug:'M14 4l6 6 M17 7l4-4 M12 6l-2 2a5 5 0 0 0 6 6l2-2 M3 21l5-5 M5 13l6 6 M8 10l-3 3 M14 16l-3 3',
 help:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0 M9 9a3 3 0 0 1 6 0c0 2-3 2-3 4 M12 17h.01',
 pc:'M2 5q0-1 1-1h18q1 0 1 1v11q0 1-1 1H3q-1 0-1-1z M12 17v4 M8 21h8',
 folder:'M3 6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2z M3 10h18',
 arrow:'M9 6l6 6-6 6', down:'M6 9l6 6 6-6',plus:'M5 12h14 M12 5v14',
 play:'M6 4v16l13-8z',close:'M6 6l12 12 M6 18L18 6',upload:'M12 16V3 M7 8l5-5 5 5 M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4',
 edit:'M4 16l12-12q1-1 2 0l2 2q1 1 0 2L8 20l-5 1z M14 6l4 4',
 alarm:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v6 M12 17h.01',
 check:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M8 12l3 3 5-6',
 calendar:'M3 7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M7 3v4 M17 3v4 M3 10h18 M8 15h.5 M12 15h.5',
 menu:'M3 6h18 M3 12h18 M3 18h18',
 note:'M5 4q0-1 1-1h8l5 5v12q0 1-1 1H6q-1 0-1-1z M14 3v6h5 M9 13h6 M9 17h4',
 package:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5',
 card:'M2 7a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z M2 10h20 M6 15h3',
 save:'M12 3v13 M7 11l5 5 5-5 M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4',
 copy:'M9 9h12v12H9z M5 15H3V3h12v2',
 diff:'M4 6h3c5 0 5 12 10 12h4 M18 15l3 3-3 3 M4 18h3c5 0 5-12 10-12h4 M18 3l3 3-3 3',
 list:'M8 6h13 M8 12h13 M8 18h13 M3 6h.1 M3 12h.1 M3 18h.1',
 database:'M3 5c0-4 18-4 18 0s-18 4-18 0v14c0 4 18 4 18 0V5 M3 12c0 4 18 4 18 0',
 restore:'M3 9a9 9 0 1 1 .5 7 M3 4v6h6',
 right:'M4 12h16 M14 6l6 6-6 6', branch:'M8 6a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M8 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M5.5 8.5v7M8 18c10 0 10-4 10-9 M20.5 6a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
 trash:'M3 6h18 M10 3h4 M5 6l1 15h12l1-15 M10 10v7 M14 10v7'
}
const I=k=>k?`<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[k]}"/></svg>`:''
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const button=(act,text,icon,css='btn')=>`<button data-act="${esc(act)}" class="${css}">${I(icon)}${esc(text)}</button>`
const square=(act,icon,title)=>`<button data-act="${act}" title="${title}" aria-label="${title}" class="square">${I(icon)}</button>`
const badge=(text,style='',ic='')=>`<span class="chip ${style}">${I(ic)}${esc(text)}</span>`
const box=(key)=>`<span class="iconbox">${I(key)}</span>`
const yen=n=>'¥'+n.toLocaleString('ja-JP')
let sources,pages,stateNames,probeNames,fields
function refreshLabels(){
 sources={workiq:'Work IQ',graph:T('Teams 会議'),manual:T('会議メモ'),sample:T('サンプル')}
 pages={board:['board',T('検証ボード')],lab:['branch',T('カスタムルール')],tests:['tests',T('テスト一覧')],history:['clock',T('実行履歴')],sql:['code',T('SQL エディター')],copilot:['plug',T('Copilot 連携')],kit:['check',T('社内確認キット')]}
 stateNames={same:T('差なし'),unknown:T('未検証'),review:T('要確認')}
 probeNames={base:T('基本例'),number:T('同じ店舗で異なる注文番号'),amount:T('異なる決済金額'),alternate:T('別の店舗・番号と決済順'),time:T('期限から離れた時刻'),
 small:T('少額の決済（900円）'),lower:T('999円と1,000円'),upper:T('1,001円と100万円'),boundary:T('SQLの境界例')}
 fields={payment:T('決済金額'),order:T('注文金額'),minutes:T('予約までの時間')}
}
refreshLabels()


const D=$('#dialog'),M=$('#main')
const offline=typeof portableEngine!=='undefined'
let cfg,opts,view='board',res,sqlOverride,segment='both',tab='all',runId=0,noticeId,imported=[],historyRows=[],meetingText='',sqlText=''
let saved=[],storageKey
let picked=false,selectedNote='',activeIndex=-1
const isOrder=()=>opts.kind==='orders'
const title=o=>o.kind==='orders'?T('注文と決済の照合'):T('キャンセル料の判定')
function describe(o){
 if(o.pairs)return T('指定した組　')+[...o.pairs].map((v,i)=>'O'+(i+1)+' → '+(v==='0'?T('対応なし'):'P'+v)).join(T('、'))
 if(o.kind==='orders'){
  const store=o.rule==='order'?T('注文店舗'):T('受取店舗')
  return L(`決済は${store}と注文番号で照合する。`,`Match payments by the ${store} and order number.`)
 }
 const inclusive=o.rule==='inclusive'
 return L(`予約の${o.hours}時間前${inclusive?'まで':'より前は'}無料。それ以降のキャンセル料は${o.fee}%。`,
   `Cancellations are free ${inclusive?'at least':'more than'} ${o.hours} hours before the booking, otherwise ${o.fee}%.`)
}
const clock=()=>new Date().toLocaleTimeString('ja-JP',{hour12:false})
const api=async(route,body={})=>{
 if(offline)return portableEngine.api(route,body)
 const response=await fetch('/api/'+route,{method:'POST',headers:{'Content-Type':'application/json','X-Ruletrace':$('meta[name=token]').content},body:JSON.stringify(body)})
 if(!response.ok)throw new Error(T('ローカル接続を確認し、ページを更新してください。'))
 return response.json()
}
function toast(s){const e=$('#toast');e.textContent=s;e.classList.add('show');clearTimeout(noticeId);noticeId=setTimeout(()=>e.classList.remove('show'),3500)}
function modal(h,body,actions=''){
 D.innerHTML=`<div class="bar"><h2 id="dt">${esc(h)}</h2>${square('close','close',T('閉じる'))}</div><div class="body">${body}<div id="dialogError" role="alert" class="error"></div></div>${actions?`<div class="dfoot">${actions}</div>`:''}`
 D.setAttribute('aria-labelledby','dt')
 if(!D.open)D.showModal()
 D.scrollTop=0
}
function close(){
 meetingText='';imported=[];activeIndex=-1
 delete D.ruleOptions;delete D.mapDefs
 D.close();D.replaceChildren()
}
function error(err){
 const message=localMessage(err.message)
 if(D.open&&$('#dialogError'))$('#dialogError').textContent=message
 else if(view==='lab'&&$('#labError'))$('#labError').textContent=message
 else toast(message)
}
function nav(){
 const links=keys=>keys.map(k=>`<button data-act="nav:${k}" class="${view===k?'active':''}" ${view===k?'aria-current="page"':''}>${I(pages[k][0])}${pages[k][1]}${k==='tests'&&saved.length?`<small>${saved.length}</small>`:''}</button>`).join('')
 $('#rail').innerHTML=`<div class="brand"><img src="/mark.svg" alt="">RuleTrace</div>
 <div class="section">${T("ワークスペース")}</div><nav class="nav">${links(['board','lab','tests','history'])}</nav>
 <div class="section">${T("開発ツール")}</div><nav class="nav">${links(offline?['sql','copilot','kit']:['sql','copilot'])}</nav>
 <div class="lower">${button('help',T('使い方'),'help','')}<div class="device">${box('pc')}<div><b>${T("ローカル環境")}</b><small>RuleTrace v${cfg.version}</small></div></div></div>`
 $('#top').innerHTML=`<div class="crumb"><button class="menu square" data-act="menu" aria-label="${T("メニュー")}">${I('menu')}</button><span class="proj inline">${I(offline?'pc':'folder')}${offline?T('インストール不要版'):cfg.targets.orders===samplePath?T('サンプルプロジェクト'):T('ローカルプロジェクト')}</span><span class="chev">${I('arrow')}</span><strong>${pages[view][1]}</strong></div>
 <div class="actions"><div class="connection"><i class="dot"></i>${offline?T('端末内で処理'):T('ローカル接続')}</div><span class="divider"></span><button class="lang" data-act="lang" aria-label="${L('Switch to English','日本語に切り替える')}">${L('EN','日本語')}</button>${button('import',offline?T('M365 から取り込む'):T('会議を取り込む'),'plus','btn primary')}</div>`
 document.title=pages[view][1]+' — RuleTrace'
}
const samplePath='ruletrace/samples/orders.sql'
async function run(show=true){
 $('#toast').classList.remove('show')
 let id=++runId
 const req={options:opts};if(sqlOverride!=null)req.sql=sqlOverride
 if(offline){
  res={state:'unknown',message:T('現在の条件で検証しています。'),when:'—'}
  M.innerHTML=`<div class="loading" role="status">${T("架空データで検証中…")}</div>`
  M.inert=true
 }
 let r
 try{r=await api('inspect',req)}catch(e){r={state:'unknown',message:e.message}}
 if(id!==runId)return false
 if(offline)M.inert=false
 if(!offline&&r.message&&sqlOverride!=null&&!r.suggested&&res?.suggested)r.suggested=res.suggested
 res={...r,when:clock()}
 tab='all';segment='both'
 historyRows.unshift({time:res.when,opts:{...opts},ok:r.allMatch,msg:r.message,where:sqlOverride!=null?'入力SQL':offline?'見本SQL':'ファイル',diff:r.diff,probes:r.probes,skipped:r.skipped,partial:r.analysis?.partial||r.analysis?.truncated,sql:r.sql})
 historyRows=historyRows.slice(0,50)
 render()
 if(show)toast(localMessage(r.message)||T('検証を実行しました'))
 return true
}
function render(){
 nav()
 if(view==='board')board()
 if(view==='lab')lab.render()
 if(view==='tests'||view==='history')listing()
 if(view==='sql')editor()
 if(view==='copilot')copilot()
 if(view==='kit'&&offline)companyKit.show()
}
function table(headers,rows){
 return `<div class="tablewrap"><table><thead><tr>${headers.map(v=>`<th>${esc(v)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`
}
function node(row,side){
 const [id,store,pickup,no,amount]=row,pay=side==='pay'
 return `<div class="node ${side}">${box(pay?'card':'package')}<div class="inner">
 <div class="line1"><span>${pay?T('決済'):T('注文')} ${esc(id)}</span><b>${yen(pay?no:amount)}</b></div>
 <div class="line2">${pay?`${T("決済店舗 ")}${esc(store)}${T("店")}`:`${T("注文 ")}${esc(store)}${T("店 &nbsp;·&nbsp; 受取 ")}${esc(pickup)}${T("店")}`}</div>
 </div><span class="port"></span></div>`
}
function diagram(){
 const r=res,f=r.fixture
 const bad=!r.diff.ok
 const draw=(rows,expect)=>rows.map(([oid,pid,amount])=>{
   const i=f.orders.findIndex(o=>o[0]===oid),j=f.payments.findIndex(p=>p[0]===pid)
   if(i<0||j<0)return ''
   const y=37.5+i*99,z=37.5+j*99
   const good=r.expected.some(e=>e[0]===oid&&e[1]===pid&&e[2]===amount)
   const color=expect?'#546cf5':good?'#0caa87':'#ee6373'
   return `<path d="M0 ${y} C 122 ${y}, 158 ${z}, 280 ${z}" stroke="${color}" ${expect?'stroke-dasharray="6 6"':''}/>`
 }).join('')
 const cross=r.actual.some(([o,p])=>o==='O1'&&p==='P2')&&r.actual.some(([o,p])=>o==='O2'&&p==='P1')
 const mismatch=r.expected.filter(e=>!r.actual.some(a=>JSON.stringify(e)===JSON.stringify(a))).length
 const count=mismatch||r.diff.extra
 const charge=r.actual.reduce((v,row)=>v+row[2],0),expected=r.expected.reduce((v,row)=>v+row[2],0)
 const match=r.actual.length===r.expected.length&&charge===expected
 return `<section class="panel"><div class="bar"><div class="inline"><h2>${T("データの対応関係")}</h2>${bad?badge(T('基本例で')+count+T('件の差異'),'red','alarm'):badge(T('基本例'))}</div>
 <div class="switch" role="group" aria-label="${T("表示する線")}">${[['both',T('比較')],['actual',T('現行SQL')],['expected',T('期待値')]].map(([key,l])=>`<button data-act="segment:${key}" class="${key===segment?'on':''}" aria-pressed="${key===segment}">${l}</button>`).join('')}</div></div>
 <div class="canvas"><div class="map">
 <div><div class="branchlabel">${T("注文データ")}<small>orders</small></div>${f.orders.map(x=>node(x,'order')).join('')}</div>
 <div class="wires" aria-hidden="true"><svg viewBox="0 0 280 174" preserveAspectRatio="none">
 ${segment!=='actual'?draw(r.expected,true):''}${segment!=='expected'?draw(r.actual,false):''}</svg>
 ${bad&&segment!=='expected'&&cross?`<div class="xpoint">${I('close')}</div>`:''}</div>
 <div><div class="branchlabel">${T("決済データ")}<small>payments</small></div>${f.payments.map(x=>node(x,'pay')).join('')}</div></div></div>
 <div class="spread foot"><div class="legend">${segment!=='actual'?`<span><i class="key expect"></i>${T("期待する対応")}</span>`:''}${segment!=='expected'?`<span><i class="key ${bad?'':'good'}"></i>${T("現行SQLの対応")}</span>`:''}</div>
 <div class="summary ${match?r.allMatch?'':'neutral':'bad'}">${I(match?r.allMatch?'check':'database':'alarm')}${match?T('基本例の件数・合計金額は一致'):T('件数または合計金額に差異')}<b>${r.actual.length}${T("件&ensp;")}${yen(charge)}</b></div></div></section>`
}

const pointValue=(field,value)=>field==='minutes'?value.toLocaleString('ja-JP')+T('分'):yen(value)
const pointLabel=p=>fields[p.field]+' '+pointValue(p.field,p.value)
const boundaryRows=()=>res.probes?.filter(p=>p.point)||[]
const newFailures=()=>boundaryRows().filter(p=>!p.diff.ok&&!p.pinned)
function boundaryPanel(r){
 const rows=boundaryRows(),a=r.analysis
 if(!a||(!rows.length&&!a.terms.length&&!a.partial))return ''
 const failed=newFailures()
 const summary=a.terms.map(t=>fields[t.field]+' '+t.op+' '+pointValue(t.field,t.limit)).join(T('、'))
 const omitted=a.unavailable.map(pointLabel)
 return `<section class="boundary" aria-label="${T("SQLの境界例")}">
 <div class="spread"><div><h2>${T("境界値の検証")}</h2><div class="meta">${esc(summary||(rows.length?T('保存した値を修正後のSQLで再検証'):T('自動で追加できる境界値がありません')))}</div></div>
 ${failed.length?button('pin',T('差異をテストに残す'),'save','btn mini'):rows.some(p=>p.pinned)?badge(T('保存済み ')+rows.filter(p=>p.pinned).length+T('件')):''}</div>
 <div class="trials">${rows.map((p,i)=>`<button data-act="point:${i}" class="${p.diff.ok?'ok':'miss'}">${I(p.diff.ok?'check':'alarm')}${esc(pointLabel(p.point))}　${p.diff.ok?T('一致'):T('差異')}${p.pinned?T('・保存済み'):''}</button>`).join('')}</div>
 ${omitted.length?`<small>${T("制約により未検証")}　${esc(omitted.join(T('、')))}</small>`:''}
 ${a.truncated?`<small>${T("検出した境界値のうち先頭4件を検証しました。")}</small>`:''}
 ${a.partial?`<small>${T("一部の数式からは境界値を抽出できません。必要な値はカスタムルールで指定してください。")}</small>`:''}
 </section>`
}
function pointChoice(pin){
 const failed=newFailures()
 const saved=opts.points||[]
 if(!failed.length&&!saved.length)return ''
 return `<div class="info">${T("境界例にはSQL由来の数値を含みます。保存先と共有範囲を確認してください。")}</div>
 ${saved.length?`<label class="option"><input type="checkbox" id="keepPoints" checked><span>${T("保存済みの境界例を残す")}<small>${esc(saved.map(pointLabel).join(T('、')))}</small></span></label>`:''}
 ${failed.length?`<label class="option"><input type="checkbox" id="pinPoints" ${pin?'checked':''}><span><b>${T("今回差異が出た境界例を保存")}</b><small>${esc(failed.map(p=>pointLabel(p.point)).join(T('、')))}</small></span></label>`:''}`
}
function saveOptions(){
 const selected={...opts}
 const points=$('#keepPoints')?.checked?[...opts.points]:[]
 if($('#pinPoints')?.checked)points.push(...newFailures().map(p=>p.point))
 if(points.length>24)throw Error(T('保存できる境界例は24件までです。保存済みの例を外して新しいテストにしてください。'))
 if(points.length)selected.points=points
 else delete selected.points
 return selected
}
function applySavedPoints(selected){
 if(!selected.points&&!opts.points)return
 opts=selected
 // Rebuild the comparisons when saved inputs are added or removed.
 return run(false)
}
function sharePoints(){
 return boundaryRows().length?`<label class="option"><input id="sharePoints" type="checkbox"><span><b>${T("境界例の数値を依頼文に含める")}</b><small>${T("SQL由来の金額・分数です。共有してよい値か確認してください。")}</small></span></label>`:''
}
function probeSummary(p){
 const d=p.diff
 const changes=[
  d.amount&&(p.fixture.bookings?T('料率差 '):T('金額差 '))+d.amount+T('件'),
  d.missing&&T('欠落 ')+d.missing+T('件'),d.extra&&T('余分 ')+d.extra+T('件'),d.duplicates&&T('重複 ')+d.duplicates+T('件')
 ].filter(Boolean)
 return `${p.point?pointLabel(p.point):probeNames[p.key]}${T("　期待 ")}${p.expected.length}${T("件 / 実際 ")}${p.rows}${T("件")}${changes.length?T('　')+changes.join(L('・',' · ')):''}`
}
function overall(r){
 const failures=r.probes.filter(p=>!p.diff.ok),count=failures.length+Number(!r.diff.ok)
 const total=1+r.probes.length
 const label=count?L(`全${total}例中${count}例に差異`,`${count} of ${total} differed`):L(`全${total}例で一致`,`All ${total} matched`)
 const detail=!r.diff.ok?T('基本例の期待値とSQLの結果が異なります。'):failures.length?
  T('追加検証で差異　')+probeSummary(failures[0]):T('今回の架空データで比較しました。')
 const skipped=(r.skipped?.length?T('　制約により未検証　')+r.skipped.map(k=>probeNames[k]).join(T('、')):'')+
  (r.analysis?.truncated?T('　5件目以降の比較条件は境界例の生成対象外です。'):'')+
  (r.analysis?.partial?L('　一部の式は境界値を自動検出できません。','  Some expressions could not be analyzed.'):'')
 return `<div class="overall ${count?'failed':skipped?'partial':'matched'}">
 <div role="status">${I(count?'alarm':skipped?'clock':'check')}<strong>${label}</strong><span>${esc(detail+skipped)}</span></div>
 ${r.probes.length?button('probes',T('追加例を見る'),'arrow','quiet'):''}</div>`
}
function probeDetails(r){
 const output=rows=>rows.length?rows.map(row=>esc(row.slice(0,-1).join(' → '))+T('　')+(row.length===2?row[1]+'%':yen(row[2]))).join('<br>'):T('該当なし')
 return r.probes.map(p=>`<details class="probe" ${p.diff.ok&&!r.expand?'':'open'}>
 <summary>${badge(p.diff.ok?T('一致'):T('差異'),p.diff.ok?'':'red',p.diff.ok?'check':'alarm')}${esc(probeSummary(p))}</summary>
 <div class="cols"><div><b>${T("期待値")}</b><br>${output(p.expected)}</div><div><b>${T("SQLの結果")}</b><br>${output(p.actual)}</div></div>
 <details><summary>${T("架空の入力データを見る")}</summary><pre>${esc(JSON.stringify(p.fixture,null,2))}</pre></details></details>`).join('')
}
function cases(){
 const r=res,rows=[]
 const actual=r.actual.slice()
 for(const e of r.expected){
  let at=actual.findIndex(a=>JSON.stringify(a)===JSON.stringify(e))
  const good=at>=0
  if(!good)at=actual.findIndex(a=>a[0]===e[0])
  rows.push({id:e[0],expected:e,actual:at<0?null:actual.splice(at,1)[0],good})
 }
 actual.forEach(a=>rows.push({id:a[0],expected:null,actual:a,good:false}))
 const format=a=>a?isOrder()?`${esc(a[1])} <span class="slash">·</span> ${yen(a[2])}`:a[1]+'%':'—'
 let bad=rows.filter(x=>!x.good).length
 const body=rows.filter(x=>tab==='all'||!x.good).map(({id,expected,actual,good})=>{
   const mins=r.fixture.bookings?.find(x=>x[0]===id)?.[1]
   let who=isOrder()?`${T("注文 ")}${esc(id)}`:mins==null?esc(id):mins===0?T('予約時刻'):Math.floor(mins/60)+T('時間')+(mins%60?L('',' ')+mins%60+T('分'):'')+T('前')
   return `<tr><td><b>${who}</b></td><td>${format(expected)}</td><td class="${good?'':'em'}">${format(actual)}</td><td>${good?badge(T('一致'),'green','check'):badge(!actual?T('欠落'):!expected?T('余分'):T('差異あり'),'red','alarm')}</td></tr>`
 })
 return `<section class="panel"><div class="bar"><h2>${T("基本例の検証結果")}</h2><div class="actions">${button('inputs',T('入力データ'),'database','quiet')}${button('filter',tab==='all'?T('差異のみ表示'):T('すべて表示'),'list','btn mini')}</div></div>
 ${body.length?table([isOrder()?T('対象'):T('キャンセル時点'),T('期待値'),T('現行SQL'),T('比較')],body):r.allMatch?`<div class="empty">${T("差異はありません")}</div>`:''}
 ${r.probes.some(p=>!p.diff.ok)?`<div class="body"><h3>${T("差異が出た追加例")}</h3>${probeDetails({probes:r.probes.filter(p=>!p.diff.ok)})}</div>`:''}
 </section>`
}
function board(){
 const r=res
 M.innerHTML=`<div class="hgroup"><div><div class="heading"><h1>${title(opts)}</h1>${badge(picked?T('条件を選択済み'):T('要確認'),picked?'blue':'warn',picked?'check':'clock')}</div>
 <div class="meta">${I('database')}SQLite<span class="slash">/</span>${esc(sqlOverride==null?(offline?T('見本SQL'):cfg.targets[opts.kind].split('/').pop()):T('入力SQL'))}<span class="slash">/</span>${I('clock')}${T("最終実行")} ${r.when}</div></div>
 <div class="actions">${button('nav:sql',offline?T('SQL を貼り付け'):T('SQL を確認'),'code') }${offline?button('handoff',T('GitHub Copilot に渡す'),'right','btn primary'):button('rerun',T('再検証'),'play','btn primary')}</div></div>
 ${r.diff?overall(r):''}
 <section class="meeting">${box('note')}<div class="text"><div class="kicker">${picked?T('選択した条件'):T('確認前の条件')}　·　${sources[opts.source]}${selectedNote?T('　')+esc(L(selectedNote+'行目','Line '+selectedNote)):''}</div><p>${esc(describe(opts))}</p></div>
 ${button('rules',T('条件を確認'),'edit','quiet')}</section>
 ${boundaryPanel(r)}
 ${r.message?`<div class="panel status"><h3>${stateNames[r.state]||T('未検証')}</h3><p>${esc(localMessage(r.message))}</p></div>`:
 `${isOrder()?diagram():''}${cases()}`}
 <div class="spread bottom-note"><span>${r.state==='same'?T('この制約は保留として保存できます。'):r.message?T('実行できる条件に変更してください。'):offline?(sqlOverride==null?T('見本SQLでの比較です。実際のSQLは「SQL を貼り付け」から確認できます。'):T('貼り付けたSQLを架空データで検証しました。')):T('架空データでの比較です。共有テストの仮承認は端末で行います。')}</span><div class="actions">${r.question?button('question',T('質問を書き出す'),'save','quiet')+button('save',r.state==='same'?T('制約を保存'):T('テストを保存'),'save'):button('rules',T('条件を見直す'),'edit')}</div></div>`
}

function importMeeting(){
 modal(offline?T('M365 Copilot から取り込む'):T('会議を取り込む'),`${offline?portableUI.meetingIntro():`<p>${T("M365 Copilot の要約や Work IQ の決定事項を貼り付けます。原文はこの画面からローカルの解析処理だけに渡します。")}</p>`}
 <label class="field" for="source">${T("取り込み元")}</label><select id="source"><option value="manual">${T("会議メモ・M365 Copilot")}</option><option value="workiq">Work IQ</option><option value="graph">Teams / Microsoft Graph</option></select>
 <div class="spread"><label class="field" for="notes">${T("決定事項・会議要約")}</label>${button('example',T('サンプルを入力'),'','quiet')}</div>
 <textarea id="notes" rows="7" placeholder="${T("例　決済は注文店舗と注文番号で照合する。")}">${esc(meetingText)}</textarea>
 <input id="file" type="file" accept=".txt,.md,.json,.vtt" hidden>
 <div class="spread">${button('file',T('ファイルから読み込む'),'upload','quiet')}<small class="hint">TXT / MD / JSON / VTT</small></div>
 <div class="info">${T("注文と決済の照合、キャンセル期限と料率の2種類に対応。要約の内容が正式決定か確認してください。")}</div>`,button('close',T('キャンセル'))+button('parse',T('候補を抽出'),'right','btn primary'))
 $('#file').onchange=async e=>{
  const file=e.target.files[0];if(!file)return
  if(file.size>1000000)return error(new Error(T('1 MB 以内で指定してください。')))
  $('#notes').value=await file.text()
 }
}
async function extract(){
 const text=$('#notes').value.trim(),source=$('#source').value
 const form=$('#notes')
 const data=await api('meeting',{text,source})
 if(!form.isConnected)return
 const detail={rejected:T('却下・撤回'),pending:T('未決・要確認'),exception:T('否定・例外'),unsupported:T('期限や料率を特定できない条件')}
 const flags=[...new Set((data.issues||[]).map(x=>detail[x.reason]).filter(Boolean))]
 const reason=(data.held?T('否定・例外・複数の条件などを正確に表せないため保留しました。条件を省略せず、元の決定事項を確認してください。'):'')+
  (flags.length?T(' 保留の理由　')+flags.join(T('、')):'')
 if(!data.suggestions?.length)throw new Error(data.message||reason||T('対象の決定事項が見つかりません。注文店舗・受取店舗、またはキャンセルの時間と割合を含めてください。保留中の文は除外します。'))
 imported=data.suggestions
 meetingText=text
 const lines=data.structured?[]:text.split(/\r\n|[\n\r\u0085\u2028\u2029]/)
 modal(T('決定事項の候補'),`<p>${T("原文と候補を照らし合わせ、検証する条件を1件選んでください。")}</p>
 ${data.pending?`<div class="info">${Number(data.pending)} ${T("行を保留しました。")}${reason||T('未確定の記述や見出しが含まれます。')}</div>`:''}
 ${imported.map((o,i)=>{
   const old=saved.some(s=>{const before=s.options??s.opts;return before?.kind===o.kind&&describe(before)!==describe(o)})
   const original=o.line&&lines.length?lines.slice(o.line-1,o.endLine||o.line).join(' '):''
   const assumed=o.kind==='orders'&&original&&!/注文番号|order_no|order (?:number|no)/i.test(original)
   return `<label class="option"><input type="radio" name="pick" value="${i}" ${i===0&&!o.conflict?'checked':''} ${!cfg.targets[o.kind]?'disabled':''}>
    <span>${original?`<small class="original">${T("原文")}　${esc(original)}</small>`:''}<b>${T("候補")}　${esc(describe(o))}</b>
    ${assumed?`<small class="assumption">${T("注文番号も使う想定です。原文に明記がないため確認してください。")}</small>`:''}
    <small>${esc(o.line?o.line+T('行目　'):'')}${!cfg.targets[o.kind]?T('SQL未登録'):o.conflict?T('同じ会議に異なる条件があります'):old?T('保存済みルールと異なります'):T('未承認の候補')}</small></span></label>`
 }).join('')}`,button('import',T('戻る'))+button('choose',T('条件を確認'),'right','btn primary'))
}
function rules(o=opts){
 const order=o.kind==='orders'
 const choices=order?[['order',T('注文店舗'),T('どこで受け取っても、注文を受けた店舗を使う')],['pickup',T('受取店舗'),T('商品を受け取った店舗を使う')]]:
 [['inclusive',T('境界を含めて無料'),T('ちょうど期限にあたる時刻は無料')],['exclusive',T('境界を含めない'),T('ちょうど期限にあたる時刻から有料')]]
 modal(T('検証条件を確認'),`<h3>${order?T('A店で注文し、B店で受け取った場合、どちらの店舗の決済を使いますか？'):T('無料になる期限をどう判定しますか？')}</h3>
 ${choices.map(([val,label,sub])=>`<label class="option"><input type="radio" name="rule" value="${val}" ${o.rule===val?'checked':''}><span><b>${label}</b><small>${sub}</small></span></label>`).join('')}
 ${order?`<label class="field" for="mode">${T("別店舗での受け取り")}</label><select id="mode">${[['any',T('可能')],['same',T('この状況は起こり得ない')],['different',T('必ず別店舗で受け取る')],['unconfirmed',T('未確認')]].map(([k,v])=>`<option value="${k}" ${o.mode===k?'selected':''}>${v}</option>`).join('')}</select>
 <label class="field" for="cardinality">${T("注文と決済の関係")}</label><select id="cardinality"><option value="1:1">${T("注文1件につき決済1件")}</option><option value="1:N" ${o.cardinality==='1:N'?'selected':''}>${T("分割決済を含む（要確認）")}</option></select>
 <details style="margin-top:16px" ${o.pairs?'open':''}><summary>${T("どちらでもない場合")}</summary>
 <label class="option"><input id="manualPairs" type="checkbox" ${o.pairs?'checked':''}><span><b>${T("この架空例で正しい組を指定する")}</b><small>${T("追加例には上で選んだ規則を使います。")}</small></span></label>
 <div class="cols">${[0,1].map(i=>`<div><label class="field" for="pair${i}">${T("注文 O")}${i+1}</label><select id="pair${i}">${['0','1','2'].map(v=>`<option value="${v}" ${o.pairs?.[i]===v?'selected':''}>${v==='0'?T('対応なし'):T('決済 P')+v}</option>`).join('')}</select></div>`).join('')}</div></details>`:
 `<div class="cols"><div><label class="field" for="hrs">${T("予約までの時間")}</label><input type="number" id="hrs" min="1" max="720" value="${Number(o.hours)}"></div><div><label class="field" for="fee">${T("期限を過ぎた場合の料率（%）")}</label><input type="number" id="fee" min="1" max="100" value="${Number(o.fee)}"></div></div>`}
 <div class="info">${T("条件を選んで架空データで比較します。会議で決まっていない場合は保留してください。")}
 ${activeIndex>=0&&sqlOverride!=null?`<br>${T("この会議を開くと、前の入力SQLを外し、")}`+(offline?T('見本SQL'):T('登録済みのSQL'))+T('に戻します。'):''}</div>`,
 button('hold',T('保留'))+button('apply',T('この条件で比較'),'play','btn primary'))
 D.ruleOptions={...o}
}
async function choose(hold){
 const opt={...D.ruleOptions,rule:$('input[name=rule]:checked')?.value}
 if(opt.kind==='orders'){
   opt.mode=$('#mode').value;opt.cardinality=$('#cardinality').value
   delete opt.pairs
   if($('#manualPairs').checked){
     opt.pairs=$('#pair0').value+$('#pair1').value
     if(['11','22'].includes(opt.pairs))throw new Error(T('同じ決済は複数の注文に割り当てられません。'))
   }
 }else{
   opt.hours=Number($('#hrs').value);opt.fee=Number($('#fee').value)
   if(!Number.isInteger(opt.hours)||opt.hours<1||opt.hours>720||!Number.isInteger(opt.fee)||opt.fee<1||opt.fee>100)throw new Error(T('時間は1〜720、料率は1〜100の整数にしてください。'))
 }
 if(hold)opt.mode='unconfirmed'
 else if(opt.kind==='cancel')opt.mode='any'
 opt.origin='human'
 if(activeIndex>=0||opts.kind!==opt.kind)sqlOverride=null
 opts=opt;view='board';picked=!hold&&opt.mode!=='unconfirmed'
 selectedNote=opt.line||''
 close();window.scrollTo(0,0);await run(false)
}
function inputs(){
 if(!res.fixture)return toast(T('比較できるデータがありません。'))
 const grid=(h,rows)=>table(h,rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>'))
 modal(T('検証用の架空データ'),isOrder()?`<h3>${T("注文データ")}</h3>${grid(['ID',T('注文'),T('受取'),T('番号'),T('金額')],res.fixture.orders)}
 <br><h3>${T("決済データ")}</h3>${grid(['ID',T('決済店'),T('参照番号'),T('金額')],res.fixture.payments)}`:grid([T('予約ID'),T('予約までの分数')],res.fixture.bookings),
 button('close',T('閉じる')))
}
function download(name,text){
 const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}))
 const a=document.createElement('a');a.href=url;a.download=name;a.click()
 setTimeout(()=>URL.revokeObjectURL(url),1500)
}
function saveDialog(pin=false){
 if(offline)return portableUI.save(pin)
 if(!res.fixture&&res.state!=='same')throw new Error(T('実行できる条件を選んでください。'))
 modal(T('テストを保存'),`<p>${esc(describe(opts))}</p>
 <div class="info">${T("この端末のブラウザーに条件とSQLの参照先を保存します。会議原文と編集中のSQLは保存しません。再実行時は対象ファイルを読み直します。")}</div>
 <label class="field" for="testName">${T("テスト名（個人情報を含めないでください）")}</label><input id="testName" maxlength="64" value="${esc(title(opts))}">
 ${pointChoice(pin)}
 <label class="option"><input type="checkbox" id="toFile" checked><span><b>${T("共有用の下書きもダウンロード")}</b></span></label>
 ${res.state==='same'||opts.mode==='unconfirmed'?`<p>${T("保留中です。制約を確認してから再度比較してください。")}</p>`:`<p>${T("共有時は下書きをプロジェクト直下に移し、以下を実行します。")}</p><pre>python -m ruletrace approve ${opts.kind}.draft.json --out ${opts.kind}.rule.json</pre>`}`,
 button('close',T('キャンセル'))+button('persist',T('保存する'),'save','btn primary'))
}
function storedTests(){
 const records=JSON.parse(localStorage.getItem(storageKey)||'[]')
 if(!Array.isArray(records)||records.some(r=>!r?.opts||!r.name||!r.digest))
  throw Error(T('保存した条件を読み込めません。ブラウザーの保存設定を確認してください。'))
 return records
}
async function updateTests(change){
 // Re-read inside a per-workspace lock so another tab's saved tests survive.
 const write=()=>{
  const next=change(storedTests())
  if(!next)return false
  localStorage.setItem(storageKey,JSON.stringify(next))
  saved=next
  return true
 }
 try{return navigator.locks?await navigator.locks.request(storageKey,write):write()}
 catch{throw Error(L('保存できません。ブラウザーの設定と空き容量を確認してください。','Could not save. Check browser settings and available storage.'))}
}
function syncSaved(event){
 if(event.storageArea!==localStorage||(event.key!==storageKey&&event.key!==null))return
 try{
  saved=storedTests()
  if(!res)return
  nav()
  if(view==='tests')listing()
 }catch{toast(T('保存した条件を読み込めません。ブラウザーの保存設定を確認してください。'))}
}
async function persist(){
 const name=$('#testName').value.trim()
 if(!name)throw new Error(T('テスト名が必要です。個人情報は含めないでください。'))
 const selected=saveOptions(),form=$('#testName')
 const rec=await api('draft',{options:selected,answer:picked?selected.rule:'hold'})
 if(!form.isConnected)return
 if(!rec.digest)throw new Error(rec.message)
 const item={id:crypto.randomUUID(),name,opts:selected,picked:picked&&res.state!=='same',target:rec.case.target,digest:rec.digest,time:new Date().toLocaleString('ja-JP')}
 if(!await updateTests(rows=>form.isConnected?[item,...rows]:null)||!form.isConnected)return
 if($('#toFile').checked)download(opts.kind+'.draft.json',JSON.stringify(rec,null,2)+'\n')
 close();nav();await applySavedPoints(selected);toast(T('テスト一覧に保存しました'))
}
function listing(){
 const tests=view==='tests'
 if(offline&&tests)return portableUI.list()
 const list=tests?saved:historyRows
 M.innerHTML=`<div class="hgroup"><div><h1>${pages[view][1]}</h1><p class="meta">${tests?T('保存した条件で、現在のSQLファイルを再検証します。'):T('このタブで実行した直近50件。再読み込みすると消去されます。')}</p></div></div>
 <div class="panel">${list.map((item,i)=>`<div class="item">
 <div class="inline">${box(tests?'tests':'clock')}<div><b>${esc(tests?item.name:title(item.opts))}</b><small>${esc(describe(item.opts))}</small><small>${esc(item.time)} · ${esc(tests?item.target:localMessage(item.where))}</small></div></div>
 <div class="actions">${tests?badge(item.picked?T('下書き'):T('保留'),'warn'):item.ok&&(item.skipped?.length||item.partial)?badge(T('一部未検証'),'warn'):badge(item.msg?T('未検証'):item.ok?T('一致'):T('差異あり'),item.msg?'':item.ok?'green':'red')}
 ${tests?button('load:'+i,T('再検証'),'play','btn mini')+square('delete:'+i,'trash',T('テストを削除')):button('detail:'+i,T('詳細'),'arrow','btn mini')}</div></div>`).join('')||`<div class="empty">${box('tests')}<b>${T("まだテストがありません")}</b>${button('nav:board',T('検証ボードへ'),'board')}</div>`}</div>`
}
function editor(){
 const s=sqlOverride??res.sql??cfg.sql[opts.kind]??''
 if(offline)return portableUI.editor(s)
 M.innerHTML=`<div class="hgroup"><div><h1>${T("SQL エディター")}</h1><div class="meta">${esc(cfg.targets[opts.kind])} · SQLite</div></div>${button('nav:board',T('検証ボードへ'),'board')}</div>
 <div class="panel"><div class="bar"><h2>${T("検証するSQL")}</h2>${button('reload-sql',T('ファイルを読み直す'),'restore','quiet')}</div><div class="body" style="padding-top:0">
 <textarea aria-label="${T("検証するSQL")}" autocapitalize="off" id="editor" spellcheck="false" class="code">${esc(s)}</textarea>
 <div id="sqlError" class="error"></div><div class="spread foot" style="padding-inline:0;padding-bottom:0"><span class="hint">${T("編集内容はこのタブ内だけで使います。元ファイルは変更しません。")}</span>${button('exec',T('このSQLで再検証'),'play','btn primary')}</div></div></div>
 <section class="panel"><div class="bar"><h2>${T("選択した条件に沿うSQL案")}</h2></div><div class="body" style="padding-top:0"><p>${esc(describe(opts))}</p><pre id="suggest">${esc(res.suggested||(opts.pairs?T('手動で組を指定した場合、SQL案の生成は行いません。'):T('比較条件を選び直してください。')))}</pre>
 ${res.suggested?`<div class="actions">${button('use',T('エディターに反映'),'edit')}${button('copy-sql',T('コピー'),'copy')}</div>`:''}</div></section>`
 const input=$('#editor')
 input.oninput=()=>{
  ++runId
  sqlOverride=input.value
  res={state:'unknown',when:'—',message:'未検証です。編集中の SQL を再検証してください。',suggested:res.suggested}
  $('#sqlError').textContent=''
 }
 if(res.message)$('#sqlError').textContent=localMessage(res.message)
}
function comparisonPrompt(share=false){
 if(opts.pairs||opts.cardinality==='1:N'||(isOrder()&&cfg.customSchema))
  return T('手動指定の組・分割決済・独自スキーマは、この依頼文で再現できません。compare_sql は実行せず、必要な条件を確認してください。')
 const params={sql_path:cfg.targets[opts.kind],kind:opts.kind,rule:opts.rule,mode:opts.mode}
 if(!isOrder())Object.assign(params,{hours:opts.hours,fee:opts.fee})
 const rows=boundaryRows()
 const priority=rows.filter(p=>p.pinned||!p.diff.ok)
 const points=(priority.length?priority:rows).map(p=>p.point)
 if(share&&points.length)params.points=points.slice(0,24)
 const context=sqlOverride!=null?T('画面の入力SQLは含みません。登録済みのファイルを比較してください。'):''
 const detail=share&&points.length?T('指定した境界例について、修正案と回帰テストを提示してください。')+(points.length>24?T('先頭24件だけを指定しています。'):''):''
 return `${T("RuleTrace の compare_sql を次の引数で実行し、架空例の差異を説明してください。")}${context}${detail}${T("判定や書き込みは保留してください。\n")}${JSON.stringify(params)}`
}
function copilot(){
 if(offline)return portableUI.guide()
 const example=JSON.stringify({mcpServers:{ruletrace:{type:'local',command:'python',args:['-m','ruletrace','--root',`<${T("プロジェクトの絶対パス")}>`,'mcp'],tools:['meeting_rules','compare_sql','replay_rule']}}},null,2)
 M.innerHTML=`<div class="hgroup"><h1>${T("Copilot 連携")}</h1></div>
 <div class="panel body"><h2>${T("GitHub Copilot デスクトップアプリ")}</h2>
 <p style="margin:12px 0">${T("RuleTrace の MCP サーバーをローカルに登録します。組織の許可と対応する Python 環境が必要です。この画面から外部サービスに接続したり、設定を変更したりすることはありません。")}</p>
 <pre>python -m pip install ".[copilot]"</pre>
 <div class="spread"><h3>${T("接続設定の例")}</h3>${button('copy-config',T('コピー'),'copy','quiet')}</div>
 <pre id="config">${esc(example)}</pre>
 <p>${T("絶対パスと Python の実行パスを環境に合わせて指定してください。ツールからの承認や保存はできません。")}</p></div>
 <div class="panel body"><h2>${T("会議から回帰テストまで")}</h2><div class="rows">
 <p>${T("1　Work IQ で、権限のある会議から確定した仕様だけを抽出します。")}</p>
 <p>${T("2　meeting_rules で規則の候補を整理し、compare_sql で架空例を比較します。結果の JSON は「会議を取り込む」から読み込めます。")}</p>
 <p>${T("3　人が端末で仮承認したテストを replay_rule で実行します。")}</p>
 </div>${sharePoints()}<pre id="comparisonPrompt">${esc(comparisonPrompt())}</pre>${button('copy-prompt',T('検証依頼の例をコピー'),'copy')}</div>`
 if($('#sharePoints'))$('#sharePoints').onchange=e=>$('#comparisonPrompt').textContent=comparisonPrompt(e.target.checked)
}

async function action(act){
 const [cmd,n,arg]=act.split(':')
 if(cmd==='lang')return toggleLanguage()
 if(cmd==='lab')return lab.act(n,arg)
 if(cmd==='kit'&&offline)return companyKit.act(n,arg)
 if(offline&&portableUI.actions[cmd])return portableUI.actions[cmd](n)
 if(cmd==='close')return close()
 if(cmd==='probes')return modal(T('追加検証の結果'),`<p>${T("選んだ条件を使い、別の架空データで同じSQLを試しました。")}</p>${probeDetails(res)}`,button('close',T('閉じる')))
 if(cmd==='menu')return document.body.classList.toggle('open')
 if(cmd==='nav'){document.body.classList.remove('open');view=n;render();window.scrollTo(0,0);return}
 if(cmd==='segment'){segment=n;board();return}
 if(cmd==='filter'){tab=tab==='all'?'bad':'all';board();return}
 if(cmd==='import'){activeIndex=-1;importMeeting();return}
 if(cmd==='example'){$('#notes').value=L(cfg.meeting,englishMeeting);$('#source').value='manual';return}
 if(cmd==='file')return $('#file').click()
 if(cmd==='parse')return extract()
 if(cmd==='choose'){
  const v=$('input[name=pick]:checked:not(:disabled)')
  if(!v)throw new Error(T('確認する条件を選んでください。'))
  activeIndex=Number(v.value)
  return rules(imported[activeIndex])
 }
 if(cmd==='rules'){activeIndex=-1;return rules()}
 if(cmd==='apply'||cmd==='hold')return choose(cmd==='hold')
 if(cmd==='inputs')return inputs()
 if(cmd==='save')return saveDialog()
 if(cmd==='pin')return saveDialog(true)
 if(cmd==='point'){
  const p=boundaryRows()[Number(n)]
  return modal(T('境界例の比較'),probeDetails({probes:[p],expand:true}),button('close',T('閉じる'))+(!p.diff.ok&&!p.pinned?button('pin',T('差異をテストに残す'),'save','btn primary'):''))
 }
 if(cmd==='persist')return persist()
 if(cmd==='rerun')return run()
 if(cmd==='question'){
  if(!res.question)throw new Error(T('比較結果がありません。'))
  if(res.state==='same')return download('question.txt',reviewQuestion()+T('\n\n必ず同じ / 別店舗も可能 / 保留\n'))
  download('question.txt',reviewQuestion()+'\n\n'+(isOrder()?T('注文店舗 / 受取店舗'):T('含める / 含めない'))+T(' / どちらでもない / 起こり得ない / 保留\n')+JSON.stringify(res.fixture,null,2))
  return
 }
 if(cmd==='load'){
  const s=saved[n]
  const r=await api('draft',{options:s.opts})
  if(s.digest!==r.digest)throw new Error(T('対象または規則が変更されました。条件を再確認してください。'))
  opts={...s.opts};picked=s.picked;sqlOverride=null;selectedNote='';view='board';return run()
 }
 if(cmd==='delete'){
  const target=saved[n]
  if(confirm(T('このブラウザーに保存した下書きを削除しますか？'))){
   await updateTests(rows=>{
    const index=rows.findIndex(item=>target.id?item.id===target.id:JSON.stringify(item)===JSON.stringify(target))
    if(index>=0)rows.splice(index,1)
    return rows
   })
   render()
  }
  return
 }
 if(cmd==='detail'){
  const t=historyRows[n]
  return modal(T('実行履歴の詳細'),`<h3>${esc(describe(t.opts))}</h3>
  <div class="info">${esc(localMessage(t.msg)||`${T("基本例　欠落 ")}${t.diff?.missing}${T(" 件　余分 ")}${t.diff?.extra}${T(" 件　重複 ")}${t.diff?.duplicates}${T(" 件　金額・料率差 ")}${t.diff?.amount}${T(" 件")}`)}</div>
  ${t.probes?probeDetails(t):''}${t.skipped?.length?`<p>${T("未検証")}　`+esc(t.skipped.map(k=>probeNames[k]).join(T('、')))+'</p>':''}<pre>${esc(t.sql)}</pre>`,button('close',T('閉じる')))
 }
 if(cmd==='use'){$('#editor').value=res.suggested;$('#editor').oninput();$('#editor').focus();return}
 if(cmd==='reload-sql'){sqlOverride=null;if(await run(false)&&res.message&&$('#sqlError'))$('#sqlError').textContent=localMessage(res.message);return}
 if(cmd==='exec'){
  sqlOverride=$('#editor').value
  if(!await run(false)||view!=='sql')return
  if(res.message){$('#sqlError').textContent=localMessage(res.message);return}
  view='board';render();window.scrollTo(0,0);return
 }
 if(cmd.startsWith('copy-')){
  await navigator.clipboard.writeText(cmd==='copy-config'?$('#config').textContent:cmd==='copy-sql'?res.suggested:$('#comparisonPrompt').textContent)
  toast(T('コピーしました'));return
 }
 if(cmd==='help'){
  document.body.classList.remove('open')
  return modal(T('RuleTrace の使い方'),`<div class="rows"><h3>${T("1　会議の決定事項を選ぶ")}</h3><p>${T("「会議を取り込む」で要約を入力します。日本語と英語の記述から規則の候補を抽出します。サンプルデータでもすぐに試せます。")}</p>
  <h3>${T("2　現行SQLと期待値を比較")}</h3><p>${T("青い破線は候補のルール、赤い実線は異なる対応です。条件を確認し、SQL エディターで別案を試してください。選んだ条件が正しいかは人が判断します。")}</p>
  <h3>${T("3　テストを保存")}</h3><p>${T("条件をブラウザーに保存できます。共有する場合はJSONの下書きを端末で仮承認し、レビューします。")}</p>
  <h3>${T("プロジェクトの切り替え")}</h3><p>${T("自分のSQLで使う場合はサーバー起動時に指定します。")}</p><pre>python -m ruletrace serve --sql path/to/query.sql</pre></div>`,button('close',T('閉じる')))
 }
}
document.addEventListener('click',async e=>{
 const el=e.target.closest('[data-act]')
 if(!el||el.disabled)return
 const act=el.dataset.act
 el.disabled=true
 try{await action(act)}catch(ex){error(ex)}finally{el.disabled=false}
})
D.addEventListener('cancel',e=>{e.preventDefault();close()})
async function boot(){
 document.documentElement.lang=lang
 cfg=await api('config')
 if(!cfg.targets)throw new Error(cfg.message||T('検証対象を読み込めません。'))
 storageKey='ruletrace.v1.'+cfg.workspace
 if(!offline)try{
   saved=storedTests()
   window.addEventListener('storage',syncSaved)
 }catch{toast(T('保存した条件を読み込めません。ブラウザーの保存設定を確認してください。'))}
 const kind=Object.keys(cfg.targets)[0]
 opts={kind,rule:kind==='orders'?'order':'inclusive',mode:'any',source:cfg.targets[kind].startsWith('ruletrace/samples/')?'sample':'manual',hours:24,fee:50}
 await run(false)
}
boot().catch(e=>{M.innerHTML=`<div class="error">${esc(localMessage(e.message))}</div>`})
