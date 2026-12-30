// Common validation for the interface and the local SQLite worker.
// Author-supplied schema metadata is never executed as SQL.
function customRules(policy, limits) {
  const format='カスタムルールの JSON と入力例を確認してください。'
  const names='表名と列名は半角英字または _ で始まる英数字と _ の63文字以内です。予約語と重複は使えません。'
  const values='入力行と期待値の列数・型・上限を確認してください。'
  const query='定義した表を使い、読み取り専用の SELECT を1文入力してください。'
  const output='出力の列名と順序が一致しません。AS で期待する列名を指定してください。'
  const runtime='SQL を実行できません。表名、列名、式、処理量を確認してください。'
  const need=(ok,message=format)=>{if(!ok)throw Error(message)}
  const keys=(o,fields)=>{
    const list=fields.split(' ')
    need(o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).length===list.length&&list.every(k=>Object.hasOwn(o,k)))
  }
  const label=s=>need(typeof s==='string'&&s.trim()&&[...s].length<=64&&!s.includes('\0'))
  const integer=n=>Number.isSafeInteger(n)&&Math.abs(n)<=policy.magnitude
  const sequence=(arr,limit,min=1)=>{
    need(Array.isArray(arr)&&arr.length>=min&&arr.length<=limit,values)
    return arr
  }
  function identifiers(list){
    const seen=new Set(),pattern=new RegExp('^'+policy.ident+'$')
    for(const key of list){
      need(typeof key==='string'&&pattern.test(key),names)
      const k=key.toLowerCase()
      need(!seen.has(k)&&!policy.reserved.includes(k)&&!k.startsWith('sqlite_')&&!['__proto__','constructor','prototype'].includes(k),names)
      seen.add(k)
    }
  }
  function cell(v,kind){
    if(v===null)return true
    if(typeof v==='string')return (!kind||kind==='TEXT')&&[...v].length<=256&&!v.includes('\0')
    return kind!=='TEXT'&&Number.isFinite(v)&&Math.abs(v)<=policy.magnitude&&(kind!=='INTEGER'||integer(v))
  }
  function schema(tables){
    for(const t of sequence(tables,policy.tables)){
      keys(t,'name columns')
      for(const c of sequence(t.columns,policy.columns)){
        keys(c,'name type')
        need(policy.types.includes(c.type),values)
      }
      identifiers(t.columns.map(c=>c.name))
    }
    identifiers(tables.map(t=>t.name))
  }
  function validate(record){
    keys(record,record&&Object.hasOwn(record,'sql')?'format name spec sql':'format name spec')
    need(record.format===policy.format)
    label(record.name)
    need(new TextEncoder().encode(JSON.stringify(record)).length<=policy.maxChars)
    if(Object.hasOwn(record,'sql'))need(typeof record.sql==='string'&&record.sql.trim()&&record.sql.length<=6000)
    const s=record.spec
    if(s?.kind==='threshold'){
      keys(s,'kind table id input output op limit yes no values')
      identifiers([s.table])
      identifiers([s.id,s.input,s.output])
      need(policy.ops.includes(s.op)&&[s.limit,s.yes,s.no].every(integer)&&Math.abs(s.limit)<policy.magnitude,values)
      need(sequence(s.values,policy.cases,0).every(integer)&&new Set(s.values).size===s.values.length,values)
    }else{
      keys(s,'kind tables output cases')
      need(s.kind==='cases')
      schema(s.tables)
      identifiers(sequence(s.output,policy.columns))
      for(const c of sequence(s.cases,policy.cases)){
        keys(c,'name rows expected')
        label(c.name)
        keys(c.rows,s.tables.map(t=>t.name).join(' '))
        for(const t of s.tables){
          for(const row of sequence(c.rows[t.name],policy.rows,0)){
            need(Array.isArray(row)&&row.length===t.columns.length&&row.every((v,i)=>cell(v,t.columns[i].type)),values)
          }
        }
        for(const row of sequence(c.expected,policy.outputRows,0)){
          need(Array.isArray(row)&&row.length===s.output.length&&row.every(v=>cell(v)),values)
        }
      }
    }
    return record
  }
  function plan(record,sql=''){
    const s=validate(record).spec
    if(s.kind==='cases')return {test:s,analysis:null}
    const {table,id,input,output,op,limit,yes,no}=s
    const tables=[{name:table,columns:[{name:id,type:'TEXT'},{name:input,type:'INTEGER'}]}]
    const analysis=scanPredicates(sql,[[table.toLowerCase(),input.toLowerCase(),'input']],limits)
    const fixed=[limit-1,limit,limit+1,...s.values]
    const points=new Set(fixed)
    for(const t of analysis.terms)for(const n of [t.limit-1,t.limit,t.limit+1])if(n>=0&&n<=limits.maxValue)points.add(n)
    const cases=Array.from(points,(value,i)=>{
      const rid='R'+(i+1)
      const hit={'>=':value>=limit,'>':value>limit,'<=':value<=limit,'<':value<limit,'=':value===limit,'!=':value!==limit}[op]
      return {name:String(value),value,derived:!fixed.includes(value),rows:{[table]:[[rid,value]]},expected:[[rid,hit?yes:no]]}
    })
    return {test:{tables,output:[id,output],cases},analysis}
  }
  function statement(text){
    need(typeof text==='string'&&text.length>0&&text.length<=6000&&!text.includes('\0'),query)
    const sql=text.trim().replace(/;$/,'').trim()
    const words=sql.replace(/'(?:''|[^'])*'/g,' 0 ').toLowerCase()
    need(/^select\s/.test(words)&&!/[^a-z0-9_.,=<>+*/%()\s!-]|--|\/\*/.test(words),query)
    need(words.match(/\bselect\b/g)?.length===1&&words.match(/\bfrom\b/g)?.length===1&&(words.match(/\bjoin\b/g)||[]).length<policy.tables,query)
    need(!/\b(pragma|attach|detach|insert|drop|create|update|delete|alter|with|limit|offset|union|intersect|except|cross|natural|right|full|returning|replace|cast|collate|over|window|recursive|sqlite_\w*|load_extension|like|glob|regexp|match)\b/.test(words),query)
    const source=words.split(/\bfrom\b/)[1].split(/\b(?:where|group|having|order)\b/)[0]
    need(!/[,()]/.test(source),query)
    const allowed=new Set([...policy.functions,...'select case when and or where then else in not on between having distinct'.split(' ')])
    for(const [,word] of words.matchAll(/\b(\w+)\s*\(/g))need(allowed.has(word),query)
    return sql
  }
  function parseDDL(text){
    const error='単純な CREATE TABLE と列の型を指定してください。DDL は実行しません。'
    need(typeof text==='string'&&text.trim()&&text.length<=24000,error)
    const code=text.trim().replace(/;$/,'')
    const types={int:'INTEGER',integer:'INTEGER',bigint:'INTEGER',smallint:'INTEGER',text:'TEXT',
      varchar:'TEXT',nvarchar:'TEXT',char:'TEXT',real:'REAL',float:'REAL',double:'REAL'}
    const tables=code.split(';').map(part=>{
      const create=/^create\s+table\s+(?:if\s+not\s+exists\s+)?([a-z_]\w*)\s*\(([\s\S]+)\)$/i.exec(part.trim())
      need(create,error)
      const columns=create[2].split(',').map(raw=>{
        const col=/^([a-z_]\w*)\s+([a-z]+)(?:\s*\(\s*\d{1,5}\s*\))?(?:\s+(?:not\s+null|null|primary\s+key|unique))*$/i.exec(raw.trim())
        need(col&&Object.hasOwn(types,col[2].toLowerCase()),error)
        return {name:col[1],type:types[col[2].toLowerCase()]}
      })
      return {name:create[1],columns}
    })
    schema(tables)
    return tables
  }
  const messages={format,names,values,query,output,runtime}
  return {validate,plan,cell,statement,parseDDL,schema,messages}
}
