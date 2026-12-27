const portableEngine=(()=>{
  const sample=JSON.parse(document.getElementById('sample').textContent)
  const workerSource=document.getElementById('runner').textContent
  const workerURL=URL.createObjectURL(new Blob([workerSource],{type:'text/javascript'}))
  const types={orders:['order','pickup'],cancel:['inclusive','exclusive']}
  const num=(v,min,max)=>Number.isInteger(v)&&v>=min&&v<=max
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
    return out
  }
  function notes(text,source){
    if(!text.trim()||text.length>250000)throw Error('要約は1〜250,000文字で入力してください。')
    const result=new Map()
    let pending=0,hold=false
    function add(x){
      const o=options({...x,source})
      result.set([o.kind,o.rule,o.hours,o.fee].join('/'),{...o,line:x.line})
    }
    if(/^\s*(?:\{|\[\s*[\[{"\]])/.test(text)){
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
        for(const x of doc.suggestions){
          if(x.kind==='cancel'&&(!num(x.hours,1,720)||!num(x.fee,1,100)))throw Error('キャンセル期限と料率を確認してください。')
          add({kind:x.kind,rule:x.rule,hours:x.hours,fee:x.fee})
        }
      }else walk(doc,0)
      text=lines.join('\n')
    }
    text.normalize('NFKC').split(/\r?\n/).forEach((s,i)=>{
      const line=i+1
      s=s.replace(/[*`]/g,'').replace(/^[-•# \[【\s]+/,'').trim()
      if(!s)return
      if(/^(決定事項|決定済み|確定|合意事項|Decision)/i.test(s))hold=false
      if(/^(保留事項|未決事項|検討事項|課題|TODO|Action Items|アクションアイテム)/i.test(s))hold=true
      if(hold||/未定|未確定|検討|次回|保留|要確認|見送り|廃止|未決|疑問|提案|暫定|予定|確認する|しない|禁止|不明|ではない|[?]/.test(s)){pending++;return}
      if(/決済|照合|突合|紐付|ひも付|結合|支払|payment/i.test(s)){
        if(/注文(?:した|時の)?店(?:舗)?|購入店舗|受注店舗|order_store/i.test(s))add({kind:'orders',rule:'order',line})
        if(/受け?取り?店(?:舗)?|pickup_store/i.test(s))add({kind:'orders',rule:'pickup',line})
      }
      if(/キャンセル|取消|無料|cancel/i.test(s)){
        const h=s.replace(/\s/g,'').match(/(?<![0-9.])(\d{1,3})時間前(まで|以前|より前)(?:は|なら|のキャンセルは)?無料/)
        const f=[...s.matchAll(/(?<![0-9.])(\d{1,3})\s*%/g)]
        if(!h||f.length!==1||!num(+h[1],1,720)||!num(+f[0][1],1,100)){pending++;return}
        add({kind:'cancel',rule:h[2]==='より前'?'exclusive':'inclusive',hours:+h[1],fee:+f[0][1],line})
      }
    })
    const counts={orders:0,cancel:0}
    for(const x of result.values())counts[x.kind]++
    return {pending,suggestions:[...result.values()].slice(0,30).map(x=>({...x,conflict:counts[x.kind]>1}))}
  }
  function casesFor(o){
    if(o.kind==='cancel'){
      const t=o.hours*60
      const bookings=[t+1,t,t-1,0].map((v,i)=>['B'+(i+1),v])
      const expected=bookings.map(([id,v])=>[id,v>t||(v===t&&o.rule==='inclusive')?0:o.fee])
      return [{fixture:{bookings},expected}]
    }
    const other=o.mode==='different'?'B':'A'
    const store=o.rule==='pickup'?other:'A'
    const primary={orders:[['O1','A','B','00123',4000],['O2','B','A','00123',4000]],
                   payments:[['P1','A','00123',4000],['P2','B','00123',4000]]}
    const probe={orders:[['O1','A',other,'00123',4000],['O2','A',other,'123',4000]],
                 payments:[['P1',store,'00123',4000],['P2',store,'123',4000]]}
    const oracle=data=>data.orders.flatMap(order=>data.payments.filter(p=>p[1]===order[o.rule==='order'?1:2]&&p[2]===order[3]).map(p=>[order[0],p[0],p[3]]))
    const expected=o.pairs?[...o.pairs].flatMap((p,i)=>p==='0'?[]:[['O'+(i+1),'P'+p,4000]]):oracle(primary)
    return [{fixture:primary,expected},{fixture:probe,expected:oracle(probe)}]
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
    const sql=sqlText(input??sample.sql[o.kind])
    const question=o.kind==='orders'?'A店で注文しB店で受け取る場合、どの店舗で決済を照合しますか？':`予約のちょうど${o.hours}時間前にキャンセルすると無料ですか？`
    if(o.cardinality==='1:N')return {state:'review',message:'分割決済は対象外です。1対1の条件を確認してください。'}
    if(o.mode==='same')return {state:'same',message:'同一店舗での受け取りに限定すると、2件の例では店舗の差を検証できません。',question:'注文店舗と受取店舗は常に同じですか？'}
    const cases=casesFor(o)
    const rows=await evaluate(sql,o.kind,cases.map(c=>c.fixture))
    const [{fixture,expected}]=cases
    const actual=rows[0],diff=compare(expected,actual)
    const probes=cases.slice(1).map((c,i)=>({diff:compare(c.expected,rows[i+1]),rows:rows[i+1].length}))
    return {state:'review',fixture,expected,actual,diff,probes,allMatch:diff.ok&&probes.every(x=>x.diff.ok),question,sql,suggested:suggested(o)}
  }
  async function api(route,body){
    if(route==='config')return sample
    if(route==='meeting')return notes(body.text,body.source)
    if(route==='inspect')return inspect(options(body.options),body.sql)
    throw Error('単体版ではこの操作を利用できません。')
  }
  return {api,options,casesFor,sqlText,suggested}
})()
