// Standard paste workflow. Only inbox.js can read once on an explicit request.
const portableUI=(()=>{
  const kindLabel=()=>isOrder()?T('注文と決済'):T('キャンセル判定')
  const m365=()=>L(cfg.prompt,englishPrompt)
  const github=(share=false)=>{
    const o=portableEngine.options(opts)
    const order=isOrder()
    const schema=order?
      T('orders(order_id TEXT, order_store TEXT, pickup_store TEXT, order_no TEXT, order_amount INTEGER)\npayments(payment_id TEXT, pay_store TEXT, ref_no TEXT, amount INTEGER)\n返す列は注文ID、決済ID、決済金額の順です。表に別名を付け、等値の INNER JOIN を使ってください。キーの先頭ゼロは保持してください。'):
      T('bookings(booking_id TEXT, minutes_left INTEGER)\n返す列は予約ID、キャンセル料率（整数%）の順です。bookings に直接 SELECT し、CASE 式で判定してください。')
    if(o.mode==='same'||o.cardinality==='1:N'){
      return T('検証の前提を確認してください。')+(o.mode==='same'?T('注文店舗と受取店舗は常に同じという制約があります。'):T('分割決済を含みます。'))+T('現在のコードから判断できることと、人への確認が必要な点を分けてください。変更や外部送信はしないでください。')
    }
    const draft=!picked||o.mode==='unconfirmed'
    const request=draft?T('この条件は未確定です。確認が必要な点を1つ挙げ、仮の比較用SQLを提示してください。'):
      !enteredSQL()?T('作業中のコードで該当箇所を調べ、現行の挙動を下記の架空表で再現するSQLを提示してください。対象が不明なら確認してください。'):
      !res.diff?T('作業中のコードを確認し、下記の条件を検証できる SQL 案を提示してください。'):
      res.allMatch?T('下記の条件の回帰テスト案と、追加で確認すべき例を1件提示してください。'):
      T('作業中の該当コードが次の条件を満たすか調べ、修正案を提示してください。')
    const conditions=order&&o.pairs?describe(o)+T('。追加例では')+describe({...o,pairs:null}):describe(o)
    const context=sqlOverride?.generated?L(sqlOverride.generated==='review'?'見本SQLの修正案です。実際のコードは未検証です。':'条件から作ったSQL案です。実際のコードは未検証です。','This is suggested SQL. The project code has not been checked.'):
      sqlOverride==null?T('見本SQLの比較です。実際のコードに不具合があるかは未確認です。'):
      !res.diff?T('貼り付けたSQLは未検証です。'):res.allMatch?T('貼り付けたSQLは架空例で一致しました。'):T('貼り付けたSQLは架空例と一致しませんでした。')
    const facts=portableEngine.casesFor(o).map(({key,fixture,expected},i)=>{
      const d=i===0?res.diff:res.probes?.[i-1]?.diff
      const rows=i===0?res.actual?.length:res.probes?.[i-1]?.rows
      const findings=d?`${T("\n比較結果　期待 ")}${expected.length}${T("件 / 実際 ")}${rows}${T("件　欠落 ")}${d.missing}${T("、余分 ")}${d.extra}${T("、重複 ")}${d.duplicates}${T("、金額・料率差 ")}${d.amount}`:''
      return T('架空例 ')+(i+1)+T('　')+probeNames[key]+'\n'+JSON.stringify(fixture)+T('\n期待する行 ')+JSON.stringify(expected)+findings
    })
    const inspected=boundaryRows()
    const failed=inspected.filter(p=>!p.diff.ok)
    const extra=[]
    if(inspected.length){
      extra.push(`${T("境界例を")}${inspected.length}${T("件試し、")}${failed.length}${T("件に差異がありました。")}`+
        (share?(failed.length?T('差異が出た入力を使って修正案と、同じ誤りを防ぐ回帰テストを示してください。'):T('一致した境界例を使って回帰テストを示してください。')):T('SQL由来の境界値は省略しています。')))
      if(share)for(const p of [...failed,...inspected.filter(p=>p.diff.ok)]){
        extra.push(`${T("境界例　")}${probeSummary(p)}\n${JSON.stringify(p.fixture)}${T("\n期待する行 ")}${JSON.stringify(p.expected)}`)
      }
    }
    return [request,T('条件　')+conditions,context,...extra,schema,...facts,
      T('ファイル変更や外部送信は行わず、回答に SQLite 用の読み取り専用 SELECT 1文を sql コードブロック1つで含めてください。コメント、入れ子、WITH、実データ、IDの決め打ちは使わないでください。')].join('\n\n')
  }
  function selectForCopy(field){
    field.focus();field.select()
    const msg=T('自動コピーが使えません。選択した文章を Ctrl+C でコピーしてください。')
    if(D.open)$('#dialogError').textContent=msg
    else toast(msg)
  }
  async function copy(text,el){
    const source=el||M.firstElementChild
    const current=()=>copyStillCurrent(source,el?text:undefined)
    try{
      if(!await writeClipboard(text)||!current())return
      if(D.open){
        const box=$('#copyStatus')
        if(box)box.textContent=T('コピーしました。Copilot に貼り付けてください。')
      }else toast(T('コピーしました'))
    }catch{
      if(!current())return
      if(!el){
        modal(T('手動でコピー'),`<textarea readonly id="copyDraft">${esc(text)}</textarea>`,button('close',T('閉じる')))
        el=$('#copyDraft')
      }
      el.closest('details')?.setAttribute('open','')
      selectForCopy(el)
    }
  }
  function meetingIntro(){
    return `<div class="spread openInbox"><b>${L('会議・チャット・メール・文書','Meetings, chats, email and files')}</b>${button('open-inbox',L('自動取得を開く','Get a reply'),'inbox','btn mini')}</div>
    <div class="quick"><div class="spread"><strong>${T("1　M365 Copilot に依頼")}</strong>${button('m365',T('依頼文をコピー'),'copy','btn mini')}</div>
      <p>${T("会議を開いて依頼文を貼り付けます。要約があれば、下の入力欄から始められます。")}</p>
      <details><summary>${T("依頼文を見る")}</summary><textarea id="mDraft" readonly rows="6">${esc(m365())}</textarea></details>
      <span id="copyStatus" role="status"></span></div>
      <div class="stepTitle">${T("2　回答を下に貼り付け")}</div><p>${T("個人情報や会議の全文は不要です。候補は端末内で抽出します。")}</p>`
  }
  function handoff(){
    modal(T('GitHub Copilot に渡す'),`<p>${T("内容を確認してコピーし、GitHub Copilot Desktop App のチャットに貼り付けます。自動送信はしません。")}</p>
      <div class="info">${T("会議原文と入力したSQLは含みません。選んだ条件と架空例、比較件数を含みます。共有できる範囲をご確認ください。")}</div>
      ${sharePoints()}<textarea id="ghDraft" aria-label="${T("GitHub Copilot への依頼文")}" rows="10">${esc(github())}</textarea>
      <span id="copyStatus" role="status"></span>`,button('open-editor',T('回答を貼り付け'),'code')+button('ghcopy',T('依頼文をコピー'),'copy','btn primary'))
    if($('#sharePoints'))$('#sharePoints').onchange=e=>$('#ghDraft').value=github(e.target.checked)
  }
  function guide(){
    M.innerHTML=`<div class="hgroup"><div><h1>${T("2つの Copilot と使う")}</h1></div></div>
      <section class="panel body prForm"><h2>${L('資料から選んだ仕様を引き継ぐ','Keep decisions for your next task')}</h2>
      <p>${L('M365 の回答から必要な要点を保存し、GitHub Copilot に渡す版を選びます。依頼文のコピーは追加設定不要です。Windows 版では案件ごとの読み取りを許可できます。','Save selected findings from M365 and choose the version to share. Copy a brief with no setup, or enable project-scoped access in the Windows build.')}</p>
      <div class="prTools">${button('nav:inbox',L('M365 で調べる','Ask M365'),'inbox','btn primary')}${button('nav:projects',L('プロジェクトを開く','Open projects'),'folder')}</div></section>
      <h2 class="prSection">${L('SQL の動作を確認する','Check a SQL query')}</h2>
      <div class="journey">${[
      ['01','note','M365 Copilot',T('会議から決定事項を取り出します。'),'import',T('会議を取り込む')],
      ['02','diff','GitHub Copilot',T('選んだ条件と架空例を渡します。'),'handoff',T('依頼文を確認')],
      ['03','code','RuleTrace',T('返ってきたSQLを同じ例で試します。'),'nav:sql',T('回答を貼り付け')]
      ].map(([num,ic,label,sub,act,btn])=>`<section class="panel body"><div class="spread">${box(ic)}<span>${num}</span></div><h2>${label}</h2><p>${sub}</p>${button(act,btn,'right','btn mini')}</section>`).join('')}</div>
      <section class="panel body rows"><div class="spread"><h2>${L('社内で使う前に','Before using at work')}</h2>${button('nav:kit',L('社内確認キット','Workplace check'),'check','btn mini')}</div><h2>${T("取り扱うデータ")}</h2><p>${L('SQL の試行履歴は画面を閉じると消えます。次回使う条件は JSON に保存し、テスト一覧から読み込めます。プロジェクトに残した要点は別に管理します。','SQL trial history is cleared on close. Save a JSON test and reopen it from Tests to reuse conditions. Saved project entries are managed separately.')}</p>
      <p>${projectReview.where()} ${L('回答をクリアしても保存済みの要点や共有許可は消えません。','Clearing a reply does not remove saved items or revoke access.')}</p>
      <p>${T("会議の原文はコピー用の依頼文に含めません。会社の共有ルールに従い、Copilot に貼り付ける内容を確認してください。SQL の実行環境はこのページに含まれる SQLite です。")}</p></section>`
  }
  function editor(s){
    M.innerHTML=`<div class="hgroup"><div><h1>${T("SQL エディター")}</h1><div class="meta">${kindLabel()}　${T("/　SQLite")}</div></div>${button('nav:board',T('検証ボードへ'),'board')}</div>
    <section class="panel"><div class="bar"><h2>${T("GitHub Copilot の回答・SQL")}</h2><div class="actions">${button('sql-file',T('ファイルを開く'),'upload','quiet')}${button('reload-sql',T('見本に戻す'),'restore','quiet')}</div></div>
    <div class="body" style="padding-top:0"><p>${T("SQL またはコードブロックを1つ含む回答を貼り付けます。対象の表と列は下の見本に合わせてください。")}</p>
    ${button('lab:map',L('自社の表名・列名で試す','Map to project tables'),'branch','quiet')}
    <input id="sqlFile" type="file" hidden accept=".sql,.txt,.md">
    <textarea aria-label="${T("検証するSQL")}" spellcheck="false" autocapitalize="off" class="code" id="editor" placeholder="${T("ここに貼り付けてください")}">${esc(s)}</textarea>
    <div id="sqlError" role="alert" class="error"></div><div class="spread foot" style="padding-inline:0;padding-bottom:0">${button('handoff',T('依頼文を見る'),'copy','quiet')}${button('exec',T('このSQLで再検証'),'play','btn primary')}</div></div></section>
    <section class="panel"><div class="bar"><h2>${T("選択した条件に沿うSQL案")}</h2></div><div class="body" style="padding-top:0"><p>${esc(describe(opts))}</p>
    <p>${T("整数の比較、BETWEEN、IN、定数の加減算から最大4つの境界値を選び、前後の入力も検証します。小数や関数を含む式は手動で確認してください。")}</p>
    <pre id="suggest">${esc(portableEngine.suggested(opts)||T('組を手動で指定しているため、SQL案は生成しません。'))}</pre>
    ${!opts.pairs?`<div class="actions">${button('use',T('エディターに反映'),'edit')}${button('copy-sql',T('コピー'),'copy')}</div>`:''}</div></section>`
    const editor=$('#editor')
    editor.oninput=()=>editSQL()
    $('#sqlFile').onchange=async e=>{
      const f=e.target.files[0]
      if(!f)return
      if(f.size>100000)return toast(T('100 KB 以内のファイルを選んでください。'))
      try{
        const value=await f.text()
        if(editor.isConnected){editor.value=value;editor.oninput()}
      }catch{toast(T('ファイルを読み取れません。'))}
    }
    if(!enteredSQL())$('#editor').addEventListener('focus',e=>e.target.select(),{once:true})
    if(res.message)$('#sqlError').textContent=localMessage(res.message)
  }
  function save(pin=false){
    modal(T('テストを保存'),`<p>${esc(describe(opts))}</p>
      <label class="field" for="testName">${T("テスト名（個人情報は含めないでください）")}</label>
      <input id="testName" maxlength="64" value="${esc(title(opts))}">
      ${pointChoice(pin)}
      ${sqlOverride!=null&&res.sql?.length&&res.sql.length<=6000?`<label class="option"><input type="checkbox" id="storeSql"><span><b>${enteredSQL()?T("入力したSQLをファイルに含める"):L('SQL 案をファイルに含める','Include the suggested SQL in the file')}</b><small>${T("業務コードが含まれる場合は保存先にご注意ください。SQLを含めない場合は再入力が必要です。")}</small></span></label>`:''}
      <div class="info">${T("条件を JSON ファイルとしてダウンロードします。会議原文は含めません。後で「テスト一覧」から読み込めます。")}</div>`,
      button('close',T('キャンセル'))+button('persist',T('JSON を保存'),'save','btn primary'))
  }
  function checked(record){
    if(!['ruletrace-offline-1','ruletrace-offline-2'].includes(record?.format)||typeof record.name!=='string'||!record.name.trim()||record.name.length>64 ||
        !['sample','paste','included'].includes(record.input) ||
        (record.input==='included'&&(typeof record.sql!=='string'||!record.sql.trim()||record.sql.length>6000)))throw Error(T('RuleTrace 単体版のテスト JSON を選択してください。'))
    const o=portableEngine.options(record.options)
    if(!!o.points!==(record.format==='ruletrace-offline-2'))throw Error(T('境界例の保存形式を確認してください。'))
    const clean={format:record.format,name:record.name,options:o,input:record.input,selected:record.selected===true&&o.mode!=='unconfirmed'&&o.mode!=='same'}
    if(record.input==='included'){
      clean.sql=record.sql
      // An imported label alone never makes a query a built-in suggestion.
      const g=record.generated
      if(g==='review'&&o.kind==='orders'&&record.sql===portableEngine.suggested({kind:'orders',rule:'order'})){
        clean.generated='review'
      }else if(g&&typeof g==='object'&&!Array.isArray(g)){
        const parameters=o.kind==='orders'?{rule:g.rule}:{rule:g.rule,hours:g.hours,fee:g.fee}
        const original=portableEngine.options({kind:o.kind,...parameters})
        if(record.sql===portableEngine.suggested(original))clean.generated=parameters
      }
    }
    return clean
  }
  async function persist(){
    const name=$('#testName').value.trim()
    if(!name)throw Error(T('名前を入力してください。'))
    const input=sqlOverride==null?'sample':$('#storeSql')?.checked?'included':'paste'
    const selected=saveOptions()
    const record=checked({format:selected.points?'ruletrace-offline-2':'ruletrace-offline-1',name,options:selected,input,selected:picked,sql:res.sql,generated:sqlOverride?.generated})
    saved.unshift(record)
    close();nav()
    download(opts.kind+'.ruletrace.json',JSON.stringify(record,null,2)+'\n')
    await applySavedPoints(selected)
    toast(T('保存先をご確認ください。テスト一覧から再出力もできます。'))
  }
  function list(){
    M.innerHTML=`<div class="hgroup"><div><h1>${T("テスト一覧")}</h1><p class="meta">${T("このタブで保存した条件です。前回のテストは JSON から読み込めます。")}</p></div>
      ${button('open-record',T('JSON を読み込む'),'upload','btn primary')}<input type="file" id="jsonFile" hidden accept=".json"></div>
      <div class="panel">${saved.map((s,i)=>`<div class="item"><div class="inline">${box('tests')}<div><b>${esc(s.name)}</b><small>${esc(s.format===lab.format?L('カスタムルール','Custom rule'):describe(s.options))}</small></div></div>
      <div class="actions">${s.format===lab.format?badge(L('カスタム','Custom')):badge(s.selected?T('下書き'):T('保留'),'warn')}${button('export:'+i,T('JSON を表示'),'save','quiet')}${button('restore:'+i,T('条件を開く'),'arrow','btn mini')}</div></div>`).join('')||`<div class="empty">${T("テストはまだありません")}</div>`}</div>`
    $('#jsonFile').onchange=async e=>{
      const f=e.target.files[0]
      if(!f)return
      try{
        if(f.size>300000)throw Error()
        const doc=JSON.parse(await f.text())
        if(!e.target.isConnected||D.open)return
        if(doc?.format===lab.format)lab.present(doc)
        else review(checked(doc))
      }catch{toast(T('読み込めません。単体版のテスト JSON を確認してください。'))}
      e.target.value=''
    }
  }
  let pendingRecord
  function review(record){
    pendingRecord=checked(record)
    modal(T('保存した条件を確認'),`<h3>${esc(record.name)}</h3><div class="info">${esc(describe(record.options))}
      ${record.options.points?`<br>${T("保存した境界例")}　`+esc(record.options.points.map(pointLabel).join(T('、'))):''}</div>
      <p>${record.input==='sample'?T('見本SQLで比較します。'):record.input==='included'?T('添付されたSQLをエディターに開きます。内容を確認してから実行してください。'):T('SQLは保存されていません。対象SQLをエディターに貼り付けてください。')}</p>`,button('close',T('キャンセル'))+button('restore-go',T('この条件を開く'),'right','btn primary'))
  }
  async function restore(){
    const r=pendingRecord
    pendingRecord=null
    close()
    opts=r.options;picked=r.selected;selectedNote='';activeIndex=-1
    if(r.input==='sample'){sqlOverride=null;view='board';return run(false)}
    ++runId
    M.inert=false
    sqlOverride={text:r.sql||'',generated:r.generated}
    res={state:'unknown',when:clock(),message:'未検証です。SQL を確認して再検証してください。'}
    view='sql';render()
  }
  const actions={
    'm365':()=>copy(m365(),$('#mDraft')),
    'handoff':handoff,'ghcopy':()=>copy($('#ghDraft').value,$('#ghDraft')),
    'open-editor':()=>{close();view='sql';render();window.scrollTo(0,0);$('#editor').select()},
    'copy-sql':()=>copy(portableEngine.suggested(opts)),
    'use':()=>useSuggestion(portableEngine.suggested(opts)),
    'sql-file':()=>$('#sqlFile').click(),
    'persist':persist,'open-record':()=>$('#jsonFile').click(),
    'restore':n=>saved[+n].format===lab.format?lab.present(saved[+n]):review(saved[+n]),'restore-go':restore,
    'export':n=>modal(T('テスト JSON'),`<p>${T("保存できない場合は、内容を確認して社内で許可された保存先へコピーしてください。")}</p><textarea readonly id="exported" rows="9">${esc(JSON.stringify(saved[+n],null,2))}</textarea><span id="copyStatus" role="status"></span>`,button('json-copy',T('コピー'),'copy')+button('json-save',T('再ダウンロード'),'save','btn primary')),
    'json-copy':()=>copy($('#exported').value,$('#exported')),
    'json-save':()=>download('test.ruletrace.json',$('#exported').value+'\n')
  }
  return {actions,meetingIntro,guide,editor,save,list}
})()
