// Operator observations only. Keep workflows separate, including I6, and
// never promote a local rehearsal or model answer to proof of a connection.
const handoffChecks=(()=>{
  const sheets=new Map()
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
  function sections(){
    const results=[]
    const group=(name,title,ids)=>results.push({name,title,ids})
    if(realSources())group('sources',L('元資料との照合','Check original sources'),requested)
    const intake=local()?['I4','I5']:[route.intake,'I4','I5',...(route.intake==='I1'?[]:['I6'])]
    group('intake',L('回答の取り込み','Check intake'),intake)
    if(!local()&&once()){
      group('delivery',L('一度だけ渡す','One-time handoff'),['H0'])
      return results
    }
    group('project',L('案件の保存と改訂','Save and revise'),versions)
    if(!local())group('delivery',direct()?L('直接読み取り','Direct reads'):L('依頼文の引き渡し','Review and paste'),
      direct()?['G1','G2','G3']:['H1','H2'])
    group('development',L('開発と再調査','Investigate and follow up'),local()?['D2']:['D1','D2'])
    if(!local()&&direct())group('revocation',L('改訂・停止・期限','Revise, stop and expire'),['G4','G5','G6','G7','G8'])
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
  function stages(){
    if(local())return {}
    const ids=allIds(),results={}
    for(const [key,pattern] of Object.entries({sources:/^S/,intake:/^I/,handoff:/^[VHG]/,development:/^D/})){
      const group=ids.filter(id=>pattern.test(id))
      if(group.length)results[key]=['FAIL','BLOCKED','NOT_RUN','PASS'].find(code=>group.some(id=>row(id).result===code))
    }
    return results
  }
  function report(){
    // No raw input, account name, path, project IDs, reply or free text.
    return {format:'ruletrace-app-check/1',version:cfg.version,method:routeKey(),
      results:Object.fromEntries(allIds().map(id=>[id,row(id)])),
      stage_results:stages(),route_pass_self_reported:attested(),
      source_to_development_self_reported:fullRun(),
      service_connection_verified:false}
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
  }
  function show(){
    const sectionsHTML=sections().map(({name,title,ids},i)=>`<section class="panel acSection">
      <div class="bar"><h2><em>${i+1}</em>${title}</h2><small id="acCount-${name}"></small></div>
      ${ids.map(entry).join('')}</section>`).join('')
    M.innerHTML=`<div class="lab kit acceptance">
      <div class="hgroup"><div><h1>${L('両アプリの連携チェック','App handoff checks')}</h1>
      <p class="meta">${L('全27項目から選んだ経路に必要なものだけを表示します。タブを閉じる前に結果を保存してください。','Only relevant checks appear out of 27. Save each route before closing this tab.')}</p></div>
      ${button('kit:back',L('キットに戻る','Back to kit'),'restore','btn mini')}</div>
      ${method()}
      <div class="acGrid"><div>${sectionsHTML}</div>
      <aside class="panel body"><h2>${L('選択中の経路','Selected route')}</h2>
        <div id="acSummary" role="status"></div>
        <div id="acStages" ${local()?'hidden':''}></div>
        <p>${L('実際に確かめた項目だけを合格にします。回答だけで取得経路を確認できない場合は未確認のままにします。','Mark only observed checks as passed. Keep unobservable calls unchecked.')}</p>
        <label class="option" ${local()?'hidden':''}><input type="checkbox" id="acWitness">${L('利用条件を満たし、両アプリの受け渡しを実際に確認しました。','I confirmed the prerequisites and observed the handoff between both apps.')}</label>
        <label class="option" ${realSources()&&!once()?'':'hidden'}><input type="checkbox" id="acEndToEnd">${L('同じ架空資料から開発・再調査まで、一連の操作で確認しました。','I used the same fictional sources through development and follow-up in one run.')}</label>
        <p id="acOutcome" role="status"></p>
        ${button('kit:exportchecks',L('この経路の結果を保存','Save route report'),'save','btn primary')}
        <p>${L('方式と判定・理由のみの JSON です。接続を自動認定せず、本文や案件名を保存しません。','JSON records methods and outcomes only. No automatic certification, reply text or project names.')}</p>
        ${button('kit:projects',L('確認手順を開く','Open instructions'),'list','btn mini')}
        ${button('kit:clearchecks',L('この経路の記録を消す','Clear this record'),'restore','quiet')}
      </aside></div></div>`
    progress()
    $('.acceptance').onchange=e=>{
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
      progress()
    }
  }
  function save(){
    download('ruletrace-app-check-'+routeKey()+'.json',JSON.stringify(report(),null,2)+'\n')
  }
  function clear(){
    if(!confirm(L('選択中の経路の確認記録だけを消しますか？','Clear observations for this route only?')))return
    sheets.delete(routeKey())
    show()
  }
  return {show,save,clear}
})()
