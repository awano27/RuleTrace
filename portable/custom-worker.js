// Executed only inside the terminable, network-isolated worker.
function runCustom(SQL,record,text){
  const rules=customRules(workerPolicy.custom,workerPolicy.boundaries)
  const sql=rules.statement(text)
  const {test}=rules.plan(record,sql)
  return test.cases.map(c=>{
    const db=new SQL.Database()
    try{
      for(const t of test.tables){
        const name='"'+t.name+'"'
        const cols=t.columns.map(v=>'"'+v.name+'" '+v.type).join(',')
        db.run('CREATE TABLE '+name+' ('+cols+')')
        const insert='INSERT INTO '+name+' VALUES ('+t.columns.map(()=>'?').join(',')+')'
        for(const row of c.rows[t.name])db.run(insert,row)
      }
      db.run('PRAGMA query_only=ON')
      const stmt=db.prepare(sql),rows=[]
      try{
        const columns=stmt.getColumnNames()
        if(columns.length!==test.output.length||columns.some((v,i)=>v.toLowerCase()!==test.output[i].toLowerCase()))throw Error(rules.messages.output)
        while(stmt.step()){
          const row=stmt.get()
          if(rows.length>=workerPolicy.custom.outputRows||!row.every(v=>rules.cell(v)))throw Error(rules.messages.values)
          rows.push(row)
        }
      }finally{stmt.free()}
      return rows
    }catch(e){
      if(Object.values(rules.messages).includes(e.message))throw e
      throw Error(rules.messages.runtime)
    }finally{db.close()}
  })
}
