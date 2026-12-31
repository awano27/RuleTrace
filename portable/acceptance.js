// Operator observations only. Keep workflows separate, including I6, and
// never promote a local rehearsal or model answer to proof of a connection.
const handoffChecks=(()=>{
  const sheets=new Map()
  const unsaved=new Set()
  let loadId=0
  window.addEventListener('beforeunload',e=>{
    if(unsaved.size){e.preventDefault();e.returnValue=''}
  })
  const route={evidence:'local',intake:'I1',delivery:'brief'}
  const sourceIds=['S1','S2','S3','S4']
  let requested=[...sourceIds]
  const versions=['V1','V2','V3','V4']
  const local=()=>route.evidence==='local'
  const realSources=()=>route.evidence==='sources'
  const once=()=>route.delivery==='once'
  const direct=()=>route.delivery==='mcp'
  const routeKey=()=>local()?'local':[route.evidence,route.intake,route.delivery,...(realSources()?requested:[])].join('.')
  const outcomes=()=>({
    NOT_RUN:L('未実施・未確認','Not checked'),PASS:L('合格','Pass'),
    FAIL:L('不合格','Fail'),BLOCKED:L('制限あり','Blocked')
  })
  const causes=()=>({
    unspecified:L('理由を選択','Select reason'),policy:L('利用規定・権限','Policy or permission'),
    environment:L('契約・端末','Plan or device'),unavailable:L('未接続・呼び出し不可','Unavailable or not called'),
    evidence:L('根拠不足','Insufficient evidence'),format:L('形式・取り込み','Format or intake'),
    content:L('内容・版の違い','Content or version mismatch'),storage:L('保存・再開','Storage or reopening'),
    scope:L('共有範囲の違い','Sharing scope'),model:L('回答の解釈','Model interpretation'),
    other:L('その他','Other')
  })
  function sheet(){
    const key=routeKey()
    if(!sheets.has(key))sheets.set(key,{rows:{},witness:false,continuous:false})
    return sheets.get(key)
  }
  function sections(method=route,sources=requested){
    const results=[]
    const rehearsal=method.evidence==='local',mcp=method.delivery==='mcp'
    const group=(name,title,ids)=>results.push({name,title,ids})
    if(method.evidence==='sources')group('sources',L('元資料との照合','Check original sources'),sources)
    const intake=rehearsal?['I4','I5']:[method.intake,'I4','I5',...(method.intake==='I1'?[]:['I6'])]
    group('intake',L('回答の取り込み','Check intake'),intake)
    if(!rehearsal&&method.delivery==='once'){
      group('delivery',L('一度だけ渡す','One-time handoff'),['H0'])
      return results
    }
    group('project',L('案件の保存と改訂','Save and revise'),versions)
    if(!rehearsal)group('delivery',mcp?L('直接読み取り','Direct reads'):L('依頼文の引き渡し','Review and paste'),
      mcp?['G1','G2','G3']:['H1','H2'])
    group('development',L('開発と再調査','Investigate and follow up'),rehearsal?['D2']:['D1','D2'])
    if(!rehearsal&&mcp)group('revocation',L('改訂・停止・期限','Revise, stop and expire'),['G4','G5','G6','G7','G8'])
    return results
  }
  const row=id=>sheet().rows[id]||{result:'NOT_RUN'}
  const allIds=()=>sections().flatMap(s=>s.ids)
  // The intake and handoff can work even if a source was inaccessible or
  // the model missed a bug. Never promote separate trials to a single run.
  const onRoute=id=>/^[IVHG]/.test(id)
  const passed=ids=>ids.every(id=>row(id).result==='PASS')
  const routeReady=()=>!local()&&passed(allIds().filter(onRoute))
  const attested=()=>routeReady()&&sheet().witness
  const fullReady=()=>realSources()&&!once()&&attested()&&passed(allIds())
  const fullRun=()=>fullReady()&&sheet().continuous
  const stagesById={sources:/^S/,intake:/^I/,handoff:/^[VHG]/,development:/^D/}
  function stages(){
    if(local())return {}
    const ids=allIds(),results={}
    for(const [key,pattern] of Object.entries(stagesById)){
      const group=ids.filter(id=>pattern.test(id))
      if(group.length)results[key]=['FAIL','BLOCKED','NOT_RUN','PASS'].find(code=>group.some(id=>row(id).result===code))
    }
    return results
  }
  function report(){
    // No raw input, account name, path, project IDs, reply or free text.
    return {format:'ruletrace-app-check/1',version:sheet().from||cfg.version,method:routeKey(),
      results:Object.fromEntries(allIds().map(id=>[id,row(id)])),
      stage_results:stages(),route_pass_self_reported:attested(),
      source_to_development_self_reported:fullRun(),
      service_connection_verified:false}
  }
  // Parse into a separate sheet. Only fixed choices can enter the UI; never
  // trust a file as evidence of a connection or a user's acknowledgement.
  function decode(data){
    function check(ok){if(!ok)throw Error('invalid')}
    function fields(value,keys){
      check(value&&typeof value==='object'&&!Array.isArray(value)&&
        Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k)))
    }
    fields(data,['format','version','method','results','stage_results','route_pass_self_reported',
      'source_to_development_self_reported','service_connection_verified'])
    check(data.format==='ruletrace-app-check/1'&&[cfg.version,'0.7.0-preview'].includes(data.version)&&
      data.service_connection_verified===false&&typeof data.route_pass_self_reported==='boolean'&&
      typeof data.source_to_development_self_reported==='boolean'&&typeof data.method==='string')
    const [evidence,intake,delivery,...sources]=data.method.split('.')
    if(data.method!=='local'){
      check(['sample','sources'].includes(evidence)&&['I1','I2','I3'].includes(intake)&&
        ['once','brief','mcp'].includes(delivery))
      const ordered=sourceIds.filter(id=>sources.includes(id))
      check((evidence==='sources'?sources.length>0:!sources.length)&&
        ordered.length===sources.length&&ordered.join('.')===sources.join('.'))
    }
    const method=evidence==='local'?{evidence,intake:'I1',delivery:'brief'}:{evidence,intake,delivery}
    const ids=sections(method,sources).flatMap(group=>group.ids)
    fields(data.results,ids)
    const rows={}
    const validResult=value=>typeof value==='string'&&Object.hasOwn(outcomes(),value)
    for(const id of ids){
      const item=data.results[id]
      check(validResult(item?.result))
      const issue=['FAIL','BLOCKED'].includes(item.result)
      fields(item,issue?['result','reason']:['result'])
      if(issue)check(typeof item.reason==='string'&&Object.hasOwn(causes(),item.reason))
      rows[id]=item
    }
    const keys=evidence==='local'?[]:Object.keys(stagesById).filter(k=>ids.some(id=>stagesById[k].test(id)))
    fields(data.stage_results,keys)
    check(keys.every(k=>validResult(data.stage_results[k])))
    return {method,sources,rows}
  }
  function open(){
    const area=$('.acceptance'),ticket=++loadId
    const live=()=>ticket===loadId&&area.isConnected&&!D.open
    const picker=document.createElement('input')
    picker.type='file';picker.accept='.json,application/json'
    picker.onchange=async()=>{
      const file=picker.files[0]
      if(!file||!live())return
      const status=$('#acFileStatus')
      status.setAttribute('aria-busy','true')
      status.textContent=L('記録を確認中…','Checking report…')
      try{
        if(file.size>32768)throw Error('limit')
        const data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()))
        if(!live())return
        const {method,sources,rows}=decode(data)
        const existing=sheets.get(data.method)
        if(existing&&Object.values(existing.rows).some(r=>r.result!=='NOT_RUN')&&
           !confirm(L(`経路 ${data.method} の記録が既にあります。この経路の判定をファイルの内容で置き換えますか？`,
             `Replace the existing observations for ${data.method} with the saved report?`))){
          $('#acFileStatus').textContent=L('現在の記録を残しました。','Kept the current record.')
          return
        }
        Object.assign(route,method)
        if(sources.length)requested=sources
        sheets.set(data.method,{rows,witness:false,continuous:false,from:data.version})
        unsaved.delete(data.method)
        show()
        window.scrollTo(0,0)
      }catch{
        if(live())$('#acFileStatus').textContent=L('読み込めません。連携チェックの結果 JSON を選んでください。現在の記録は保持しています。',
          'Could not open this file. Choose a handoff report JSON. Current observations were kept.')
      }finally{
        if(status.isConnected&&ticket===loadId){
          status.removeAttribute('aria-busy')
          if(D.open)status.textContent=''
        }
      }
    }
    picker.click()
  }
  function choices(options,value){
    return Object.entries(options).map(([k,v])=>projectReview.option(k,v,k===value)).join('')
  }
  function picker(key,label,options){
    return `<label>${label}<select id="ac-${key}" data-method="${key}">${choices(options,route[key])}</select></label>`
  }
  function method(){
    const evidence=picker('evidence',L('試す範囲','Evidence'),{
      local:L('端末内の予行','Local rehearsal'),sample:L('両アプリと架空メモ','Apps with a practice note'),
      sources:L('両アプリと社内の架空資料','Apps with fictional workplace sources')})
    const intake=picker('intake',L('受け取り方','Intake'),{
      I1:L('手動で貼り付け','Paste'),I2:L('戻ったときにコピーを取得','Clipboard on return'),I3:L('Windows 画面から取得','Windows app screen')})
    const delivery=picker('delivery',L('渡し方','Delivery'),{
      once:L('一度だけ渡す','One-time brief'),brief:L('案件の依頼文を貼る','Project brief'),mcp:L('案件を MCP で読む','Read by MCP')})
    const names=Object.values(receipt.names())
    const sources=sourceIds.map((id,i)=>`<label><input type="checkbox" name="acSource" value="${id}" ${requested.includes(id)?'checked':''}>${names[i]}</label>`).join('')
    return `<section class="panel body acConfig">
        <div class="acMethods">${evidence}${local()?'':intake+delivery}</div>
        ${realSources()?`<fieldset><legend>${L('根拠を確認する資料','Sources to verify')}</legend>${sources}</fieldset>`:''}
        <p>${local()?L('予行ではアプリへの接続や転記を合格にできません。回答の形式と案件の操作を確認します。','Rehearse format checks and project actions. Local checks cannot certify app intake or delivery.'):
          L('職場アカウント、練習用の作業先、端末での取り扱い・保存・提供の許可を個別に確認します。許可のない試験は「制限あり」にしてください。','Check work account, practice workspace and separate permission to handle, store and share. Mark prohibited checks as blocked.')}</p>
        ${local()?'':`<p>${realSources()?L('原資料と照合します。正解は質問に書きません。','Compare original sources. Keep expected answers out of the prompt.'):L('練習依頼では社内資料の検索は確認できません。','A practice prompt cannot demonstrate workplace search.')}
          ${direct()?L('新しい会話で実行記録と返却値を確認し、最後に両案件の共有を停止します。','Use fresh chats, inspect actual calls and results, then stop sharing both projects.'):L('対象の会話に実際に貼り付けた内容を照合します。','Inspect the actual input in the destination chat.')}</p>`}
      </section>`
  }
  function entry(id){
    const [task,expected]=cfg.acceptance[lang][id],item=row(id)
    const issue=['FAIL','BLOCKED'].includes(item.result)
    return `<div class="acRow" data-result="${item.result}">
      <span class="acId">${id}</span><div><label for="ac-${id}">${esc(task)}</label><p>${esc(expected)}</p></div>
      <div class="acControls"><select id="ac-${id}" data-check="${id}">${choices(outcomes(),item.result)}</select>
        <select data-cause="${id}" aria-label="${id} ${L('理由','Reason')}" ${issue?'':'hidden'}>${choices(causes(),item.reason||'unspecified')}</select>
      </div></div>`
  }
  function progress(){
    const ids=allIds(),count=code=>ids.filter(id=>row(id).result===code).length
    const n=count('PASS'),fail=count('FAIL'),blocked=count('BLOCKED')
    $('#acSummary').innerHTML=`<div class="acTally"><strong>${n} / ${ids.length} ${L('合格','passed')}</strong>
      ${fail?badge(L(`不合格 ${fail}`,`${fail} failed`),'red'):''}
      ${blocked?badge(L(`制限あり ${blocked}`,`${blocked} blocked`),'warn'):''}
      ${badge(L(`未確認 ${count('NOT_RUN')}`,`${count('NOT_RUN')} unchecked`))}</div>
      <progress value="${n}" max="${ids.length}" aria-label="${L('合格件数','Passed checks')}"></progress>`
    for(const {name,ids:group} of sections()){
      $('#acCount-'+name).textContent=group.filter(id=>row(id).result==='PASS').length+' / '+group.length
    }
    const labels={sources:L('資料の参照','Sources'),intake:L('取り込み','Intake'),handoff:L('引き渡し','Delivery'),development:L('開発・再調査','Development')}
    const colors={PASS:'green',FAIL:'red',BLOCKED:'warn',NOT_RUN:''}
    $('#acStages').innerHTML=Object.entries(stages()).map(([key,result])=>
      `<div><span>${labels[key]}</span>${badge(outcomes()[result],colors[result])}</div>`).join('')
    $('#acWitness').checked=attested()
    $('#acWitness').disabled=!routeReady()
    $('#acEndToEnd').checked=fullRun()
    $('#acEndToEnd').disabled=!fullReady()
    const remaining=fail?L('不合格の項目があります。','Some checks failed.'):
      blocked?L('制限のある項目が残っています。','Some checks are blocked.'):
      !passed(ids)?L('未確認の項目があります。','Checks remain unverified.'):''
    const status=fullRun()?L('資料から開発まで合格（自己申告）','Source to development passed (self-reported)'):
      attested()?L('受け渡し経路は合格（自己申告）','Handoff passed (self-reported)'):
      routeReady()?L('実際の受け渡しを確認して記録します。','Confirm the handoff you observed.'):''
    $('#acOutcome').textContent=local()?L('端末内の予行のみ','Local rehearsal only'):[status,remaining].filter(Boolean).join(' ')
    const dirty=unsaved.has(routeKey())
    $('#acPending').textContent=!dirty?'':sheet().downloaded?
      L('保存先で今回の JSON を確認してください。中止した場合は保存をやり直せます。','Check the new JSON file in your downloads. If cancelled, try saving again.'):
      L('この経路に未保存の変更があります。','Unsaved changes on this route.')
    $('#acConfirmFile').hidden=!dirty||!sheet().downloaded
  }
  function show(){
    const sectionsHTML=sections().map(({name,title,ids},i)=>`<section class="panel acSection">
      <div class="bar"><h2><em>${i+1}</em>${title}</h2><small id="acCount-${name}"></small></div>
      ${ids.map(entry).join('')}</section>`).join('')
    M.innerHTML=`<div class="lab kit acceptance">
      <div class="hgroup"><div><h1>${L('両アプリの連携チェック','App handoff checks')}</h1>
      <p class="meta">${L('全27項目から必要なものを表示します。再読込や終了の前に、経路ごとに結果を保存してください。','Only relevant checks appear out of 27. Save each route before reloading or closing.')}</p></div>
      <div class="acFiles">${button('kit:resumechecks',L('保存した結果を開く','Open saved report'),'folder','btn mini')}
      ${button('kit:back',L('キットに戻る','Back to kit'),'restore','btn mini')}</div></div>
      <p id="acFileStatus" role="status">${sheet().from?L(`v${sheet().from} の記録です。再保存しても元の版を保持します。判定を見直し、合格の自己申告は再度確認してください。`,
        `Opened a v${sheet().from} report. Saving keeps the original version. Review the results and confirm any attestations again.`):''}</p>
      ${method()}
      <div class="acGrid"><div>${sectionsHTML}</div>
      <aside class="panel body"><h2>${L('選択中の経路','Selected route')}</h2>
        <div id="acSummary" role="status"></div>
        <div id="acStages" ${local()?'hidden':''}></div>
        <p>${L('実際に確かめた項目だけを合格にします。回答だけで取得経路を確認できない場合は未確認のままにします。','Mark only observed checks as passed. Keep unobservable calls unchecked.')}</p>
        <label class="option" ${local()?'hidden':''}><input type="checkbox" id="acWitness">${L('利用条件を満たし、両アプリの受け渡しを実際に確認しました。','I confirmed the prerequisites and observed the handoff between both apps.')}</label>
        <label class="option" ${realSources()&&!once()?'':'hidden'}><input type="checkbox" id="acEndToEnd">${L('同じ架空資料から開発・再調査まで、一連の操作で確認しました。','I used the same fictional sources through development and follow-up in one run.')}</label>
        <p id="acOutcome" role="status"></p>
        <p id="acPending" role="status"></p>
        ${button('kit:exportchecks',L('この経路の結果を保存','Save route report'),'save','btn primary')}
        <button id="acConfirmFile" class="btn mini" hidden>${I('check')}${L('保存したファイルを確認しました','I verified the saved file')}</button>
        <p>${L('方式と判定・理由のみの JSON です。接続を自動認定せず、本文や案件名を保存しません。','JSON records methods and outcomes only. No automatic certification, reply text or project names.')}</p>
        ${button('kit:projects',L('確認手順を開く','Open instructions'),'list','btn mini')}
        ${button('kit:clearchecks',L('この経路の記録を消す','Clear this record'),'restore','quiet')}
      </aside></div></div>`
    progress()
    $('#acConfirmFile').onclick=()=>{
      if(!sheet().downloaded)return
      unsaved.delete(routeKey())
      sheet().downloaded=false
      progress()
    }
    $('.acceptance').onchange=e=>{
      ++loadId
      const status=$('#acFileStatus')
      if(status.hasAttribute('aria-busy')){
        status.removeAttribute('aria-busy')
        status.textContent=L('記録を変更したため、ファイルの読み込みを中止しました。','Report loading cancelled because you edited the record.')
      }
      const target=e.target,{method,check,cause}=target.dataset
      if(method){
        route[method]=target.value
        show();$('#ac-'+method).focus()
        return
      }
      const data=sheet()
      if(target.name==='acSource'){
        const sources=[...M.querySelectorAll('[name=acSource]:checked')].map(el=>el.value)
        if(!sources.length){target.checked=true;toast(L('資料を1つ以上選んでください。','Choose at least one source.'));return}
        requested=sources
        show();M.querySelector(`[name=acSource][value="${target.value}"]`).focus()
        return
      }
      if(check&&Object.hasOwn(outcomes(),target.value)){
        if(onRoute(check))data.witness=false
        data.continuous=false
        data.rows[check]={result:target.value}
        const reason=M.querySelector(`[data-cause="${check}"]`)
        reason.hidden=!['FAIL','BLOCKED'].includes(target.value)
        reason.value='unspecified'
        if(!reason.hidden)data.rows[check].reason=reason.value
        target.closest('.acRow').dataset.result=target.value
      }
      if(cause&&Object.hasOwn(causes(),target.value)&&!target.hidden)data.rows[cause].reason=target.value
      if(target.id==='acWitness'){data.witness=target.checked&&routeReady();data.continuous=false}
      if(target.id==='acEndToEnd')data.continuous=target.checked&&fullReady()
      data.downloaded=false
      unsaved.add(routeKey())
      progress()
    }
  }
  function save(){
    download('ruletrace-app-check-'+routeKey()+'.json',JSON.stringify(report(),null,2)+'\n')
    sheet().downloaded=true
    progress()
  }
  function clear(){
    if(!confirm(L('選択中の経路の確認記録だけを消しますか？','Clear observations for this route only?')))return
    sheets.delete(routeKey())
    unsaved.delete(routeKey())
    show()
  }
  return {show,save,open,clear}
})()
