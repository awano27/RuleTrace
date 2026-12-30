// The worker starts with the pinned sql.js inline WASM distribution, embedded at build time.
// Each message gets fresh databases and the host terminates the worker after the reply.
const tables = {
  orders: 'order_id TEXT, order_store TEXT, pickup_store TEXT, order_no TEXT, order_amount INTEGER',
  payments: 'payment_id TEXT, pay_store TEXT, ref_no TEXT, amount INTEGER',
  bookings: 'booking_id TEXT, minutes_left INTEGER'
}

function validate(sql, kind) {
  const s = sql.trim().replace(/;$/, '').trim()
  const words = s.replace(/'(?:[OPB]\d+|)'/g, '')
  if (s.length>6000 || !/^select\s/i.test(s) || /[^a-zA-Z0-9_.,=<>+*/%()\s!-]|--|\/\*/.test(words) ||
      /\b(pragma|attach|detach|insert|drop|create|update|delete|alter|with|limit|offset|group|having|intersect|except|left|right|outer|cross|natural|returning|replace|cast|collate|sqlite_\w+|load_extension)\b/i.test(words)) return false
  for (const match of words.matchAll(/\b(\w+)\s*\(/g)) {
    if (!/^(abs|coalesce|ifnull|nullif|round|select|case|when|and|or|where|then|else|between|in|not|on)$/i.test(match[1])) return false
  }
  const parts = s.split(/\bunion\s+all\b/i)
  if (parts.length>3 || parts.some(x=>/\bunion\b/i.test(x))) return false
  return parts.every(part=>{
    if ((part.match(/\bselect\b/gi)||[]).length!==1 || (part.match(/\bfrom\b/gi)||[]).length!==1) return false
    const from=part.trim().split(/\bfrom\s+/i)[1]?.split(/\s+(?:where|order\s+by)\b/i)[0].trim()
    if (!from) return false
    if (kind==='cancel') return /^bookings$/i.test(from)
    const join=/^(orders|payments)\s+(?:as\s+)?(\w+)\s+(?:inner\s+)?join\s+(orders|payments)\s+(?:as\s+)?(\w+)\s+on\s+(.+)$/is.exec(from.toLowerCase())
    if (!join || join[1]===join[3] || join[2]===join[4]) return false
    return join[5].split(/\s+and\s+/i).every(term=>{
      const pair=/^(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)$/i.exec(term.trim())
      if (!pair || pair[1]===pair[3] || ![join[2],join[4]].includes(pair[1]) || ![join[2],join[4]].includes(pair[3])) return false
      const numeric = col=>col==='order_amount'||col==='amount'
      return numeric(pair[2])===numeric(pair[4])
    })
  })
}

function execute(SQL,data,sql,kind,checkColumns) {
  const db = new SQL.Database()
  try {
    for (const [table,rows] of Object.entries(data)) {
      db.run('CREATE TABLE '+table+' ('+tables[table]+')')
      for (const row of rows) db.run('INSERT INTO '+table+' VALUES ('+row.map(()=>'?').join(',')+')',row)
    }
    db.run('PRAGMA query_only=ON')
    const stmt=db.prepare(sql)
    const result=[]
    try {
      if (checkColumns&&stmt.getColumnNames().map(k=>k.toLowerCase()).join(',')!=='booking_id,fee_rate')throw Error()
      if (stmt.getColumnNames().length!==(kind==='orders'?3:2)) throw Error()
      while(stmt.step()){
        const row=stmt.get()
        if(result.length>=500 || !Number.isSafeInteger(row.at(-1)) ||
            Math.abs(row.at(-1))>1e15 || row.slice(0,-1).some(v=>typeof v!=='string'||v.length>256)) throw Error()
        result.push(row)
      }
    } finally {stmt.free()}
    return result
  } finally {db.close()}
}

self.onmessage=async ({data:{sql,kind,inputs,checkColumns}})=>{
  if (kind!=='custom' && !validate(sql,kind)) return self.postMessage({message:'対応する読み取り専用の SELECT を1文入力してください。注文と決済は別名付きの等値 JOIN を使います。'})
  if (kind!=='custom' && !inputs.length) return self.postMessage({rows:[]})
  let SQL
  try {SQL=await initSqlJs()}catch{
    return self.postMessage({message:'このブラウザーでは SQLite を起動できません。組織の設定を変更せず、テキスト版の手順をお使いください。'})
  }
  if(kind==='custom'){
    try{self.postMessage({rows:runCustom(SQL,inputs,sql)})}
    catch(e){self.postMessage({message:e.message})}
    return
  }
  try {
    const rows=inputs.map(data=>execute(SQL,data,sql,kind,checkColumns))
    self.postMessage({rows})
  } catch {
    self.postMessage({message:'SQLite で実行できません。見本の表名、列名、出力の順序と型を確認してください。'})
  }
}
