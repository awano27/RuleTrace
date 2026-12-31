// A local rehearsal and two manually attested checks. Never contact a Copilot.
const companyKit=(()=>{
  let observed=[],checkingHandoff=false
  let turn=0,summary='',reply='',local='NOT_RUN',meeting='NOT_RUN',sql='NOT_RUN',confirmed=false
  const policy={kind:'cancel',rule:'inclusive',mode:'any',source:'manual',hours:48,fee:25}
  const data=()=>cfg.kit[lang]
  const status=v=>v==='PASS'?badge(L('一致','Match'),'green','check'):
    v==='FAIL'?badge(L('要確認','Review'),'red','alarm'):
    v==='RUNNING'?badge(L('検証中','Checking'),'warn'):badge(L('未確認','Not checked'))
  const ready=()=>local==='PASS'&&meeting==='PASS'&&sql==='PASS'
  function report(){
    return {format:'ruletrace-company-check-1',version:cfg.version,scenario:'cancellation-48h-25pct',
      local_rehearsal:local,manual_summary_check:meeting,manual_sql_check:sql,
      company_use_self_reported:ready()&&confirmed,service_connection_verified:false}
  }
  function section(step,app,key,text,code,result){
    return `<section class="panel kitStep"><div class="bar"><h2><em>${step}</em>${app}</h2>
        ${button('kit:copy:'+key,L('依頼文をコピー','Copy prompt'),'copy','btn mini')}</div>
        <div class="body"><p>${text}</p><details><summary>${L('送る前に依頼文を見る','Preview the prompt')}</summary>
        <textarea readonly rows="7" id="kit-${key}-prompt" aria-label="${esc(app+' '+L('依頼文','prompt'))}">${esc(data()[key])}</textarea></details>
        <label class="field" for="kit-${key}">${L('架空の例への回答','Reply to the fictional task')}</label>
        <textarea rows="4" spellcheck="false" id="kit-${key}" placeholder="${L('ここに回答を貼り付け','Paste the reply here')}">${esc(code)}</textarea>
        <div class="spread">${status(result)}${button('kit:check:'+key,L('回答を検証','Check reply'),'play','btn')}</div>
        ${result==='FAIL'?`<p class="kitWarn">${key==='m365'?L('依頼文の「予約の48時間前まで無料、以降25%。」という1行形式を確認してください。','Check the reply against the single-line format in the prompt.'):L('出力列は booking_id と fee_rate です。2,880分以上で0、それ未満で25を返す、整数を直接比較する SELECT 1文を確認してください。','Check for one SELECT returning booking_id and fee_rate. Compare minutes to 2880 directly and return 0 at or above the cutoff and 25 below it.')}</p>`:''}
        </div></section>`
  }
  function show(){
    if(checkingHandoff)return handoffChecks.show()
    M.innerHTML=`<div class="lab kit"><div class="hgroup"><div><h1>${L('社内確認キット','Workplace check')}</h1>
       <p class="meta">${L('架空の予約だけで、2つの Copilot との受け渡しを試します。','Practice the handoff between both Copilots using a fictional booking.')}</p></div>
       ${button('kit:report',L('SQL の確認結果を保存','Save SQL report'),'save')}</div>
       <section class="panel body"><div class="spread prKit"><div><h2>${L('プロジェクトを引き継ぐ','Check project handoff')}</h2>
       <p>${L('受信からコード調査までを経路別に確認します。練習用のコードは「確認手順を開く」から保存できます。','Check each route from intake to code review. Open the instructions to save a practice workspace.')}</p></div>
       ${button('kit:projects',L('確認手順を開く','Open instructions'),'list','btn mini')}
       ${button('kit:handoff',L('連携結果を記録','Record handoff checks'),'check','btn primary')}</div></section>
       <section class="panel"><div class="bar"><h2><em>1</em>${L('端末だけで予行する','Rehearse on this device')}</h2>
       ${status(local)}</div><div class="body"><div class="spread"><p>${L('予約48時間前まで無料、以降25%。誤った SQL と修正版を、見本の回答で確認します。実サービスには接続しません。','Free until 48 hours before booking, then 25%. Run the sample replies with a faulty and corrected query locally. No service connection.')}</p>
       ${button('kit:demo',L('予行を実行','Run rehearsal'),'play','btn primary')}</div>
       ${local==='PASS'?kitMatrix():local==='FAIL'?`<p class="kitWarn">${L('見本を確認できませんでした。HTML の実行可否と SQLite の起動を確認してください。','The sample failed. Check whether your browser can run this file and SQLite.')}</p>`:''}
       </div></section>
       <div class="info">${L('ここから先は社内で許可された場合のみ行います。固定の依頼文だけをコピーし、実際の会議・顧客情報・業務コードは使わないでください。','Continue only where permitted. Copy only the supplied prompts. Do not use real meetings, customer information or project code.')}</div>
       <div class="labGrid">${section(2,'M365 Copilot','m365',L('新しいチャットに依頼文を貼り付け、決定事項を1行で受け取ります。','Paste the prompt into a new chat and request the decision on one line.'),summary,meeting)}
       ${section(3,'GitHub Copilot Desktop App','github',L('架空の SQL の修正を依頼します。業務プロジェクトは開く必要がありません。','Ask for a correction to a fictional query. No work project is required.'),reply,sql)}</div>
       <section class="panel body"><h2>${L('社内での実施記録','Workplace record')}</h2>
       <p>${L('判定は貼り付けた内容の検証です。回答元のサービスやアカウントは確認できません。','Only pasted content is checked. RuleTrace cannot identify which service or account produced it.')}</p>
       <label class="option"><input type="checkbox" id="kitConfirmed" ${ready()?'':'disabled'} ${confirmed?'checked':''}>${L('社内で両アプリを実際に使い、上記の回答を確認しました（自己申告）。','I used both apps at work and reviewed the replies above (self-reported).')}</label>
       <div class="spread"><p>${L('記録には判定と実施確認のみを含めます。回答本文・SQL・端末名は含みません。','The report records outcomes and your confirmation. It omits replies, SQL and device details.')}</p>${button('kit:reset',L('回答と判定をクリア','Clear replies and results'),'restore','quiet')}</div></section></div>`
    for(const key of ['m365','github']){
      const e=$('#kit-'+key)
      e.oninput=()=>{
        turn++
        settle()
        confirmed=false
        if(key==='m365'){summary=e.value;meeting='NOT_RUN'}else{reply=e.value;sql='NOT_RUN'}
        const box=$('#kitConfirmed')
        box.disabled=true;box.checked=false
        const area=e.closest('.body')
        area.querySelector('.kitWarn')?.remove()
        const indicators=M.querySelectorAll('.kitStep .chip')
        if(indicators.length===2){indicators[0].outerHTML=status(meeting);indicators[1].outerHTML=status(sql)}
        $('.kit>.panel .chip').outerHTML=status(local)
      }
    }
    $('#kitConfirmed').onchange=e=>confirmed=ready()&&e.target.checked
  }
  function kitMatrix(){
    return `<div class="kitTable">${table([L('予約まで','Time left'),L('期待値','Expected'),L('誤った SQL','Faulty SQL'),L('修正後','Corrected')],
      observed.map(([min,want,bad,fixed])=>`<tr><td>${min.toLocaleString('en-US')} ${L('分','min')}</td>
      <td>${want}%</td><td>${bad===want?bad+'%':badge(bad+'%','red','alarm')}</td><td>${badge(fixed+'%','green','check')}</td></tr>`))}</div>`
  }
  function settle(){
    if(local==='RUNNING')local='NOT_RUN'
    if(sql==='RUNNING')sql='NOT_RUN'
    if(meeting==='RUNNING')meeting='NOT_RUN'
  }
  async function correctDecision(text){
    const normalized=text.normalize('NFKC').trim()
    if(/[\r\n\u0085\u2028\u2029]/.test(normalized))return false
    const ja=/^予約の?48時間前まで無料[、,。]以降(?:は)?25%[。.]?$/.test(normalized.replace(/\s/g,''))
    const en=/^cancellations are free at least 48 hours before the booking, otherwise 25%[.]?$/i.test(normalized.replace(/\s+/g,' '))
    if(!ja&&!en)return false
    const r=await api('meeting',{text:normalized,source:'manual'})
    const candidate=r.suggestions?.[0]
    return !r.pending&&!r.held&&r.suggestions?.length===1&&!candidate.conflict&&candidate.kind==='cancel'&&candidate.rule==='inclusive'&&candidate.hours===48&&candidate.fee===25
  }
  async function compare(text,wrong=false){
    const r=await api('inspect',{options:policy,sql:singleSQL(text),checkColumns:true})
    if(r.analysis?.partial||r.analysis?.truncated||!r.actual||!r.expected||r.actual.length!==4||r.allMatch===wrong)return false
    const rates=wrong?[0,25,25,25]:[0,0,25,25]
    return rates.every((fee,i)=>r.actual.some(([id,n])=>id==='B'+(i+1)&&n===fee))?r:false
  }
  async function check(key){
    const id=++turn
    settle()
    confirmed=false
    if(key==='demo')local='RUNNING'
    else if(key==='m365')meeting='RUNNING'
    else sql='RUNNING'
    show()
    let ok=false
    try{
      if(key==='demo'){
        const valid=await correctDecision(data().summary)
        const faulty=await compare(cfg.kit.wrong,true),fixed=await compare(cfg.kit.fixed)
        if(id!==turn)return
        if(valid&&faulty&&fixed){
          const lookup=(rows,id)=>rows.find(row=>row[0]===id)[1]
          observed=fixed.fixture.bookings.slice(0,3).map(([booking,min])=>[
            min,lookup(fixed.expected,booking),lookup(faulty.actual,booking),lookup(fixed.actual,booking)])
          ok=true
        }
      }
      else if(key==='m365')ok=await correctDecision(summary)
      else ok=await compare(reply)
    }catch{ok=false}
    if(id!==turn)return
    const result=ok?'PASS':'FAIL'
    if(key==='demo')local=result
    else if(key==='m365')meeting=result
    else sql=result
    if(view==='kit')show()
  }
  async function act(op,key){
    if(op==='handoff'||op==='back'){
      checkingHandoff=op==='handoff'
      show();window.scrollTo(0,0);return
    }
    if(op==='exportchecks')return handoffChecks.save()
    if(op==='resumechecks')return handoffChecks.open()
    if(op==='clearchecks')return handoffChecks.clear()
    if(op==='practice')return download('RuleTrace-07-practice.zip',
      Uint8Array.from(atob(cfg.practiceZip),c=>c.charCodeAt(0)),'application/zip')
    if(op==='projects')return modal(checkingHandoff?L('両アプリの確認手順','App acceptance instructions'):L('案件の引き継ぎ確認','Project handoff check'),
      `<div class="prForm">
        ${projectReview.hint(L('練習用 ZIP には架空の処理とテストだけが入っています。展開した「07-practice」だけを GitHub Copilot で開き、この確認手順や正解は渡さないでください。','The practice ZIP contains only fictional code and tests. Open only the extracted 07-practice folder in GitHub Copilot. Keep instructions and answers separate.'))}
        ${button('kit:practice',L('練習用コードを保存（ZIP）','Save practice code (ZIP)'),'save','btn mini')}
        <pre class="prPayload" id="prGuide">${esc(checkingHandoff?cfg.acceptanceGuide[lang]:cfg.projectCheck[lang])}</pre></div>`)
    if(op==='demo')return check(op)
    if(op==='check')return check(key)
    if(op==='copy')return copyField($('#kit-'+key+'-prompt'))
    if(op==='report'){
      if([local,sql,meeting].includes('RUNNING'))throw Error(L('検証の終了をお待ちください。','Wait for the current check.'))
      return download('ruletrace-company-check.json',JSON.stringify(report(),null,2)+'\n')
    }
    if(op==='reset'){
      ++turn
      observed=[];summary=reply=''
      local=meeting=sql='NOT_RUN';confirmed=false;show()
    }
  }
  return {show,act}
})()
