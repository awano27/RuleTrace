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
    const fields=o.kind==='cancel'?{minutes_left:'minutes'}:{amount:'payment',order_amount:'order'}
    const terms=[],seen=new Set(),points=[]
    let truncated=false
    for(const match of sql.matchAll(new RegExp(limits.pattern,'gi'))){
      let [,left,op,right]=match
      if(/^\d+$/.test(left)){
        ;[left,right]=[right,left]
        op=({'<':'>','>':'<','<=':'>=','>=':'<='})[op]||op
      }
      const name=left.split('.').at(-1).trim().toLowerCase()
      if(!Object.hasOwn(fields,name)||!/^\d+$/.test(right))continue
      const field=fields[name],limit=Number(right),id=field+op+limit
      if(seen.has(id))continue
      if(terms.length>=limits.maxTerms){truncated=true;break}
      seen.add(id)
      terms.push({field,op,limit})
    }
    const saved=o.points||[],unique=new Set(saved.map(pointID))
    for(const p of saved)points.push({point:p,pinned:true})
    for(const {field,limit} of terms){
      for(const value of [limit-1,limit,limit+1]){
        const point={field,value}
        if(value<0||unique.has(pointID(point)))continue
        unique.add(pointID(point))
        points.push({point,pinned:false})
      }
    }
    return {analysis:{terms,truncated,unavailable:[]},points}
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
  function notes(text,source){
    if(!text.trim()||text.length>250000)throw Error('要約は1〜250,000文字で入力してください。')
    let candidates=[],pending=0,held=0,hold=false,structured=false,previous=0
    const conflicts=new Set()
    const add=x=>candidates.push({...options({...x,source}),line:x.line})
    if(/^\s*(?:\{|\[\s*[\[{"\]])/.test(text)){
      structured=true
      let doc
      try{doc=JSON.parse(text)}catch{throw Error('JSON を読み取れません。決定事項をテキストで貼り付けてください。')}
      const lines=[]
      function walk(v,n){
        if(n>12)throw Error('会議データの階層が深すぎます。')
        if(typeof v==='string')lines.push(v)
        else if(Array.isArray(v))v.forEach(i=>walk(i,n+1))
        else if(v&&typeof v==='object')for(const [k,x] of Object.entries(v)){
          if(k==='actionItems'){pending++;continue}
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
    text.normalize('NFKC').split(/\r?\n/).forEach((s,i)=>{
      const line=i+1
      s=s.replace(/[*`]/g,'').replace(/^[-•# \[【\s]+/,'').trim()
      if(!s)return
      if(/^(決定事項|決定済み|確定|合意事項|Decision)/i.test(s)){hold=false;previous=0}
      if(/^(保留事項|未決事項|検討事項|課題|TODO|Action Items|アクションアイテム)/i.test(s))hold=true
      if(patterns.rejectedHeading.test(s)){hold=true;held++}
      if(hold){pending++;previous=0;return}
      const cancel=patterns.cancel.test(s),compact=s.replace(/\s/g,'')
      const h=compact.match(patterns.deadline),f=s.match(patterns.fee)
      const unsupported=cancel&&(!h||!f||compact.split('時間前').length!==2||s.split('%').length!==2||!num(+h[1],1,720)||!num(+f[1],1,100))
      const order=patterns.order.test(s)
      const orderDetail=order||patterns.orderDetail.test(s),cancelDetail=cancel||patterns.cancelDetail.test(s)
      if(patterns.rejected.test(s)){
        if(previous&&(!orderDetail&&!cancelDetail||/上記|前述|直前|この案/.test(s))){
          candidates=candidates.filter(x=>x.line!==previous)
          pending++;held++
        }
        previous=0;pending++;held++;return
      }
      if(patterns.qualifier.test(s)||patterns.exception.test(s)||unsupported||(!cancel&&s.includes('%'))){
        const related=previous&&(candidates.at(-1).kind==='orders'?orderDetail:cancelDetail)
        if(previous&&(related||(!orderDetail&&!cancelDetail&&patterns.continuation.test(s)))){
          candidates=candidates.filter(x=>x.line!==previous)
          pending++;held++
        }
        previous=0;pending++;held++;return
      }
      if(patterns.pending.test(s)){pending++;previous=0;return}
      const start=candidates.length
      if(order){
        if(/注文(?:した|時の)?店(?:舗)?|購入店舗|受注店舗|order_store/i.test(s))add({kind:'orders',rule:'order',line})
        if(/受け?取り?店(?:舗)?|pickup_store/i.test(s))add({kind:'orders',rule:'pickup',line})
      }
      if(cancel)add({kind:'cancel',rule:h[2]==='より前'?'exclusive':'inclusive',hours:+h[1],fee:+f[1],line})
      previous=candidates.length>start?line:0
    })
    const result=new Map(candidates.map(o=>[[o.kind,o.rule,o.hours,o.fee].join('/'),o]))
    const counts={orders:0,cancel:0}
    for(const x of result.values())counts[x.kind]++
    return {pending,held,structured,suggestions:[...result.values()].slice(0,30).map(x=>({...x,conflict:counts[x.kind]>1||conflicts.has(x.kind)}))}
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
  function sqlText(s){
    const fences=[...s.matchAll(/^[ \t]*```([^`\r\n]*)\r?\n([\s\S]*?)^[ \t]*```[ \t]*\r?$/gm)]
    if(!fences.length)return s.trim()
    const sql=fences.filter(f=>/^(sql|sqlite)$/i.test(f[1].trim()))
    const blocks=sql.length?sql:fences.filter(f=>!f[1].trim()&&/^\s*select\s/i.test(f[2]))
    if(blocks.length!==1)throw Error('検証する SQL を1つだけ貼り付けてください。')
    return blocks[0][2].trim()
  }
  function evaluate(sql,kind,inputs){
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
      worker.postMessage({sql,kind,inputs})
    })
  }
  async function inspect(o,input){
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
    const rows=await evaluate(sql,o.kind,cases.map(c=>c.fixture))
    const [{fixture,expected}]=cases
    const actual=rows[0],diff=compare(expected,actual)
    const probes=cases.slice(1).map((c,i)=>({...c,actual:rows[i+1],diff:compare(c.expected,rows[i+1]),rows:rows[i+1].length}))
    return {state:'review',fixture,expected,actual,diff,probes,analysis,suiteVersion:4,skipped:[],allMatch:diff.ok&&probes.every(x=>x.diff.ok),question,sql,suggested:suggested(o)}
  }
  async function api(route,body){
    if(route==='config')return sample
    if(route==='meeting')return notes(body.text,body.source)
    if(route==='inspect')return inspect(options(body.options),body.sql)
    throw Error('単体版ではこの操作を利用できません。')
  }
  return {api,options,casesFor,sqlText,suggested}
})()
