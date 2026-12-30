// The scanner suggests inputs, never expected output. See ruletrace/boundaries.py.
// Shared syntax limits and cross-runtime fixtures live in samples and tests.
function scanPredicates(sql, names, limits) {
  const terms=[],seen=new Set()
  let truncated=false,partial=false
  for(const part of sql.toLowerCase().split(/\bunion\s+all\b/)){
    const fields=new Map(),aliases=new Map()
    for(const [,table,alias] of part.matchAll(/\b(?:from|join)\s+(\w+)\s+(?:as\s+)?(\w+)/g))aliases.set(table,alias)
    for(const [table,key,field] of names){
      fields.set(key,fields.has(key)?null:field)
      fields.set(table+'.'+key,field)
      if(aliases.has(table)&&!['where','order','join','inner','group'].includes(aliases.get(table)))fields.set(aliases.get(table)+'.'+key,field)
    }
    const raw=(part.match(new RegExp(limits.token,'g'))||[]).map(s=>s.replace(/\s/g,''))
    raw.push('')
    const tokens=[],stack=[]
    // CASE column WHEN n is an equality test. Never rewrite the executed query.
    for(let i=0;i<raw.length;i++){
      const token=raw[i]
      if(token==='case'){
        let field=null
        if(raw[i+1]!=='when'){
          let j=i+1
          while(raw[j]==='(')j++
          const end=j+1+(j-i-1)
          if(raw[end]==='when'&&fields.get(raw[j])&&raw.slice(j+1,end).every(t=>t===')'))field=raw[j]
          else partial=true
        }
        stack.push(field)
      }
      if(token==='end'&&stack.length)stack.pop()
      tokens.push(token)
      if(token==='when'&&stack.at(-1))tokens.push(stack.at(-1),'=')
    }
    const invalid=Symbol('unsupported predicate')
    const need=ok=>{if(!ok)throw invalid}
    function read(start){
      let i=start
      function atom(depth=0){
        need(depth<=12)
        const t=tokens[i++]
        if(t==='('){
          const value=expression(depth+1)
          need(tokens[i++]===')')
          return value
        }
        if(/^[0-9]{1,13}$/.test(t)&&Number(t)<=limits.maxValue)return [null,Number(t)]
        need(fields.get(t))
        return [fields.get(t),0]
      }
      function expression(depth=0){
        let [field,n]=atom(depth)
        if(field&&!n&&['+','-'].includes(tokens[i])){
          const sign=tokens[i++]==='+'?1:-1
          const [rhs,offset]=atom(depth)
          need(!rhs)
          n=offset*sign
        }
        return [field,n]
      }
      function integer(){
        const [rhs,n]=atom()
        need(!rhs)
        return n
      }
      let [field,offset]=expression()
      const negate=tokens[i]==='not'
      if(negate)i++
      let op=tokens[i++]
      const values=[]
      if(Object.hasOwn(limits.reverse,op)&&!negate){
        let [rhs,n]=expression()
        need(!!field!==!!rhs)
        if(rhs)[field,n,offset,op]=[rhs,offset,n,limits.reverse[op]]
        values.push(n)
      }else if(field&&op==='between'){
        values.push(integer())
        need(tokens[i++]==='and')
        values.push(integer())
      }else if(field&&op==='in'&&tokens[i++]==='('){
        for(;;){
          values.push(integer())
          if(tokens[i]===')'){i++;break}
          need(tokens[i++]===',')
        }
      }else throw invalid
      need(limits.ends.includes(tokens[i]))
      return values.map(n=>({field,op:((negate?'not ':'')+op).toUpperCase(),limit:n-offset}))
    }
    for(let idx=0;idx<tokens.length;idx++){
      if(!limits.starts.includes(tokens[idx]))continue
      let i=idx+1,values=[]
      for(;;){
        try{values=read(i);break}
        catch(e){
          if(e!==invalid)throw e
          if(tokens[i]!=='('&&tokens[i]!=='not')break
          i++
        }
      }
      if(!values.length){
        let numeric=false,field=false
        for(let j=i;j<tokens.length&&!['and','or','then','order','end','when','where',''].includes(tokens[j]);j++){
          numeric||=/^[.0-9]/.test(tokens[j])
          field||=fields.has(tokens[j])
        }
        if(field&&numeric)partial=true
      }
      for(const term of values){
        const id=term.field+'/'+term.limit
        if(term.limit<0||term.limit>limits.maxValue){partial=true;continue}
        if(seen.has(id))continue
        seen.add(id)
        if(terms.length>=limits.maxTerms)truncated=true
        else terms.push(term)
      }
    }
  }
  return {terms,truncated,partial,unavailable:[]}
}
