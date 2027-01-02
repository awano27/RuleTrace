// File mode keeps only explicitly reviewed records, in this tab. WebView2
// sends small commands (never whole replacement files) to the Windows host.
const projectData=(()=>{
  const host=document.querySelector('meta[name="ruletrace-host"]')?.content==='windows'?window.chrome?.webview:null
  const local=new Map(),requests=new Map()
  const makeId=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('')
  const validId=s=>typeof s==='string'&&/^[a-f0-9]{32}$/.test(s)
  const normal=s=>s.normalize('NFKC').replace(/\s+/g,' ').trim().toUpperCase()
  const current=item=>item.versions.at(-1)
  // Capitalization, full/half width and spacing can matter in API paths or labels.
  const same=(a,b)=>a.state===b.state&&a.summary===b.summary
  const active=item=>item.until>Date.now()&&current(item).state!=='DROP'&&!needsReview(current(item))
  const checks=new Map()
  function flagged(key,s){
    if(!checks.has(key))checks.set(key,cfg.privacy[key].map(pattern=>new RegExp(pattern,'i')))
    const value=s.normalize('NFKC')
    return checks.get(key).some(re=>re.test(value))
  }
  function sensitive(...texts){
    return texts.some(text=>flagged('sensitive',text))
  }
  function needsReview(v){
    return v.state==='RULE'&&(flagged('pendingDecision',normal(v.summary))||flagged('unresolved',normal(v.summary)))
  }
  function resolved(v,previous,history=false){
    if(v.state!=='RULE')return
    const unchanged=previous&&previous.state!=='RULE'&&normal(previous.summary)===normal(v.summary)
    require(!unchanged&&!flagged('unresolved',v.summary)&&(history||!needsReview(v)),'unresolved')
  }
  function warning(code){
    return ({
      sensitive:L('連絡先、リンク、秘密情報、または指示文の疑いがあります。該当部分を削除し、要点だけを記入してください。','Remove possible contact details, links, secrets or embedded instructions. Keep only the requirement.'),
      duplicate:L('状態と要約が現行版と同じです。重複する版は作りません。','Same status and summary as the current version. No duplicate created.'),
      unresolved:L('未決・撤回の内容です。決定にするには、確認できた新しい条件を要約に記入してください。','This item appears unresolved or withdrawn. Enter the newly confirmed condition before marking it as a decision.'),
      changed:L('別の画面で更新されました。変更は保存していません。案件を開き直し、最新版と比べてください。','The project changed elsewhere. Your change was not saved. Reopen and compare the latest version.'),
      exists:L('同じ名前または識別子をすでに使用しています。既存の内容を保持しました。','This name or ID is already in use. The existing data was kept.'),
      catalog:L('開けない案件があり、同名の案件がないか確認できません。新規作成を中止しました。プロジェクトを再読込してからやり直してください。','A project could not be read. We could not check for a duplicate name, so nothing was created. Refresh Projects and try again.'),
      limit:L('案件ごとに100項目、合計400版まで保存できます。','Each project can contain up to 100 items and 400 revisions.'),
      access:L('共有状態を確認できません。直接読み取りを保留しています。案件を再読込し、解消しなければ「この案件の共有を全て停止」で許可を解除してください。','Sharing is unverified. Direct reads are on hold. Refresh the project. If this persists, use Stop all sharing to clear its permissions.'),
      storage:L('保存先を確認できません。共有状態の変更も確認できていません。再読込して確認してください。必要な内容は許可された場所に控えてください。','Storage unavailable. Sharing changes are unconfirmed. Reload to check. Keep any needed edits in an approved location.'),
      invalid:L('内容・形式・日付を確認してください。既存のデータは変更していません。','Check the content, format and date. Existing data was preserved.')
    })[code]||L('操作を完了できませんでした。','Could not complete the action.')
  }
  function require(ok,code='invalid'){if(!ok)throw Error(warning(code))}
  function fields(o,keys){
    require(o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join(' ')===keys.split(' ').sort().join(' ')&&
      Object.keys(o).length===keys.split(' ').length)
  }
  function line(value,max,optional=false){
    require(typeof value==='string'&&(optional||value.length>0)&&value.length<=max&&value===value.trim()&&
      !/[\r\n\u2028\u2029]/.test(value))
    require(!sensitive(value),'sensitive')
  }
  function dateOK(date){
    return date==='-'||typeof date==='string'&&/^(?!0000)\d{4}-\d{2}-\d{2}$/.test(date)&&
      Number.isFinite(Date.parse(date))&&new Date(date).toISOString().slice(0,10)===date
  }
  function validate(project,allowAccess=false){
    const unknown=allowAccess&&project?.accessUnknown===true
    fields(project,unknown?'id name generation items accessUnknown':'id name generation items')
    line(project.name,60)
    require(validId(project.id)&&Number.isSafeInteger(project.generation)&&project.generation>0&&Array.isArray(project.items))
    require(project.items.length<=100,'limit')
    const ids=new Set(),titles=new Set()
    let revisions=0
    for(const item of project.items){
      fields(item,'id title versions until')
      line(item.title,64)
      require(validId(item.id)&&!ids.has(item.id)&&!titles.has(normal(item.title)))
      ids.add(item.id);titles.add(normal(item.title))
      require(Array.isArray(item.versions)&&item.versions.length>0)
      revisions+=item.versions.length
      require(revisions<=400,'limit')
      let previous
      for(const v of item.versions){
        fields(v,'state source date summary note at')
        line(v.summary,500);line(v.note,120,true)
        require(['RULE','OPEN','DROP'].includes(v.state)&&[...receipt.kinds,'MANUAL'].includes(v.source)&&dateOK(v.date))
        require(Number.isSafeInteger(v.at)&&v.at>0&&v.at<=8640000000000000)
        require(previous||v.state!=='DROP'&&!v.note)
        require(!previous||!same(v,previous),'duplicate')
        // The native store already validated its old history. A legacy
        // mixed-language decision may now be on hold, but is still readable.
        if(!allowAccess||!needsReview(v))resolved(v,previous,true)
        previous=v
      }
      require(item.until===0||allowAccess&&!unknown&&Number.isSafeInteger(item.until)&&item.until>0&&previous.state!=='DROP')
    }
    return project
  }
  host?.addEventListener('message',event=>{
    const r=event.data
    if(r?.channel==='projects'&&requests.has(r.token))requests.get(r.token)(r)
  })
  function send(data){
    const token=receipt.key()
    return new Promise((resolve,reject)=>{
      const done=({value,error})=>{
        requests.delete(token);clearTimeout(timeout)
        if(error)reject(Error(warning(error)))
        else resolve(value)
      }
      const timeout=setTimeout(()=>done({error:'storage'}),12000)
      requests.set(token,done)
      try{host.postMessage('project:'+token+':'+JSON.stringify(data))}
      catch{done({error:'storage'})}
    })
  }
  // A short local label also distinguishes pre-existing duplicates. Never
  // modify a project's name or include this label in a copied brief.
  let ambiguousPrefixes=new Set()
  function label(p){
    if(!host)return p.name
    const prefix=p.id.slice(0,8)
    return '['+(ambiguousPrefixes.has(prefix)?p.id:prefix)+'] '+p.name
  }
  async function index(){
    if(host){
      const data=await send({op:'index'})
      const prefixes=new Set(),ambiguous=new Set()
      for(const row of data.projects){
        const key=row.id.slice(0,8)
        if(prefixes.has(key))ambiguous.add(key)
        prefixes.add(key)
      }
      ambiguousPrefixes=ambiguous
      return data
    }
    const projects=Array.from(local.values(),p=>({id:p.id,name:p.name,count:p.items.length,shared:0}))
    return {projects,skipped:0,command:''}
  }
  async function read(id){
    require(validId(id))
    const p=host?await send({op:'read',id}):local.get(id)
    require(p&&p.id===id,'storage')
    return validate(p,!!host)
  }
  function available(id,name){
    require(!local.has(id)&&![...local.values()].some(p=>normal(p.name)===normal(name)),'exists')
  }
  async function commit(base,action){
    const data={...action,id:base?.id||'',generation:base?.generation||0}
    if(host){
      try{return validate(await send(data),true)}
      catch(e){
        if(base&&!(action.op==='access'&&action.hours===0))projects.reconcile(base)
        throw e
      }
    }
    require(['create','append'].includes(action.op))
    if(base)require(local.get(base.id)?.generation===base.generation,'changed')
    const p=base?structuredClone(base):{id:makeId(),name:action.name,generation:0,items:[]}
    if(!base)available(p.id,p.name)
    if(action.op==='append'){
      const {entry,title,source,state,summary,date,note}=action
      let item=p.items.find(i=>i.id===entry)
      if(!entry){
        require(!p.items.some(i=>normal(i.title)===normal(title)),'exists')
        item={id:makeId(),title,versions:[],until:0}
        p.items.push(item)
      }
      require(item&&item.title===title)
      resolved({state,summary},current(item))
      item.versions.push({state,summary,source,date,note,at:Date.now()})
    }
    ++p.generation
    local.set(p.id,validate(p))
    return p
  }
  function serialize(p){
    require(!host)
    return JSON.stringify({format:'ruletrace.project/1',project:validate(p)},null,2)
  }
  async function restore(file,stillOpen=()=>true){
    require(!host&&file.size<=2000000)
    let data
    try{data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()))}
    catch{throw Error(warning('invalid'))}
    fields(data,'format project')
    require(data.format==='ruletrace.project/1')
    const p=validate(data.project)
    if(!stillOpen())return null
    available(p.id,p.name)
    local.set(p.id,p)
    return p
  }
  function stopPending(busy){host?.postMessage(busy?'stopping':'settled')}
  function stopWarning(active){host?.postMessage(active?'stop-unconfirmed':'stop-cleared')}
  return {native:!!host,normal,current,active,same,sensitive,needsReview,resolved,warning,line,dateOK,read,index,commit,serialize,restore,stopPending,stopWarning,label}
})()
