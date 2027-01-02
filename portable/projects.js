// Project selection is explicit. Do not pick a destination based on a topic,
// restore the last project on launch, or move a pending receipt between them.
const projects=(()=>{
  const db=projectData,review=projectReview,hand=projectHandoff
  const {current,active,normal}=db,{hint,status,option}=review
  let catalog={projects:[],skipped:0,command:''},project=null,serial=0,expiry
  let needle='',scope='all'
  const pending=new Set(),downloads=new Map()
  const stops=new Map(),unconfirmed=new Map()
  let refreshId=0,writeRevision=0,afterDialog=false,reviewStopId=null,failedReadId=null
  const name=()=>project&&db.label(project)
  function reset(){
    needle='';scope='all'
    clearTimeout(expiry)
  }
  function use(p,changed=false){
    reset();project=p
    if(changed&&!db.native){pending.add(p.id);downloads.delete(p.id)}
  }
  window.addEventListener('beforeunload',e=>{
    if(pending.size){e.preventDefault();e.returnValue=''}
  })
  function skipNotice(index){
    return index.skipped?`<div class="prWarn" role="alert">${L(`${index.skipped}件を開けませんでした。元のファイルは保持されています。`,`${index.skipped} unavailable. Original files were kept.`)}</div>`:''
  }
  const visibleCount=p=>p.items.filter(active).length
  const displayState=e=>db.needsReview(current(e))?'OPEN':current(e).state
  const projectLabel=p=>(unconfirmed.has(p.id)?L('停止未確認 · ','Check sharing · '):'')+db.label(p)
  function selector(p){
    const options=catalog.projects.map(row=>option(row.id,projectLabel(row)+(pending.has(row.id)?' *':''),row.id===p?.id)).join('')
    return `<div class="prTools">
      ${p?`<label class="prPicker">${I('folder')}<select id="prSelect" aria-label="${L('プロジェクトを切り替え','Switch project')}">${options}</select></label>`:''}
      ${button('projects:new',L('新規作成','New project'),'plus','btn mini')}
      ${!db.native?button('projects:open',L('ファイルを開く','Open file'),'folder','btn mini')+
        `<input type="file" id="prFile" hidden accept=".json,application/json">`:''}
      ${!db.native&&p?button('projects:export',L('ファイルに保存','Save file'),'save',pending.has(p.id)?'btn mini primary':'btn mini'):''}
      ${db.native?button('projects:reload',L('再読込','Refresh'),'restore','btn mini'):''}
    </div>`
  }
  function start(){
    const list=catalog.projects
    return list.length?`<section class="panel prList"><div class="bar"><h2>${L('開くプロジェクトを選択','Choose a project')}</h2></div>
      ${list.map(p=>`<button class="item" data-act="projects:pick:${p.id}">
        <span>${esc(projectLabel(p))}<small>${p.accessUnknown?L('共有状態は未確認','Sharing unverified'):L(`${p.count}件 · 共有中 ${p.shared}件`,`${p.count} items · ${p.shared} shared`)}</small></span>${I('arrow')}</button>`).join('')}</section>`:
      `<div class="panel prStart">
        <div>${box('folder')}<h2>${L('明日も使う決定を、ここに。','Keep decisions for tomorrow.')}</h2>
        <p>${L('会議の結論やメールでの変更を、プロジェクトごとに残せます。次にコードを調べるときは、使ってよい最新版だけを選べます。','Keep meeting decisions and email updates by project. Choose current versions to use in your next code review.')}</p>
        <div class="prTools">${button('nav:inbox',L('M365 から取り込む','Get M365 replies'),'inbox','btn primary')}${button('projects:first',L('要点を手入力','Add a note'),'edit')}</div>
        ${hint(review.where())}</div>
        <div class="prExample"><small>${L('架空の例  /  予約サービス','EXAMPLE  /  BOOKINGS')}</small><h3>${L('キャンセル料','Cancellation fee')}</h3>
          <p><span>${L('会議','Meeting')} · v1</span><del>20%</del></p>
          <p><span>${L('メール','Email')} · v2</span><strong>25%</strong></p>
          ${badge(L('新版は共有前に確認','Review before sharing'),'blue','check')}</div>
        </div>`
  }
  function aside(p){
    const count=visibleCount(p)
    return `<aside class="prAside"><section class="panel body">
      <h2 class="inline">${box('plug')}GitHub Copilot</h2>
      <p>${L('渡す決定と質問を選び、影響するファイルや必要なテストを調べてもらいます。','Select decisions and questions to investigate affected files and tests.')}</p>
      <button class="btn primary" data-act="projects:brief" disabled>${I('right')}${L('依頼文を確認','Review brief')}<span id="prCount">0</span></button>
      ${db.native?`<div class="prDivider"></div>
        <h3>${L('直接連携','Direct access')} · MCP</h3><p id="prShared" role="status" data-count="${count}">${p.accessUnknown?L('共有状態は未確認','Sharing unverified'):L(`${count}件を共有中。許可した現行版だけを読み取れます。`,`${count} shared. Only approved current versions are readable.`)}</p>
        ${catalog.command&&!p.accessUnknown?button('projects:preview',L('共有内容と依頼文を確認','Review scope and request'),'list','btn mini'):''}
        ${button('projects:setup',L('設定例と使い方','Setup and usage'),'code','quiet')}
        ${p.accessUnknown||p.items.some(e=>e.until>Date.now())?button('projects:stopall',L('この案件の共有を全て停止','Stop all sharing'),'close','quiet prStop'):''}`:
        hint(L('直接読み取りには Windows 版と、組織で許可された MCP 設定を使います。','Direct access requires the Windows build and an approved MCP configuration.'))}
      </section><section class="panel body">
      <h3>${L('調べて残った疑問は？','Still have questions?')}</h3>
      <p>${L('コードを調べて分かった疑問を、会議やメールで確認できます。','Check open questions against meetings and mail.')}</p>
      ${button('projects:ask',L('M365 で再確認','Ask M365 again'),'chat','btn mini')}</section>
      </aside>`
  }
  // Keep the alert outside the changing workspace. Never show project
  // labels, entry text or identifiers until the user opens that project.
  function stopAlert(){
    let bar=$('#prStopAlert')
    const count=unconfirmed.size
    if(!count){bar?.remove();return}
    if(!bar){
      bar=document.createElement('div')
      bar.id='prStopAlert'
      bar.setAttribute('role','alert')
      M.before(bar)
    }
    const message=L(`${count}件の案件で共有停止を確認できません。共有が続いている可能性があります。`,
      `Sharing may still be active. Stop unconfirmed for ${count} project${count===1?'':'s'}.`)
    bar.innerHTML=`<span>${I('alarm')}${message}</span><button class="btn mini">${L('停止状況を確認','Review sharing')}</button>`
    bar.querySelector('button').onclick=()=>{
      const ids=[...unconfirmed.keys()]
      if(!ids.length||D.open)return
      if(view==='projects'){
        const current=ids.indexOf(failedReadId||project?.id)
        return show(ids[(current+1)%ids.length])
      }
      if(!confirm(L('該当の案件を開きますか？ 今の画面を離れると、受信待ちを中止し、取り込んだ回答は消えます。必要な内容を先に保存してください。',
        'Open the affected project? Leaving cancels pending receipt and clears the current reply. Save anything you need first.')))return
      reviewStopId=ids[0]
      return action('nav:projects')
    }
  }
  function reconcileStops(p){
    const targets=unconfirmed.get(p.id)
    if(!targets||p.accessUnknown)return
    for(const target of targets){
      if(!p.items.some(e=>(!target||e.id===target)&&e.until>Date.now()))targets.delete(target)
    }
    if(!targets.size){
      unconfirmed.delete(p.id)
      db.stopWarning(unconfirmed.size>0)
      stopAlert()
    }
  }
  function stopNotice(p){
    if(!unconfirmed.has(p.id))return ''
    return `<div class="prWarn" id="prStopWarning" role="alert">${L(
      '前回の共有停止を確認できませんでした。共有中の項目を確認し、停止する場合はもう一度実行してください。',
      'A previous stop was unconfirmed. Check what is still shared and retry if needed.')}</div>`
  }
  function workspace(p){
    const counts=key=>p.items.filter(e=>displayState(e)===key).length
    const choices=[['all',L('すべて','All')],...['RULE','OPEN','DROP'].map(k=>[k,status(k)+' · '+counts(k)]),
      ['changes',L('改訂あり','Revised')],...(db.native?[['shared',L('共有中','Shared')]]:[])]
    return `${p.accessUnknown?`<div class="prWarn" role="alert">${esc(db.warning('access'))}</div>`:stopNotice(p)}
      <div class="prTools">${button('nav:inbox',L('M365 で調べる','Ask M365'),'inbox','btn primary')}${p.accessUnknown?'':button('projects:add',L('要点を追加','Add item'),'plus')}</div>
      ${pending.has(p.id)?`<div class="prWarn prTools" role="status">${downloads.get(p.id)===p.generation?
        L('保存先で今回の JSON を確認してください。保存できなかった場合は再度「ファイルに保存」を押します。','Check for the new JSON file. If the download was blocked, try Save file again.')+
        button('projects:confirmfile',L('ファイルの保存を確認しました','I verified the saved file'),'check','btn mini'):
        L('このタブに未保存の変更があります。閉じる前に案件ファイルを保存してください。','This tab has unsaved changes. Save a project file before closing.')}</div>`:''}
      <div class="prGrid"><section>
      <div class="prFind">
        <input type="search" id="prSearch" autocomplete="off" maxlength="120" aria-label="${L('履歴を含めて検索','Search including history')}" placeholder="${L('見出し・要約・変更履歴を検索','Search titles, summaries and history')}" value="${esc(needle)}">
        <select id="prFilter" aria-label="${L('絞り込み','Filter')}">${choices.map(([s,label])=>option(s,label,s===scope)).join('')}</select>
      </div><div id="prEntries"></div></section>${aside(p)}</div>`
  }
  function card(item,historyMatch){
    const v=current(item),shared=active(item),id=item.id,discard=v.state==='DROP',held=db.needsReview(v)
    const stamp=v.date==='-'?L('日付不明','Date unknown'):v.date
    const date=v.source==='MANUAL'?L('手入力','Manual'):receipt.names()[v.source]
    const until=new Date(item.until).toLocaleString(lang==='ja'?'ja-JP':'en-US',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})
    const meta=project.accessUnknown?L('共有状態は未確認','Sharing unverified'):shared?L(`共有中 · ${until}まで`,`Shared until ${until}`):
      item.until>Date.now()?L('共有保留','On hold'):item.until?L('共有期限切れ','Expired'):L('非共有','Private')
    const state=displayState(item)
    return `<article class="panel prCard" data-state="${state}">
      <div class="prMeta">${badge(status(state),state==='RULE'?'green':discard?'':'warn')}
        <span>${date} · ${esc(stamp)} · v${item.versions.length}</span>
        ${db.native?badge(meta,shared?'blue':''):''}</div>
      <h3 dir="auto">${esc(item.title)}</h3><p dir="auto">${esc(v.summary)}</p>
      ${held?hint(L('未決を示す表現があります。「更新」で要確認として保存するか、根拠を確認して要約を修正してください。','This saved decision looks unresolved. Revise it as a question or check the source and update the summary.')):''}
      ${v.note?`<div class="prNote">${I('diff')}<span>${esc(v.note)}</span></div>`:''}
      ${historyMatch?hint(L('検索語は旧版にあります。ここには現行版を表示しています。','Match in history. This card shows the current version.')):''}
      <div class="prTools">${button('projects:history:'+id,L('履歴','History'),'clock','quiet')}
        ${project.accessUnknown?'':button('projects:edit:'+id,L('更新','Revise'),'edit','quiet')}
        ${button('projects:ask:'+id,L('再確認','Ask M365'),'chat','quiet')}</div>
      ${discard||held||project.accessUnknown?'':`<div class="prChoose"><label><input type="checkbox" name="prInclude" value="${id}">${v.state==='OPEN'?L('質問として含める','Include as a question'):L('依頼文に含める','Include in brief')}</label>
      ${db.native?shared?button('projects:stop:'+id,L('共有を停止','Stop sharing'),'close','btn mini prStop'):
        button('projects:share:'+id,L('この版を共有','Share this version'),'plug','btn mini'):''}</div>`}
    </article>`
  }
  function selected(){
    const ids=new Set([...M.querySelectorAll('input[name=prInclude]:checked')].map(el=>el.value))
    return project.items.filter(e=>ids.has(e.id)&&current(e).state!=='DROP'&&!db.needsReview(current(e)))
  }
  function updateCount(){
    const count=selected().length
    $('#prCount').textContent=count
    $('[data-act="projects:brief"]').disabled=!count
  }
  function list(){
    const q=normal(needle)
    const match=v=>[v.summary,v.note,v.date,review.detail(v)].some(s=>normal(s).includes(q))
    const items=project.items.slice().reverse().sort((a,b)=>current(b).at-current(a).at)
    const cards=items.map(item=>{
      const v=current(item)
      if(!(scope==='all'||scope===displayState(item)||scope==='changes'&&item.versions.length>1||scope==='shared'&&active(item)))return ''
      const earlier=!normal(item.title).includes(q)&&!match(v)
      if(earlier&&!item.versions.some(match))return ''
      return card(item,earlier)
    }).join('')
    $('#prEntries').innerHTML=cards||`<div class="panel body prEmpty">${items.length?
      L('一致する要点はありません。','No matching items.'):
      L('まだ要点がありません。M365 の回答から「プロジェクトに残す」を選ぶか、要点を追加してください。','No entries yet. Keep a reply from M365 or add an item manually.')}</div>`
    $('#prEntries').onchange=updateCount
    updateCount()
    stopControls()
  }
  function render(){
    const p=project
    if(p)reconcileStops(p)
    M.innerHTML=`<section class="projects">
      <div class="hgroup"><div><h1>${p?esc(db.label(p)):L('プロジェクト','Projects')}</h1>
      <div class="prSub">${p?(db.native?L('端末内に保存 · 許可した版だけを共有','On this device · share only approved versions'):L('タブ内で作業 · ファイルで再開','Work in this tab · reopen from file')):
        L('資料から選んだ要点と、その変更を残します。','Keep selected findings and track their changes.')}</div></div>${selector(p)}</div>
      ${skipNotice(catalog)}${p?workspace(p):start()}</section>`
    let fileRequest=0
    if($('#prFile'))$('#prFile').onchange=async event=>{
      const f=event.target.files[0]
      event.target.value=''
      if(!f)return
      const request=++fileRequest
      const live=()=>request===fileRequest&&event.target.isConnected&&view==='projects'&&!D.open
      try{
        const saved=await db.restore(f,live)
        if(saved&&live()){use(saved);await show()}
      }catch(e){if(live())error(e)}
    }
    clearTimeout(expiry)
    if(!p){
      if(db.native&&catalog.nextExpiry)expiry=setTimeout(refresh,Math.max(10,catalog.nextExpiry-Date.now()+25))
      return
    }
    $('#prSelect').onchange=e=>show(e.target.value)
    $('#prSearch').oninput=e=>{needle=e.target.value;list()}
    $('#prFilter').onchange=e=>{scope=e.target.value;list()}
    list()
    const times=p.items.filter(active).map(e=>e.until)
    if(times.length)expiry=setTimeout(()=>{
      if(view==='projects'&&project===p&&$('#prEntries'))render()
    },Math.max(10,Math.min(...times)-Date.now()+25))
  }
  // Recheck native permissions when the operator returns. A focus event must
  // not replace a draft, switch projects, or race a write or a newer read.
  async function refresh(){
    const anchor=$('.projects')
    if(!db.native||view!=='projects'||!anchor||document.hidden||stops.has(project?.id))return
    if(D.open){afterDialog=true;return}
    const seq=++refreshId,p=project
    const live=()=>{
      if(seq!==refreshId||!anchor.isConnected||view!=='projects'||p!==project||stops.has(p?.id))return false
      if(D.open){afterDialog=true;return false}
      return true
    }
    try{
      const next=p?await db.read(p.id):await db.index()
      if(!live())return
      if(p){
        if(!$('#prShared').hasAttribute('aria-busy')&&JSON.stringify(next)===JSON.stringify(p)&&
           visibleCount(p)===Number($('#prShared').dataset.count))return
        project=next
      }else catalog=next
      render()
    }catch{
      if(!live())return
      M.innerHTML=`<div class="panel body"><p role="alert">${L('共有状態を確認できません。共有が続いている可能性があります。再読込してください。',
        'Could not verify sharing. Access may still be active. Refresh to check.')}</p>${button('projects:reload',L('再読込','Retry'),'restore')}</div>`
    }
  }
  window.addEventListener('focus',refresh)
  document.addEventListener('visibilitychange',refresh)
  document.addEventListener('close',e=>{
    if(e.target===D&&afterDialog){afterDialog=false;refresh()}
  },true)
  async function show(id=reviewStopId||project?.id){
    reviewStopId=null
    const seq=++serial,revision=writeRevision
    afterDialog=false
    clearTimeout(expiry)
    const here=()=>view==='projects'&&seq===serial
    M.innerHTML=`<p role="status">${L('プロジェクトを確認中…','Checking projects…')}</p>`
    try{
      const index=await db.index()
      const found=id&&index.projects.some(p=>p.id===id)
      const p=found?await db.read(id):null
      if(!here())return
      if(writeRevision!==revision)return show(id)
      catalog=index
      failedReadId=!found&&unconfirmed.has(id)?id:null
      if(id!==project?.id||p?.generation!==project?.generation)reset()
      project=p;render()
    }catch(e){
      if(!here())return
      failedReadId=id
      M.innerHTML=`<div class="panel body"><p role="alert">${esc(e.message)}</p>${button('projects:reload',L('再読込','Retry'),'restore')}</div>`
    }
  }
  function stopControls(){
    const op=stops.get(project?.id)
    if(!op)return
    $('#prShared').setAttribute('aria-busy','true')
    $('#prShared').textContent=(op.all?L('この案件の共有を全て停止中…','Stopping all sharing…'):
      L('選んだ項目の共有を停止中…','Stopping sharing for this item…'))+
      L(' 完了までアプリを閉じないでください。',' Keep the app open until this finishes.')
    for(const el of M.querySelectorAll('[data-act^="projects:"]'))
      el.disabled=el.dataset.act!=='projects:stopall'||op.all
  }
  async function stopSharing(p,item){
    const running=stops.get(p.id)
    if(running){
      if(!item)running.all=true
      stopControls()
      return
    }
    const op={all:!item},request=serial
    stops.set(p.id,op)
    ++refreshId
    let next=p,verified=false
    try{
      if(stops.size===1)db.stopPending(true)
      stopControls()
      // Only stop-all may follow an individual stop. Carry forward precisely
      // the generation we wrote; never replay a write over a concurrent edit.
      let target=item
      for(;;){
        const saved=await hand.access(next,target,0)
        next=await db.read(p.id)
        if(next.accessUnknown||next.generation!==saved.generation||
           (target?next.items.find(e=>e.id===target.id)?.until!==0:next.items.some(e=>e.until!==0)))break
        if(!target||!op.all){verified=true;break}
        target=null
      }
    }catch{
      // A timeout or conflict is not proof that access ended.
    }finally{
      if(!verified){
        if(!unconfirmed.has(p.id))unconfirmed.set(p.id,new Set())
        unconfirmed.get(p.id).add(op.all?'':item.id)
        db.stopWarning(true)
        stopAlert()
      }else reconcileStops(next)
      stops.delete(p.id)
      ++writeRevision
      if(!stops.size)db.stopPending(false)
    }
    const failure=L('共有の停止を確認できません。再読込後に共有状態を確認し、必要なら再試行してください。','Could not confirm the stop. Check access after reloading and retry if needed.')
    if(view!=='projects'||request!==serial||project!==p){
      if(view==='projects'&&project?.id===p.id){
        if(!verified&&$('#prShared'))toast(failure)
        refresh()
      }
      return
    }
    if(!verified){
      toast(failure)
      return show()
    }
    project=next
    render()
    const count=visibleCount(next)
    toast(op.all?L(`「${db.label(p)}」の共有を全て停止しました。以前のコピーは回収できません。`,`Stopped all sharing in ${db.label(p)}. Previous copies cannot be recalled.`):
      L(`「${item.title}」の共有を停止しました。残り${count}件を共有中です。以前のコピーは回収できません。`,
        `Stopped sharing “${item.title}”. ${count} still shared. Previous copies cannot be recalled.`))
  }
  function saved(p){
    use(p,true);show()
    toast(db.native?L('非共有で保存しました。','Saved privately.'):L('このタブに残しました。','Kept in this tab.'))
  }
  async function capture(row,practice,onSaved){
    const anchor=$('#inboxResult')
    if(!anchor||!['RULE','OPEN','DROP'].includes(row?.state))return
    const done=p=>{
      use(p,true)
      onSaved()
      const area=$('#prSaved')
      if(area){
        area.innerHTML=`<div class="prSaved">${I('check')}<span>${esc(db.label(p))} · ${db.native?L('非共有で保存済み','Saved privately'):L('このタブに保存中。閉じる前に書き出してください。','Kept in this tab. Save a file before closing.')}</span>
          ${button('nav:projects',L('案件を開く','Open project'),'right','btn mini')}</div>`
        area.scrollIntoView({block:'nearest'})
      }
    }
    // Bind all reads to this exact reply and dialog. Picking a different
    // project starts a fresh review, including the item and acknowledgement.
    const edit=p=>review.edit(p,row,null,practice,done,()=>choose())
    const title=L('保存先を選択','Choose a project')
    async function choose(first=false){
      modal(title,`<p id="prLoading" role="status">${L('保存先を確認中…','Checking destinations…')}</p>`)
      const loading=$('#prLoading')
      try{
        const index=await db.index()
        if(!loading.isConnected||!anchor.isConnected)return
        if(first&&!index.projects.length&&!index.skipped)return edit(null)
        modal(title,`<div class="prForm">${skipNotice(index)}
          ${hint(L('この回答の保存先を選んでください。','Choose a destination for this reply.'))}
          ${index.projects.map(p=>`<button class="item" data-target="${p.id}">${esc(db.label(p))}${I('arrow')}</button>`).join('')}
          <button class="item" data-target="">${L('新しいプロジェクト','New project')}${I('plus')}</button>
          ${db.native?'':`<button class="item" id="prOpenHere">${L('ファイルをこのタブで開く','Open a file in this tab')}${I('folder')}</button><input type="file" id="prHereFile" accept=".json,application/json" hidden>`}</div>`)
        let selection=0
        async function pick(el,file){
          const request=++selection
          const live=()=>request===selection&&el.isConnected&&anchor.isConnected
          try{
            const p=file?await db.restore(file,live):el.dataset.target?await db.read(el.dataset.target):null
            if(live())edit(p)
          }catch(e){if(live())error(e)}
        }
        for(const el of D.querySelectorAll('[data-target]'))el.onclick=()=>pick(el)
        if(!db.native){
          $('#prOpenHere').onclick=()=>$('#prHereFile').click()
          $('#prHereFile').onchange=e=>{
            const f=e.target.files[0]
            e.target.value=''
            if(f)pick(e.target,f)
          }
        }
      }catch(e){if(loading.isConnected){loading.textContent='';error(e)}}
    }
    if(!project)return choose(true)
    edit(project)
  }
  async function act(cmd,id){
    const p=project,item=p?.items.find(e=>e.id===id)
    const changed=next=>{use(next);return show()}
    if(cmd==='reload')return show(failedReadId||project?.id)
    if(cmd==='pick')return show(id)
    if(cmd==='new')return review.create(saved)
    if(cmd==='first')return review.edit(null,null,null,false,saved)
    if(cmd==='open')return $('#prFile').click()
    if(!p)return
    if(cmd==='export')return hand.exportFile(p,()=>{
      downloads.set(p.id,p.generation);render()
    })
    if(cmd==='confirmfile'&&downloads.get(p.id)===p.generation){
      pending.delete(p.id);downloads.delete(p.id);render()
      return
    }
    if(cmd==='add')return review.edit(p,null,null,false,saved)
    if(cmd==='edit'&&item)return review.edit(p,null,item,false,saved)
    if(cmd==='history'&&item)return review.history(item)
    if(cmd==='ask')return hand.followup(item)
    if(cmd==='brief'){
      const anchor=$('#prEntries'),items=selected()
      return hand.brief(p,items,()=>anchor.isConnected&&project===p&&
        selected().map(i=>i.id).join(',')===items.map(i=>i.id).join(','))
    }
    if(!db.native)return
    if(cmd==='preview'&&catalog.command){
      const anchor=$('#prEntries')
      return hand.preview(p,()=>anchor.isConnected&&project===p)
    }
    if(cmd==='setup')return hand.setup(p,catalog.command)
    if(cmd==='configcopy')return copyField($('#prConfig'))
    if(cmd==='share'&&item&&catalog.command)return hand.grant(p,item,changed)
    if(cmd==='share')return hand.setup(p,'')
    if(cmd==='stop'&&item||cmd==='stopall')return stopSharing(p,cmd==='stop'?item:null)
  }
  function reconcile(previous){
    if(view==='projects'&&project===previous&&$('#prEntries'))show()
  }
  return {show,act,capture,name,reconcile,stopAlert}
})()
