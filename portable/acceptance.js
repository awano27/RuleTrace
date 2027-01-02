// Operator observations only. Keep workflows separate, including I6, and
// never promote a local rehearsal or model answer to proof of a connection.
const handoffChecks=(()=>{
  const sheets=new Map()
  const unsaved=new Set()
  let loadId=0
  window.addEventListener('beforeunload',e=>{
    if(unsaved.size){e.preventDefault();e.returnValue=''}
  })
  const host=document.querySelector('meta[name="ruletrace-host"]')?.content==='windows'?window.chrome?.webview:null
  const hostPlatform=host?'windows':'html'
  // Closing the native window can bypass beforeunload. Only send the
  // aggregate flag, including edits on other routes, never the report.
  let lastDirty
  function syncDirty(){
    const dirty=unsaved.size>0
    if(host&&lastDirty!==dirty){
      host.postMessage(dirty?'report-dirty':'report-clean')
      lastDirty=dirty
    }
  }
  syncDirty()
  let platform=hostPlatform
  const route={evidence:'local',intake:'I1',delivery:'brief'}
  const sourceIds=['S1','S2','S3','S4']
  let requested=[...sourceIds]
  const versions=['V1','V2','V3','V4']
  const local=()=>route.evidence==='local'
  const realSources=()=>route.evidence==='sources'
  const once=()=>route.delivery==='once'
  const direct=()=>route.delivery==='mcp'
  const routeKey=()=>local()?'local':[route.evidence,route.intake,route.delivery,...(realSources()?requested:[])].join('.')
  const sheetKey=(method=routeKey(),app=platform)=>app+'-'+method
  const platformName=app=>({
    html:L('単体 HTML','Standalone HTML'),windows:L('Windows 版','Windows app'),
    unknown:L('使用版は未記録（旧版）','App not recorded (legacy)')
  })[app]
  const windowsOnly=method=>method.intake==='I3'||method.delivery==='mcp'
  const outcomes=()=>({
    NOT_RUN:L('未実施・未確認','Not checked'),PASS:L('合格','Pass'),
    FAIL:L('不合格','Fail'),BLOCKED:L('制限あり','Blocked')
  })
  const causes=()=>({
    unspecified:L('理由を選択','Select reason'),policy:L('利用規定・権限','Policy or permission'),
    environment:L('契約・端末','Plan or device'),unavailable:L('未接続・呼び出し不可','No connection or call'),
    evidence:L('根拠不足','Insufficient evidence'),format:L('形式・取り込み','Format or intake'),
    content:L('内容・版の違い','Content or version'),storage:L('保存・再開','Storage or reopening'),
    scope:L('共有範囲の違い','Sharing scope'),model:L('回答の解釈','Model interpretation'),
    other:L('その他','Other')
  })
  // Fixed codes only. A failed check can involve more than one operation.
  // Keep descriptive labels out of files so a report can change languages.
  const operations={
    S1:{minutes:['議事録・文字起こし','Minutes or transcript'],invite:['案内との区別','Invitation check']},
    S2:{chat:['発言を確認','Find message'],question:['未決の区別','Identify open question']},
    S3:{approval:['承認メール','Approval email'],revision:['改訂の根拠','Revision evidence']},
    S4:{cutoff:['境界値','Cutoff'],equality:['ちょうどの扱い','Equality'],unit:['単位','Unit']},
    I1:{paste:['貼り付け','Paste'],source:['資料別の表示','Source grouping'],storage:['保存の有無','Check storage']},
    I2:{return:['画面に戻る','Return to app'],once:['1回だけ取得','Read once'],unrelated:['別のコピー内容','Unrelated clipboard']},
    I3:{wait:['受信待ち','Wait for reply'],screen:['画面の読み取り','Screen capture'],once:['1回だけ取得','Read once']},
    I4:{'old-marker':['古い目印','Old marker'],truncated:['途中で切れた回答','Partial reply'],source:['未指定の資料','Unrequested source'],format:['壊れた行','Malformed row']},
    I5:{unavailable:['参照不可','Unavailable'],none:['該当なし','No match'],missing:['回答なし','No reply']},
    I6:{cancel:['受信を中止','Cancel receipt'],'switch-project':['別案件へ移動','Switch project'],timeout:['5分経過','Five-minute timeout']},
    H0:{select:['候補を選択','Select candidate'],preview:['依頼文の確認','Preview brief'],paste:['貼り付け','Paste'],send:['送信','Send']},
    V1:{save:['初版を保存','Save first version'],compare:['新旧の比較','Compare versions'],revise:['改訂を確定','Confirm revision'],duplicate:['重複の防止','Prevent duplicates']},
    V2:{question:['要確認を追加','Add question'],private:['非共有の項目','Private entry'],isolation:['別案件との区別','Separate projects']},
    V3:{contact:['連絡先の検出','Detect contact details'],edit:['編集後の再確認','Review after editing']},
    V4:{save:['ファイル保存','Save file'],cancel:['保存中止','Cancel save'],invalid:['壊れたファイル','Broken file'],duplicate:['同じ案件の再取込','Duplicate import'],restart:['再起動','Restart app'],restore:['案件の復元','Restore project'],history:['履歴検索','Search history']},
    H1:{version:['現行版の確認','Check version'],copy:['コピー','Copy'],paste:['貼り付け先','Destination'],scope:['共有範囲','Scope']},
    H2:{question:['決定と質問の区別','Separate questions'],workspace:['作業先の確認','Check workspace'],send:['送信内容','Sent content']},
    G1:{connect:['接続と実行','Connect and call'],empty:['0件の確認','Verify empty result']},
    G2:{allow:['共有を許可','Allow access'],isolation:['別案件との区別','Separate projects'],changes:['変更点','Changes'],scope:['共有範囲','Scope']},
    G3:{questions:['質問の取得','Get questions'],decisions:['決定との区別','Separate decisions'],search:['検索','Search']},
    G4:{revise:['改訂','Revise'],before:['再許可前','Before new grant'],after:['再許可後','After new grant'],question:['未変更の質問','Unchanged question']},
    G5:{'stop-one':['個別停止','Stop one item'],remaining:['残りの確認','Check remaining items'],'stop-all':['全停止','Stop all'],empty:['0件の確認','Verify empty result']},
    G6:{allow:['再許可','Allow again'],withdraw:['撤回','Withdraw'],read:['撤回後の読み取り','Read after withdrawal']},
    G7:{before:['期限前','Before expiry'],after:['期限後','After expiry']},
    G8:{disconnected:['未接続の確認','Check disconnection'],cached:['過去の応答との区別','Check stale results']},
    D1:{files:['対象ファイル','Locate files'],changes:['仕様との差','Find differences'],tests:['境界テスト','Boundary tests'],question:['未決事項','Open questions']},
    D2:{question:['質問の選択','Select question'],topic:['調査テーマへの反映','Transfer topic'],copy:['コピー・送信の有無','Check copy or send']}
  }
  function steps(id,app=platform){
    const codes=Object.keys(operations[id])
    if(id!=='V4'||app==='unknown')return codes
    return codes.filter(k=>app==='html'?k!=='restart':['restart','restore','history'].includes(k))
  }
  function issue(result){return result==='FAIL'||result==='BLOCKED'}
  function sheet(){
    const key=sheetKey()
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
    return {format:'ruletrace-app-check/2',version:sheet().from||cfg.version,platform,method:routeKey(),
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
    const legacy=data?.format==='ruletrace-app-check/1'
    fields(data,['format','version','method',...(legacy?[]:['platform']),'results','stage_results','route_pass_self_reported',
      'source_to_development_self_reported','service_connection_verified'])
    const app=legacy?'unknown':data.platform
    check((legacy||data.format==='ruletrace-app-check/2')&&['html','windows','unknown'].includes(app)&&
      (app==='unknown'?['0.7.0-preview','0.7.1-preview'].includes(data.version):data.version===cfg.version)&&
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
    check(app!=='html'||!windowsOnly(method))
    const ids=sections(method,sources).flatMap(group=>group.ids)
    fields(data.results,ids)
    const rows={}
    const validResult=value=>typeof value==='string'&&Object.hasOwn(outcomes(),value)
    for(const id of ids){
      const item=data.results[id]
      check(validResult(item?.result))
      const hasSteps=!legacy&&issue(item.result)&&Object.hasOwn(item,'operations')
      fields(item,issue(item.result)?['result','reason',...(hasSteps?['operations']:[])]:['result'])
      if(issue(item.result))check(typeof item.reason==='string'&&Object.hasOwn(causes(),item.reason))
      if(hasSteps){
        const values=item.operations,allowed=steps(id,app)
        check(Array.isArray(values)&&values.length>0&&values.length<=allowed.length&&
          new Set(values).size===values.length&&values.every(k=>allowed.includes(k)))
      }
      rows[id]=item
    }
    const keys=evidence==='local'?[]:Object.keys(stagesById).filter(k=>ids.some(id=>stagesById[k].test(id)))
    fields(data.stage_results,keys)
    check(keys.every(k=>validResult(data.stage_results[k])))
    return {method,sources,rows,app}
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
        const {method,sources,rows,app}=decode(data)
        const key=sheetKey(data.method,app),existing=sheets.get(key)
        if(existing&&(unsaved.has(key)||Object.keys(existing.rows).length)&&
           !confirm(L(`${platformName(app)} · ${data.method} の判定をファイルの内容で置き換えますか？ 未保存の変更は失われます。`,
             `Replace the existing observations for ${platformName(app)} · ${data.method}? Unsaved edits will be lost.`))){
          $('#acFileStatus').textContent=L('現在の記録を残しました。','Kept the current record.')
          return
        }
        Object.assign(route,method)
        platform=app
        if(sources.length)requested=sources
        sheets.set(key,{rows,witness:false,continuous:false,from:data.version})
        unsaved.delete(key)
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
    return `<label>${label}<select id="ac-${key}" data-method="${key}">${choices(options,key==='platform'?platform:route[key])}</select></label>`
  }
  function method(){
    const apps={html:platformName('html'),windows:platformName('windows')}
    if(sheets.has(sheetKey(routeKey(),'unknown')))apps.unknown=platformName('unknown')
    const app=picker('platform',L('試した RuleTrace','App tested'),apps)
    const evidence=picker('evidence',L('試す範囲','Evidence'),{
      local:L('端末内の予行','Local rehearsal'),sample:L('両アプリと架空メモ','Apps with a practice note'),
      sources:L('両アプリと社内の架空資料','Apps with fictional sources')})
    const intake=picker('intake',L('受け取り方','Intake'),{
      I1:L('手動で貼り付け','Paste'),I2:L('戻ったときにコピーを取得','Clipboard on return'),
      ...(platform==='html'?{}:{I3:L('Windows 画面から取得','Windows app screen')})})
    const delivery=picker('delivery',L('渡し方','Delivery'),{
      once:L('一度だけ渡す','One-time brief'),brief:L('案件の依頼文を貼る','Project brief'),
      ...(platform==='html'?{}:{mcp:L('案件を MCP で読む','Read by MCP')})})
    const names=Object.values(receipt.names())
    const sources=sourceIds.map((id,i)=>`<label><input type="checkbox" name="acSource" value="${id}" ${requested.includes(id)?'checked':''}>${names[i]}</label>`).join('')
    return `<section class="panel body acConfig">
        <div class="acMethods">${app}${evidence}${local()?'':intake+delivery}</div>
        <p>${platform==='unknown'?L('旧版で使用したアプリは不明です。単体 HTML 版と Windows 版の記録とは別に保持します。','This older report has no app information. It stays separate from HTML and Windows records.'):
          L('版や経路を変えると別の確認票に切り替わります。画面からの取得と MCP の試験には Windows 版を選んでください。','Changing the app or route opens a separate sheet. Select Windows for screen capture or MCP checks.')}</p>
        ${realSources()?`<fieldset><legend>${L('根拠を確認する資料','Sources to verify')}</legend>${sources}</fieldset>`:''}
        <p>${local()?L('予行ではアプリへの接続や転記を合格にできません。回答の形式と案件の操作を確認します。','Rehearse format checks and project actions. Local checks cannot certify app intake or delivery.'):
          L('職場アカウント、練習用の作業先、端末での取り扱い・保存・提供の許可を個別に確認します。許可のない試験は「制限あり」にしてください。','Check work account, practice workspace and separate permission to handle, store and share. Mark prohibited checks as blocked.')}</p>
        ${local()?'':`<p>${realSources()?L('原資料と照合します。正解は質問に書きません。','Compare original sources. Keep expected answers out of the prompt.'):L('練習依頼では社内資料の検索は確認できません。','A practice prompt cannot demonstrate workplace search.')}
          ${direct()?L('新しい会話で実行記録と返却値を確認し、最後に両案件の共有を停止します。','Use fresh chats, inspect actual calls and results, then stop sharing both projects.'):L('対象の会話に実際に貼り付けた内容を照合します。','Inspect the actual input in the destination chat.')}</p>`}
      </section>`
  }
  function entry(id){
    const [task,expected]=cfg.acceptance[lang][id],item=row(id)
    const problem=issue(item.result)
    const options=steps(id).map(code=>`<label><input type="checkbox" data-operation="${id}" value="${code}" ${item.operations?.includes(code)?'checked':''}>${esc(L(...operations[id][code]))}</label>`).join('')
    return `<div class="acRow" data-result="${item.result}">
      <span class="acId">${id}</span><div><label for="ac-${id}">${esc(task)}</label><p>${esc(expected)}</p></div>
      <div class="acControls"><select id="ac-${id}" data-check="${id}">${choices(outcomes(),item.result)}</select>
        <select data-cause="${id}" aria-label="${id} ${L('理由','Reason')}" ${problem?'':'hidden'}>${choices(causes(),item.reason||'unspecified')}</select>
      </div>
      <fieldset class="acOps" id="acOps-${id}" ${problem?'':'hidden'}>
        <legend>${id} · ${L('うまくいかなかった操作（複数選択可）','Affected steps (select all that apply)')}</legend>
        ${options}
      </fieldset></div>`
  }
  function progress(){
    syncDirty()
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
    const missing=ids.filter(id=>issue(row(id).result)&&(row(id).reason==='unspecified'||!row(id).operations?.length))
    $('#acIncomplete').textContent=missing.length?L(`${missing.join('、')} は理由か操作が未選択です。途中の状態でも保存できます。`,
      `Select a reason and affected steps for ${missing.join(', ')}. You can save a partial report.`):''
    const dirty=unsaved.has(sheetKey())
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
        <div id="acSelectedApp">${esc(platformName(platform))}</div>
        <div id="acSummary" role="status"></div>
        <div id="acStages" ${local()?'hidden':''}></div>
        <p>${L('実際に確かめた項目だけを合格にします。回答だけで取得経路を確認できない場合は未確認のままにします。','Mark only observed checks as passed. Keep unobservable calls unchecked.')}</p>
        <label class="option" ${local()?'hidden':''}><input type="checkbox" id="acWitness">${L('利用条件を満たし、両アプリの受け渡しを実際に確認しました。','I confirmed the prerequisites and observed the handoff between both apps.')}</label>
        <label class="option" ${realSources()&&!once()?'':'hidden'}><input type="checkbox" id="acEndToEnd">${L('同じ架空資料から開発・再調査まで、一連の操作で確認しました。','I used the same fictional sources through development and follow-up in one run.')}</label>
        <p id="acOutcome" role="status"></p>
        <p id="acIncomplete" role="status"></p>
        <p id="acPending" role="status"></p>
        ${button('kit:exportchecks',L('この経路の結果を保存','Save route report'),'save','btn primary')}
        <button id="acConfirmFile" class="btn mini" hidden>${I('check')}${L('保存したファイルを確認しました','I verified the saved file')}</button>
        <p>${L('版・経路・判定・理由・操作を JSON に保存します。本文や案件名は含みません。接続の合否はご自身で確認してください。','The JSON records the app, route, outcomes, reasons and steps. It excludes replies and project names. You verify the connection.')}</p>
        ${button('kit:projects',L('確認手順を開く','Open instructions'),'list','btn mini')}
        ${button('kit:clearchecks',L('この経路の記録を消す','Clear this record'),'restore','quiet')}
      </aside></div></div>`
    progress()
    $('#acConfirmFile').onclick=()=>{
      if(!sheet().downloaded)return
      unsaved.delete(sheetKey())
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
      const target=e.target,{method,check,cause,operation}=target.dataset
      if(method){
        if(method==='platform'){
          platform=target.value
          if(platform==='html'){
            if(route.intake==='I3')route.intake='I1'
            if(direct())route.delivery='brief'
          }
        }else route[method]=target.value
        leaveLegacy()
        show();$('#ac-'+method).focus()
        return
      }
      const data=sheet()
      if(target.name==='acSource'){
        const sources=[...M.querySelectorAll('[name=acSource]:checked')].map(el=>el.value)
        if(!sources.length){target.checked=true;toast(L('資料を1つ以上選んでください。','Choose at least one source.'));return}
        requested=sources
        leaveLegacy()
        show();M.querySelector(`[name=acSource][value="${target.value}"]`).focus()
        return
      }
      if(check&&Object.hasOwn(outcomes(),target.value)){
        if(onRoute(check))data.witness=false
        data.continuous=false
        const result=target.value
        const keep=issue(result)&&issue(row(check).result)
        data.rows[check]=keep?{...row(check),result}:{result}
        const reason=M.querySelector(`[data-cause="${check}"]`)
        const group=$('#acOps-'+check)
        group.hidden=reason.hidden=!issue(result)
        if(!keep){
          reason.value='unspecified'
          for(const box of group.querySelectorAll('input'))box.checked=false
        }
        if(!reason.hidden)data.rows[check].reason=reason.value
        target.closest('.acRow').dataset.result=target.value
      }
      if(cause&&Object.hasOwn(causes(),target.value)&&!target.hidden)data.rows[cause].reason=target.value
      if(operation&&issue(row(operation).result)){
        const checked=[...$('#acOps-'+operation).querySelectorAll('input:checked')].map(box=>box.value)
        const selected=steps(operation).filter(code=>checked.includes(code))
        if(selected.length)data.rows[operation].operations=selected
        else delete data.rows[operation].operations
      }
      if(target.id==='acWitness'){data.witness=target.checked&&routeReady();data.continuous=false}
      if(target.id==='acEndToEnd')data.continuous=target.checked&&fullReady()
      data.downloaded=false
      unsaved.add(sheetKey())
      progress()
    }
  }
  function leaveLegacy(){
    if(platform==='unknown'&&!sheets.has(sheetKey()))platform=windowsOnly(route)?'windows':hostPlatform
  }
  function save(){
    download('ruletrace-app-check-'+sheetKey()+'.json',JSON.stringify(report(),null,2)+'\n')
    sheet().downloaded=true
    progress()
  }
  function clear(){
    if(!confirm(L('選択中の経路の確認記録だけを消しますか？','Clear observations for this route only?')))return
    sheets.delete(sheetKey())
    unsaved.delete(sheetKey())
    leaveLegacy()
    show()
  }
  return {show,save,open,clear}
})()
