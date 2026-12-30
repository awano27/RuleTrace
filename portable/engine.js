const portableEngine=(()=>{
  const sample=JSON.parse(document.getElementById('sample').textContent)
  const workerSource=document.getElementById('runner').textContent
  const workerURL=URL.createObjectURL(new Blob([workerSource],{type:'text/javascript'}))
  const types={orders:['order','pickup'],cancel:['inclusive','exclusive']}
  const num=(v,min,max)=>Number.isInteger(v)&&v>=min&&v<=max
  const limits=sample.boundaries
  const pointID=p=>p.field+'/'+p.value
  function checked(points,kind){
    const fields=kind==='cancel'?['minutes']:['payment','order']
    if(!Array.isArray(points)||!num(points.length,1,limits.maxSaved))throw Error('保存する境界例は1～24件にしてください。')
    const seen=new Set()
    return points.map(p=>{
      if(!p||Object.keys(p).length!==2||!fields.includes(p.field)||!num(p.value,0,limits.maxValue)||seen.has(pointID(p)))throw Error('境界例の項目・値・重複を確認してください。')
      seen.add(pointID(p))
      return {field:p.field,value:p.value}
    })
  }
  function analyze(sql,o){
    const names=o.kind==='cancel'?[['bookings','minutes_left','minutes']]:
      [['orders','order_amount','order'],['payments','amount','payment']]
    const analysis=scanPredicates(sql,names,limits),points=[]
    const {terms}=analysis
    const saved=o.points||[],unique=new Set(saved.map(pointID))
    for(const p of saved)points.push({point:p,pinned:true})
    for(const {field,limit} of terms){
      for(const value of [limit-1,limit,limit+1]){
        const point={field,value}
        if(value<0||value>limits.maxValue||unique.has(pointID(point)))continue
        unique.add(pointID(point))
        points.push({point,pinned:false})
      }
    }
    return {analysis,points}
  }
  function options(o){
    if(!o || !['orders','cancel'].includes(o.kind) || !types[o.kind].includes(o.rule))throw Error('検証の種類と条件を確認してください。')
    const out={kind:o.kind,rule:o.rule,mode:o.mode??'any',source:o.source??'manual',hours:o.hours??24,fee:o.fee??50,cardinality:o.cardinality??'1:1'}
    if(!['manual','graph','workiq','sample'].includes(out.source)||!['any','different','same','unconfirmed'].includes(out.mode) ||
      !['1:1','1:N'].includes(out.cardinality) || !num(out.hours,1,720)||!num(out.fee,1,100)||
      (o.kind==='cancel' && (!['any','unconfirmed'].includes(out.mode)||out.cardinality!=='1:1'))) throw Error('時間・割合・条件の指定を確認してください。')
    if(o.pairs!=null){
      if(o.kind!=='orders'||!['00','01','10','02','20','12','21'].includes(o.pairs))throw Error('決済の指定を確認してください。')
      out.pairs=o.pairs
    }
    if(o.points!==undefined)out.points=checked(o.points,o.kind)
    return out
  }
  const patterns=Object.fromEntries(Object.entries(sample.patterns).map(([k,v])=>[k,new RegExp(v,'i')]))
  function meetingLines(text){
    const clean=[]
    text.normalize('NFKC').split(/\r\n|[\r\n\u0085\u2028\u2029]/).forEach((s,index)=>{
      s=s.replace(/[*`]/g,'').replace(new RegExp(patterns.subtitle,'ig'),'').trim()
      if(!s||patterns.timing.test(s))return
      s=s.replace(patterns.bullet,'').trim()
      if(!s)return
      const prior=clean.at(-1),line=index+1
      if(prior&&patterns.wrap.test(s)&&patterns.fee.test(s)&&patterns.cancel.test(prior.s)&&!patterns.fee.test(prior.s)){
        prior.s+=' '+s
        prior.endLine=line
        return
      }
      clean.push({s,line})
    })
    return clean
  }
  function cancellation(s){
    const ja=s.replace(/\s/g,'').match(patterns.deadline)
    const en=s.match(patterns.englishDeadline),fee=s.match(patterns.fee)
    if(!fee||s.match(/%|\bpercent\b/gi)?.length!==1||!num(+fee[1],1,100))return
    if(s.match(/(?:時間|日)前|\b(?:hours?|days?)\b/gi)?.length!==1)return
    const free=s.match(/無料|\bfree\b/i)
    if(!free||fee.index<=free.index||!patterns.feeContext.test(s.slice(free.index+free[0].length)))return
    let hours,exclusive
    if(ja){
      hours=Number(ja[1])*(ja[2]==='日'?24:1)
      exclusive=ja[3]==='より前'
    }else if(en&&/\bfree\b/i.test(s)){
      hours=Number(en[2])*(/^day/i.test(en[3])?24:1)
      exclusive=['more than','over','earlier than'].includes(en[1].toLowerCase())
    }else return
    if(num(hours,1,720))return {kind:'cancel',rule:exclusive?'exclusive':'inclusive',hours,fee:+fee[1]}
  }
  function notes(text,source){
    if(!text.trim()||text.length>250000)throw Error('要約は1〜250,000文字で入力してください。')
    let candidates=[],pending=0,held=0,hold=false,structured=false,previous=0
    const conflicts=new Set()
    const add=x=>candidates.push({...options({...x,source}),line:x.line,endLine:x.endLine})
    if(/^\s*(?:\{|\[\s*[\[{"\]])/.test(text)){
      structured=true
      let doc
      try{doc=JSON.parse(text)}catch{throw Error('JSON を読み取れません。決定事項をテキストで貼り付けてください。')}
      const lines=[]
      function walk(v,n){
        if(n>12)throw Error('会議データの階層が深すぎます。')
        if(typeof v==='string')lines.push(v)
        else if(Array.isArray(v))v.forEach(i=>walk(i,n+1))
        else if(v&&typeof v==='object'&&(('status' in v&&!patterns.statusOK.test(String(v.status)))||v.approved===false||v.isDecision===false))lines.push('要確認')
        else if(v&&typeof v==='object')for(const [k,x] of Object.entries(v).sort(([a],[b])=>Number(b==='title')-Number(a==='title'))){
          if(k==='actionItems'){if(x&&(!Array.isArray(x)||x.length))lines.push('要確認');continue}
          if(['value','meetingNotes','subpoints','subPoints','text','title','description','content','summary','decisions','notes','points','body','決定事項','decision','items'].includes(k))walk(x,n+1)
        }
      }
      if(Array.isArray(doc?.suggestions)){
        held=doc.held??0
        pending=doc.pending??0
        if(!num(held,0,250000)||!num(pending,0,250000))throw Error('保留件数を確認してください。')
        pending=Math.max(held,pending)
        for(const x of doc.suggestions){
          if(!x||typeof x!=='object')throw Error('候補の形式を確認してください。')
          if(x.kind==='cancel'&&(!num(x.hours,1,720)||!num(x.fee,1,100)))throw Error('キャンセル期限と料率を確認してください。')
          if(x.conflict===true)conflicts.add(x.kind)
          add({kind:x.kind,rule:x.rule,hours:x.kind==='cancel'?x.hours:24,fee:x.kind==='cancel'?x.fee:50})
        }
      }else walk(doc,0)
      text=lines.join('\n')
    }
    const issues=[]
    for(const {s,line,endLine} of meetingLines(text)){
      const has=k=>patterns[k].test(s)
      const issue=reason=>{if(issues.length<30)issues.push({reason,line})}
      if(has('acceptedHeading')){hold=false;previous=0}
      if(has('pendingHeading'))hold=true
      if(has('rejectedHeading')){hold=true;held++}
      if(hold){pending++;previous=0;issue('pending');continue}
      const order=has('order'),cancel=has('cancel')
      const value=cancel&&cancellation(s)
      const orderDetail=order||has('orderDetail'),cancelDetail=cancel||has('cancelDetail')
      const rejected=has('rejected'),qualified=has('qualifier')||has('exception')
      const unsupported=(cancel&&!value)||(!cancel&&has('fee'))
      if(rejected||qualified||unsupported){
        const related=previous&&(candidates.at(-1).kind==='orders'?orderDetail:cancelDetail)
        let same=previous&&candidates.slice(-2).some(x=>x.line===previous&&x.kind==='orders'&&has(x.rule+'Store'))
        if(previous&&cancelDetail&&candidates.at(-1).kind==='cancel'){
          const prev=candidates.at(-1)
          same=!value||Object.entries(value).every(([k,v])=>v===prev[k])
        }
        const refer=has('reference')||(!orderDetail&&!cancelDetail)
        if(previous&&((rejected&&(refer||same))||(!rejected&&(related||(refer&&has('continuation')))))){
          while(candidates.at(-1)?.line===previous)candidates.pop()
          pending++;held++
        }
        issue(rejected?'rejected':qualified?'exception':'unsupported')
        previous=0;pending++;held++;continue
      }
      if(has('pending')){
        if(previous&&has('reference')){
          while(candidates.at(-1)?.line===previous)candidates.pop()
          pending++;held++
        }
        pending++;previous=0;issue('pending');continue
      }
      const start=candidates.length
      if(order)for(const rule of ['order','pickup'])if(has(rule+'Store'))add({kind:'orders',rule,line,endLine})
      if(value)add({...value,line,endLine})
      previous=candidates.length>start?line:0
    }
    const result=new Map(candidates.map(o=>[[o.kind,o.rule,o.hours,o.fee].join('/'),o]))
    const counts={orders:0,cancel:0}
    for(const x of result.values())counts[x.kind]++
    return {pending,held,structured,issues,suggestions:[...result.values()].slice(0,30).map(x=>({...x,conflict:counts[x.kind]>1||conflicts.has(x.kind)}))}
  }
  function casesFor(o,points=[]){
    if(o.kind==='cancel'){
      const t=o.hours*60
      const trial=(key,bookings)=>({key,fixture:{bookings},
        expected:bookings.map(([id,v])=>[id,v>t||(v===t&&o.rule==='inclusive')?0:o.fee])})
      return [trial('base',[t+1,t,t-1,0].map((v,i)=>['B'+(i+1),v])),
              trial('time',[['B5',t*2+17],['B6',Math.floor(t/2)],['B7',1],['B8',t+30]]),
              ...points.map(p=>({...trial('boundary',[['B9',p.point.value]]),...p}))]
    }
    const other=o.mode==='different'?'B':'A'
    const store=o.rule==='pickup'?other:'A'
    const primary={orders:[['O1','A','B','00123',4000],['O2','B','A','00123',4000]],
                   payments:[['P1','A','00123',4000],['P2','B','00123',4000]]}
    const probe={orders:[['O1','A',other,'00123',4000],['O2','A',other,'123',4000]],
                 payments:[['P1',store,'00123',4000],['P2',store,'123',4000]]}
    const oracle=data=>data.orders.flatMap(order=>data.payments.filter(p=>p[1]===order[o.rule==='order'?1:2]&&p[2]===order[3]).map(p=>[order[0],p[0],p[3]]))
    const expected=o.pairs?[...o.pairs].flatMap((p,i)=>p==='0'?[]:[['O'+(i+1),'P'+p,4000]]):oracle(primary)
    const amounts=[3200,4800],pickup=o.rule==='pickup'
    const varied={orders:primary.orders,
                  payments:primary.payments.map((row,i)=>[...row.slice(0,-1),amounts[pickup?1-i:i]])}
    const alternate={orders:[['O3','C','D','00086',4000],['O4','D','C','791',4000]],
                     payments:[['P3',pickup?'C':'D','791',4000],['P4',pickup?'D':'C','00086',4000]]}
    const trial=(key,fixture)=>({key,fixture,expected:oracle(fixture)})
    const withAmounts=(values)=>({orders:primary.orders.map((row,i)=>[...row.slice(0,-1),values[i]]),
      payments:primary.payments.map((row,i)=>[...row.slice(0,-1),values[pickup?1-i:i]])})
    return [{key:'base',fixture:primary,expected},trial('number',probe),trial('amount',varied),trial('alternate',alternate),
      ...Object.entries(sample.amounts).map(([key,values])=>trial(key,withAmounts(values))),
      ...points.map(p=>{
        const fixture={orders:[[...primary.orders[0]]],payments:[[...primary.payments[pickup?1:0]]]}
        if(p.point.field==='payment')fixture.payments[0][3]=p.point.value
        else fixture.orders[0][4]=p.point.value
        return {...trial('boundary',fixture),...p}
      })]
  }
  function suggested(o){
    if(o.pairs)return null
    if(o.kind==='cancel')return `SELECT booking_id, CASE WHEN minutes_left ${o.rule==='inclusive'?'>=':'>'} ${o.hours*60} THEN 0 ELSE ${o.fee} END AS fee_rate\nFROM bookings;`
    return `SELECT o.order_id, p.payment_id, p.amount\nFROM orders o\nJOIN payments p\n  ON p.pay_store = o.${o.rule}_store\n AND p.ref_no = o.order_no;`
  }
  function compare(expected,actual){
    const rest=actual.slice()
    let missing=0,amount=0
    for(const row of expected){
      let i=rest.findIndex(a=>a.every((x,k)=>x===row[k]))
      if(i===-1){
        i=rest.findIndex(a=>a.slice(0,-1).every((x,k)=>x===row[k]))
        if(i!==-1)amount++
      }
      if(i===-1)missing++
      else rest.splice(i,1)
    }
    const extra=rest.length,duplicates=actual.length-new Set(actual.map(a=>a[0])).size
    return {missing,extra,amount,duplicates,ok:!(missing||extra||amount||duplicates)}
  }
  const sqlText=singleSQL
  function evaluate(sql,kind,inputs,checkColumns=false){
    return new Promise((resolve,reject)=>{
      let worker
      const unavailable='ブラウザーで検証処理を開始できません。配布用のテキスト手順も使えます。'
      try{worker=new Worker(workerURL)}catch{return reject(Error(unavailable))}
      const finish=(data)=>{
        clearTimeout(timer)
        worker.terminate()
        if(data.message)reject(Error(data.message))
        else resolve(data.rows)
      }
      const timer=setTimeout(()=>finish({message:'検証が制限時間を超えたため中断しました。'}),5000)
      worker.onmessage=e=>finish(e.data)
      worker.onerror=e=>{e.preventDefault();finish({message:unavailable})}
      worker.postMessage({sql,kind,inputs,checkColumns})
    })
  }
  async function inspect(o,input,checkColumns=false){
    let sql
    if(o.mode==='same'){
      // Check syntax eligibility only. No SQL runs without a comparable fixture.
      try{sql=sqlText(input??sample.sql[o.kind]);await evaluate(sql,o.kind,[])}
      catch{sql=undefined}
    }else sql=sqlText(input??sample.sql[o.kind])
    const question=o.kind==='orders'?'A店で注文しB店で受け取る場合、どの店舗で決済を照合しますか？':`予約のちょうど${o.hours}時間前にキャンセルすると無料ですか？`
    if(o.cardinality==='1:N')return {state:'review',message:'分割決済は対象外です。1対1の条件を確認してください。'}
    if(o.mode==='same')return {state:'same',sql,message:'同一店舗での受け取りに限定すると、2件の例では店舗の差を検証できません。',question:'注文店舗と受取店舗は常に同じですか？'}
    const {analysis,points}=analyze(sql,o)
    const cases=casesFor(o,points)
    const rows=await evaluate(sql,o.kind,cases.map(c=>c.fixture),checkColumns)
    const [{fixture,expected}]=cases
    const actual=rows[0],diff=compare(expected,actual)
    const probes=cases.slice(1).map((c,i)=>({...c,actual:rows[i+1],diff:compare(c.expected,rows[i+1]),rows:rows[i+1].length}))
    return {state:'review',fixture,expected,actual,diff,probes,analysis,suiteVersion:4,skipped:[],allMatch:diff.ok&&probes.every(x=>x.diff.ok),question,sql,suggested:suggested(o)}
  }
  async function inspectCustom(record,text){
    const rules=customRules(sample.custom,limits)
    const sql=rules.statement(text)
    const {test,analysis}=rules.plan(record,sql)
    const rows=await evaluate(sql,'custom',record)
    // Sort serialized rows to preserve duplicate counts, types and NULL values.
    const bag=rows=>JSON.stringify(rows.map(row=>JSON.stringify(row)).sort())
    const checks=test.cases.map((c,i)=>({...c,actual:rows[i],ok:bag(c.expected)===bag(rows[i])}))
    return {state:checks.every(c=>c.ok)?'pass':'fail',checks,analysis}
  }
  async function api(route,body){
    if(route==='config')return sample
    if(route==='custom')return inspectCustom(body.record,body.sql)
    if(route==='meeting')return notes(body.text,body.source)
    if(route==='inspect')return inspect(options(body.options),body.sql,body.checkColumns===true)
    throw Error('単体版ではこの操作を利用できません。')
  }
  return {api,options,casesFor,sqlText,suggested}
})()
