// UI for an isolated local file. Do not read the clipboard, auto-submit or persist inputs.
const portableUI=(()=>{
  const kindLabel=()=>isOrder()?'注文と決済':'キャンセル判定'
  const m365=()=>cfg.prompt
  const github=(share=false)=>{
    const o=portableEngine.options(opts)
    const order=isOrder()
    const schema=order?
      'orders(order_id TEXT, order_store TEXT, pickup_store TEXT, order_no TEXT, order_amount INTEGER)\npayments(payment_id TEXT, pay_store TEXT, ref_no TEXT, amount INTEGER)\n返す列は注文ID、決済ID、決済金額の順です。表に別名を付け、等値の INNER JOIN を使ってください。キーの先頭ゼロは保持してください。':
      'bookings(booking_id TEXT, minutes_left INTEGER)\n返す列は予約ID、キャンセル料率（整数%）の順です。bookings に直接 SELECT し、CASE 式で判定してください。'
    if(o.mode==='same'||o.cardinality==='1:N'){
      return '検証の前提を確認してください。'+(o.mode==='same'?'注文店舗と受取店舗は常に同じという制約があります。':'分割決済を含みます。')+'現在のコードから判断できることと、人への確認が必要な点を分けてください。変更や外部送信はしないでください。'
    }
    const draft=!picked||o.mode==='unconfirmed'
    const request=draft?'この条件は未確定です。確認が必要な点を1つ挙げ、仮の比較用SQLを提示してください。':
      sqlOverride==null?'作業中のコードで該当箇所を調べ、現行の挙動を下記の架空表で再現するSQLを提示してください。対象が不明なら確認してください。':
      !res.diff?'作業中のコードを確認し、下記の条件を検証できる SQL 案を提示してください。':
      res.allMatch?'下記の条件の回帰テスト案と、追加で確認すべき例を1件提示してください。':
      '作業中の該当コードが次の条件を満たすか調べ、修正案を提示してください。'
    const conditions=order&&o.pairs?describe(o)+'。追加例では'+describe({...o,pairs:null}):describe(o)
    const context=sqlOverride==null?'見本SQLの比較です。実際のコードに不具合があるかは未確認です。':
      !res.diff?'貼り付けたSQLは未検証です。':res.allMatch?'貼り付けたSQLは架空例で一致しました。':'貼り付けたSQLは架空例と一致しませんでした。'
    const facts=portableEngine.casesFor(o).map(({key,fixture,expected},i)=>{
      const d=i===0?res.diff:res.probes?.[i-1]?.diff
      const rows=i===0?res.actual?.length:res.probes?.[i-1]?.rows
      const findings=d?`\n比較結果　期待 ${expected.length}件 / 実際 ${rows}件　欠落 ${d.missing}、余分 ${d.extra}、重複 ${d.duplicates}、金額・料率差 ${d.amount}`:''
      return '架空例 '+(i+1)+'　'+probeNames[key]+'\n'+JSON.stringify(fixture)+'\n期待する行 '+JSON.stringify(expected)+findings
    })
    const inspected=boundaryRows()
    const failed=inspected.filter(p=>!p.diff.ok)
    const extra=[]
    if(inspected.length){
      extra.push(`境界例を${inspected.length}件試し、${failed.length}件に差異がありました。`+
        (share?(failed.length?'差異が出た入力を使って修正案と、同じ誤りを防ぐ回帰テストを示してください。':'一致した境界例を使って回帰テストを示してください。'):'SQL由来の境界値は省略しています。'))
      if(share)for(const p of [...failed,...inspected.filter(p=>p.diff.ok)]){
        extra.push(`境界例　${probeSummary(p)}\n${JSON.stringify(p.fixture)}\n期待する行 ${JSON.stringify(p.expected)}`)
      }
    }
    return [request,'条件　'+conditions,context,...extra,schema,...facts,
      'ファイル変更や外部送信は行わず、回答に SQLite 用の読み取り専用 SELECT 1文を sql コードブロック1つで含めてください。コメント、入れ子、WITH、実データ、IDの決め打ちは使わないでください。'].join('\n\n')
  }
  function selectForCopy(field){
    field.focus();field.select()
    const msg='自動コピーが使えません。選択した文章を Ctrl+C でコピーしてください。'
    if(D.open)$('#dialogError').textContent=msg
    else toast(msg)
  }
  async function copy(text,el){
    try{
      await navigator.clipboard.writeText(text)
      if(D.open){
        const box=$('#copyStatus')
        if(box)box.textContent='コピーしました。Copilot に貼り付けてください。'
      }else toast('コピーしました')
    }catch{
      if(!el){
        modal('手動でコピー',`<textarea readonly id="copyDraft">${esc(text)}</textarea>`,button('close','閉じる'))
        el=$('#copyDraft')
      }
      el.closest('details')?.setAttribute('open','')
      selectForCopy(el)
    }
  }
  function meetingIntro(){
    return `<div class="quick"><div class="spread"><strong>1　M365 Copilot に依頼</strong>${button('m365','依頼文をコピー','copy','btn mini')}</div>
      <p>会議を開いて依頼文を貼り付けます。要約があれば、下の入力欄から始められます。</p>
      <details><summary>依頼文を見る</summary><textarea id="mDraft" readonly rows="6">${esc(m365())}</textarea></details>
      <span id="copyStatus" role="status"></span></div>
      <div class="stepTitle">2　回答を下に貼り付け</div><p>個人情報や会議の全文は不要です。候補は端末内で抽出します。</p>`
  }
  function handoff(){
    modal('GitHub Copilot に渡す',`<p>内容を確認してコピーし、GitHub Copilot Desktop App のチャットに貼り付けます。自動送信はしません。</p>
      <div class="info">会議原文と入力したSQLは含みません。選んだ条件と架空例、比較件数を含みます。共有できる範囲をご確認ください。</div>
      ${sharePoints()}<textarea id="ghDraft" aria-label="GitHub Copilot への依頼文" rows="10">${esc(github())}</textarea>
      <span id="copyStatus" role="status"></span>`,button('open-editor','回答を貼り付け','code')+button('ghcopy','依頼文をコピー','copy','btn primary'))
    if($('#sharePoints'))$('#sharePoints').onchange=e=>$('#ghDraft').value=github(e.target.checked)
  }
  function guide(){
    M.innerHTML=`<div class="hgroup"><div><h1>2つの Copilot と使う</h1><p class="meta">ブラウザー内で検証します。アカウントの接続や追加設定は不要です。</p></div></div>
      <div class="journey">${[
      ['01','note','M365 Copilot','会議から決定事項を取り出します。','import','会議を取り込む'],
      ['02','diff','GitHub Copilot','選んだ条件と架空例を渡します。','handoff','依頼文を確認'],
      ['03','code','RuleTrace','返ってきたSQLを同じ例で試します。','nav:sql','回答を貼り付け']
      ].map(([num,ic,label,sub,act,btn])=>`<section class="panel body"><div class="spread">${box(ic)}<span>${num}</span></div><h2>${label}</h2><p>${sub}</p>${button(act,btn,'right','btn mini')}</section>`).join('')}</div>
      <section class="panel body rows"><h2>取り扱うデータ</h2><p>対応する仕様は「注文と決済の店舗照合」と「キャンセルの無料期限・料率」です。画面を閉じると入力と履歴は消えます。次回使う条件は JSON に保存し、テスト一覧から読み込めます。</p>
      <p>会議の原文はコピー用の依頼文に含めません。会社の共有ルールに従い、Copilot に貼り付ける内容を確認してください。SQL の実行環境はこのページに含まれる SQLite です。</p></section>`
  }
  function editor(s){
    M.innerHTML=`<div class="hgroup"><div><h1>SQL エディター</h1><div class="meta">${kindLabel()}　/　SQLite</div></div>${button('nav:board','検証ボードへ','board')}</div>
    <section class="panel"><div class="bar"><h2>GitHub Copilot の回答・SQL</h2><div class="actions">${button('sql-file','ファイルを開く','upload','quiet')}${button('reload-sql','見本に戻す','restore','quiet')}</div></div>
    <div class="body" style="padding-top:0"><p>SQL またはコードブロックを1つ含む回答を貼り付けます。対象の表と列は下の見本に合わせてください。</p>
    <input id="sqlFile" type="file" hidden accept=".sql,.txt,.md">
    <textarea aria-label="検証するSQL" spellcheck="false" autocapitalize="off" class="code" id="editor" placeholder="ここに貼り付けてください">${esc(s)}</textarea>
    <div id="sqlError" role="alert" class="error"></div><div class="spread foot" style="padding-inline:0;padding-bottom:0">${button('handoff','依頼文を見る','copy','quiet')}${button('exec','このSQLで再検証','play','btn primary')}</div></div></section>
    <section class="panel"><div class="bar"><h2>選択した条件に沿うSQL案</h2></div><div class="body" style="padding-top:0"><p>${esc(describe(opts))}</p>
    <p>金額・予約までの分数と整数を直接比較する WHERE や CASE WHEN から最大4条件を抜き出します。計算式などは追加検証の対象外です。</p>
    <pre id="suggest">${esc(portableEngine.suggested(opts)||'組を手動で指定しているため、SQL案は生成しません。')}</pre>
    ${!opts.pairs?`<div class="actions">${button('use','エディターに反映','edit')}${button('copy-sql','コピー','copy')}</div>`:''}</div></section>`
    const editor=$('#editor')
    editor.oninput=()=>{
      ++runId
      sqlOverride=editor.value
      res={state:'unknown',when:'—',message:'未検証です。編集中の SQL を再検証してください。'}
      $('#sqlError').textContent=''
    }
    $('#sqlFile').onchange=async e=>{
      const f=e.target.files[0]
      if(!f)return
      if(f.size>100000)return toast('100 KB 以内のファイルを選んでください。')
      try{
        const value=await f.text()
        if(editor.isConnected){editor.value=value;editor.oninput()}
      }catch{toast('ファイルを読み取れません。')}
    }
    if(sqlOverride==null)$('#editor').addEventListener('focus',e=>e.target.select(),{once:true})
    if(res.message)$('#sqlError').textContent=res.message
  }
  function save(pin=false){
    modal('テストを保存',`<p>${esc(describe(opts))}</p>
      <label class="field" for="testName">テスト名（個人情報は含めないでください）</label>
      <input id="testName" maxlength="64" value="${esc(title(opts))}">
      ${pointChoice(pin)}
      ${sqlOverride!=null&&res.sql?.length&&res.sql.length<=6000?'<label class="option"><input type="checkbox" id="storeSql"><span><b>入力したSQLをファイルに含める</b><small>業務コードが含まれる場合は保存先にご注意ください。SQLを含めない場合は再入力が必要です。</small></span></label>':''}
      <div class="info">条件を JSON ファイルとしてダウンロードします。会議原文は含めません。後で「テスト一覧」から読み込めます。</div>`,
      button('close','キャンセル')+button('persist','JSON を保存','save','btn primary'))
  }
  function checked(record){
    if(!['ruletrace-offline-1','ruletrace-offline-2'].includes(record?.format)||typeof record.name!=='string'||!record.name.trim()||record.name.length>64 ||
        !['sample','paste','included'].includes(record.input) ||
        (record.input==='included'&&(typeof record.sql!=='string'||!record.sql.trim()||record.sql.length>6000)))throw Error('RuleTrace 単体版のテスト JSON を選択してください。')
    const o=portableEngine.options(record.options)
    if(!!o.points!==(record.format==='ruletrace-offline-2'))throw Error('境界例の保存形式を確認してください。')
    const clean={format:record.format,name:record.name,options:o,input:record.input,selected:record.selected===true&&o.mode!=='unconfirmed'&&o.mode!=='same'}
    if(record.input==='included')clean.sql=record.sql
    return clean
  }
  async function persist(){
    const name=$('#testName').value.trim()
    if(!name)throw Error('名前を入力してください。')
    const input=sqlOverride==null?'sample':$('#storeSql')?.checked?'included':'paste'
    const selected=saveOptions()
    const record=checked({format:selected.points?'ruletrace-offline-2':'ruletrace-offline-1',name,options:selected,input,selected:picked,sql:res.sql})
    saved.unshift(record)
    close();nav()
    download(opts.kind+'.ruletrace.json',JSON.stringify(record,null,2)+'\n')
    await applySavedPoints(selected)
    toast('保存先をご確認ください。テスト一覧から再出力もできます。')
  }
  function list(){
    M.innerHTML=`<div class="hgroup"><div><h1>テスト一覧</h1><p class="meta">このタブで保存した条件です。前回のテストは JSON から読み込めます。</p></div>
      ${button('open-record','JSON を読み込む','upload','btn primary')}<input type="file" id="jsonFile" hidden accept=".json"></div>
      <div class="panel">${saved.map((s,i)=>`<div class="item"><div class="inline">${box('tests')}<div><b>${esc(s.name)}</b><small>${esc(describe(s.options))}</small></div></div>
      <div class="actions">${badge(s.selected?'下書き':'保留','warn')}${button('export:'+i,'JSON を表示','save','quiet')}${button('restore:'+i,'条件を開く','arrow','btn mini')}</div></div>`).join('')||'<div class="empty">テストはまだありません</div>'}</div>`
    $('#jsonFile').onchange=async e=>{
      const f=e.target.files[0]
      if(!f)return
      try{
        if(f.size>100000)throw Error()
        review(checked(JSON.parse(await f.text())))
      }catch{toast('読み込めません。単体版のテスト JSON を確認してください。')}
      e.target.value=''
    }
  }
  let pendingRecord
  function review(record){
    pendingRecord=checked(record)
    modal('保存した条件を確認',`<h3>${esc(record.name)}</h3><div class="info">${esc(describe(record.options))}
      ${record.options.points?'<br>保存した境界例　'+esc(record.options.points.map(pointLabel).join('、')):''}</div>
      <p>${record.input==='sample'?'見本SQLで比較します。':record.input==='included'?'添付されたSQLをエディターに開きます。内容を確認してから実行してください。':'SQLは保存されていません。対象SQLをエディターに貼り付けてください。'}</p>`,button('close','キャンセル')+button('restore-go','この条件を開く','right','btn primary'))
  }
  async function restore(){
    const r=pendingRecord
    pendingRecord=null
    close()
    opts=r.options;picked=r.selected;selectedNote='';activeIndex=-1
    if(r.input==='sample'){sqlOverride=null;view='board';return run(false)}
    ++runId
    M.inert=false
    sqlOverride=r.sql||''
    res={state:'unknown',when:clock(),message:'未検証です。SQL を確認して再検証してください。'}
    view='sql';render()
  }
  const actions={
    'm365':()=>copy(m365(),$('#mDraft')),
    'handoff':handoff,'ghcopy':()=>copy($('#ghDraft').value,$('#ghDraft')),
    'open-editor':()=>{close();view='sql';render();window.scrollTo(0,0);$('#editor').select()},
    'copy-sql':()=>copy(portableEngine.suggested(opts)),
    'use':()=>{const e=$('#editor');e.value=portableEngine.suggested(opts);e.oninput();e.focus()},
    'sql-file':()=>$('#sqlFile').click(),
    'persist':persist,'open-record':()=>$('#jsonFile').click(),
    'restore':n=>review(saved[+n]),'restore-go':restore,
    'export':n=>modal('テスト JSON',`<p>保存できない場合は、内容を確認して社内で許可された保存先へコピーしてください。</p><textarea readonly id="exported" rows="9">${esc(JSON.stringify(saved[+n],null,2))}</textarea><span id="copyStatus" role="status"></span>`,button('json-copy','コピー','copy')+button('json-save','再ダウンロード','save','btn primary')),
    'json-copy':()=>copy($('#exported').value,$('#exported')),
    'json-save':()=>download('test.ruletrace.json',$('#exported').value+'\n'),
    'help':()=>{document.body.classList.remove('open');view='copilot';render();window.scrollTo(0,0)}
  }
  return {actions,meetingIntro,guide,editor,save,list}
})()
