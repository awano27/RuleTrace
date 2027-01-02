// Review before a local change or a handoff. Acknowledgement is bound to
// the visible values. Closing the dialog discards the closures with its DOM.
const projectReview=(()=>{
  const db=projectData
  const status=key=>({
    RULE:L('決定','Decision'),OPEN:L('要確認','Question'),DROP:L('撤回','Withdrawn')
  })[key]
  const source=key=>key==='MANUAL'?L('手入力','Manual'):receipt.names()[key]
  const detail=v=>[status(v.state),source(v.source),v.date==='-'?L('日付不明','Date unknown'):v.date].join(' · ')
  const option=(value,label,on)=>`<option value="${esc(value)}" ${on?'selected':''}>${esc(label)}</option>`
  const field=(label,input)=>`<label class="prField">${esc(label)}${input}</label>`
  const hint=text=>`<p class="prHint">${esc(text)}</p>`
  const nameField=()=>field(L('プロジェクト名','Project name'),`<input id="prName" maxlength="60" autocomplete="off" placeholder="${L('例　予約サービス','Example: Booking service')}">`)
  const where=()=>db.native?
    L('この Windows ユーザー用に暗号化して端末に保存します。','Stored locally with encryption for this Windows user.'):
    L('このタブに残ります。閉じる前に「ファイルに保存」で書き出してください。','Kept in this tab. Use Save file before closing it.')
  function review({title,body,label,ack,check,submit,icon='check'}){
    modal(title,`<div class="prForm">${body}<div class="prNotice" id="prNotice" role="status"></div>
      <label class="option"><input id="prOK" type="checkbox">${esc(ack)}</label>
      <span id="copyStatus" role="status"></span></div>`,
      `<button class="btn primary" id="prCommit" disabled>${I(icon)}${esc(label)}</button>`)
    const box=$('#prOK'),ok=$('#prCommit'),form=$('.prForm'),notice=$('#prNotice')
    let checked=null,busy=false
    function refresh(event){
      if(!box.isConnected||busy)return
      $('#dialogError').textContent=''
      $('#copyStatus').textContent=''
      if(event?.target!==box){box.checked=false;checked=null}
      let value
      try{
        value=check()
        notice.textContent=''
        box.disabled=!value
      }catch(e){
        box.disabled=true;box.checked=false;checked=null
        notice.textContent=e.message
      }
      if(event?.target===box)checked=box.checked?JSON.stringify(value):null
      ok.disabled=!value||!box.checked||checked!==JSON.stringify(value)
    }
    form.addEventListener('input',refresh)
    form.addEventListener('change',refresh)
    ok.onclick=async()=>{
      if(busy||ok.disabled||!box.checked)return
      try{
        const value=check()
        if(!value||checked!==JSON.stringify(value))return refresh()
        busy=true;ok.disabled=true;form.inert=true
        D.dataset.committing='yes'
        D.querySelector('[data-act="close"]').disabled=true
        await submit(value,()=>ok.isConnected)
      }catch(e){
        if(ok.isConnected)$('#dialogError').textContent=e.message
        else toast(e.message)
      }finally{
        delete D.dataset.committing
        if(ok.isConnected)D.querySelector('[data-act="close"]').disabled=false
        busy=false;form.inert=false;box.checked=false;ok.disabled=true;checked=null
      }
    }
    refresh()
  }
  function compare(before,after){
    const a=Array.from(before.summary),b=Array.from(after.summary)
    let i=0,j=0
    while(i<a.length&&i<b.length&&a[i]===b[i])i++
    while(j<a.length-i&&j<b.length-i&&a[a.length-j-1]===b[b.length-j-1])j++
    // Highlight a complete numeric value such as 20% → 25%, not one digit.
    if(i!==a.length||i!==b.length){
      const digit=c=>/[0-9０-９]/.test(c)
      if(digit(a[i])||digit(b[i])||digit(a[a.length-j-1])||digit(b[b.length-j-1])){
        while(i>0&&digit(a[i-1]))i--
        while(j>0&&/[0-9０-９%％]/.test(a[a.length-j]))j--
      }
    }
    const line=(v,parts,label,tag)=>{
      const range=parts.slice(i,parts.length-j).join('')
      return `<div><small>${label} · ${esc(detail(v))}</small>
        <div dir="auto">${esc(parts.slice(0,i).join(''))}${range?`<${tag}>${esc(range)}</${tag}>`:''}${esc(parts.slice(parts.length-j).join(''))}</div></div>`
    }
    return `<div class="prDiff">${line(before,a,L('変更前','Before'),'del')}${line(after,b,L('変更後','After'),'ins')}</div>`
  }
  function edit(project,row,item,practice,onSaved,chooseDestination){
    const fromInbox=!!row,locked=!!item
    const entries=project?.items||[]
    const initial=item&&db.current(item)
    const state=row?.conflict?'OPEN':row?.state||initial?.state||'RULE'
    const states=fromInbox?(state==='RULE'?['RULE','OPEN']:[state]):item?['RULE','OPEN','DROP']:['RULE','OPEN']
    const target=project?`<div class="prDestination">${I('folder')}${esc(db.label(project))}</div>`:nameField()
    const choices=entries.map(e=>option(e.id,`${e.title} · v${e.versions.length}`,item?.id===e.id)).join('')
    const select=locked?`<h3>${esc(item.title)}</h3>`:entries.length?field(L('新規登録または既存の要点を更新','Add or revise an item'),
      `<select id="prItem">${option('',state==='DROP'?L('撤回する要点を選択','Select an item to withdraw'):L('新しい要点','New item'),true)}${choices}</select>`):''
    const date=row?.date||'-'
    const sourceKey=row?.type||'MANUAL'
    const body=`${target}
      ${practice?`<div class="prWarn">${L('架空の練習用回答です。業務の案件に混ぜないでください。','Fictional practice reply. Keep it separate from work projects.')}</div>`:''}
      ${chooseDestination?`<div class="prSwitch"><button type="button" id="prSwitch" class="quiet">${I('folder')}${L('保存先を変更','Change destination')}</button>
        <small>${L('変更すると元の回答から選び直します。','Changing destination resets this form to the original reply.')}</small></div>`:''}
      ${select}
      ${locked?'':field(L('見出し','Title'),`<input id="prTitle" autocomplete="off" maxlength="64" placeholder="${L('例　キャンセル料','Example: Cancellation fee')}">`)}
      <div class="prColumns">
      ${field(L('扱い','Status'),`<select id="prState" ${states.length===1?'disabled':''}>${states.map(s=>option(s,status(s),s===state)).join('')}</select>`)}
      ${field(L('資料','Source'),`<select id="prSource" ${fromInbox?'disabled':''}>${[...receipt.kinds,'MANUAL'].map(s=>option(s,source(s),s===sourceKey)).join('')}</select>`)}
      ${field(L('資料の日付','Source date'),`<input id="prDate" type="date" value="${date==='-'?'':esc(date)}" ${fromInbox?'readonly':''}>`)}
      </div>
      ${field(L('要約  ·  1行、500文字まで','Summary · one line, up to 500 characters'),
        `<textarea id="prText" autocomplete="off" rows="3" placeholder="${L('判断に必要な条件だけを記入','Keep only the essential condition')}">${esc(row?.content||initial?.summary||'')}</textarea>`)}
      <div id="prDifference"></div>
      ${field(L('変更メモ（任意）','Change note (optional)'),`<input id="prNote" maxlength="120" autocomplete="off" placeholder="${L('例　キャンセル料率を更新','Example: Updated the cancellation rate')}">`)}
      ${hint(L('個人名、社内ID、原文やリンクを除き、資料と照らし合わせてください。','Remove names, internal IDs, quotes and links. Check the source first.')+' '+where())}`
    function check(){
      if(project?.accessUnknown)throw Error(db.warning('access'))
      const chosen=item||entries.find(e=>e.id===$('#prItem')?.value)
      const old=chosen&&db.current(chosen)
      if(!locked)$('#prTitle').parentElement.hidden=!!chosen||state==='DROP'
      $('#prNote').parentElement.hidden=!chosen
      const name=project?'':$('#prName').value.trim()
      const title=chosen?.title||$('#prTitle')?.value.trim()
      const draft={op:'append',name,entry:chosen?.id||'',title,summary:$('#prText').value.trim(),
        source:fromInbox?sourceKey:$('#prSource').value,date:fromInbox?date:$('#prDate').value||'-',
        state:$('#prState').value,note:chosen?$('#prNote').value.trim():''}
      const earlier=old&&draft.date!=='-'&&old.date!=='-'&&draft.date<old.date
      $('#prDifference').innerHTML=old?compare(old,draft)+
        (earlier?`<p class="prWarn">${L('現行版より古い資料です。新しい決定を取り消してよいか確認してください。','This source is older. Check that it should supersede the newer decision.')}</p>`:'')+
        (db.active(chosen)?`<p class="prWarn">${L('この版を保存すると、旧版の共有が停止します。','Saving this version ends sharing of the old version.')}</p>`:''):''
      if(state==='DROP'&&!chosen){
        if(!entries.length)throw Error(L('この案件に撤回できる要点がありません。','There are no items to withdraw in this project.'))
        return null
      }
      if(db.sensitive(name,title||'',draft.summary,draft.note))throw Error(db.warning('sensitive'))
      if(!chosen&&entries.some(e=>db.normal(e.title)===db.normal(title)))
        throw Error(L('同じ見出しがあります。上の一覧から更新対象を選択してください。','This title exists. Choose the item to update above.'))
      if(!title||!draft.summary||(!project&&!name))return null
      if(!project)db.line(name,60)
      db.line(title,64);db.line(draft.summary,500);db.line(draft.note,120,true)
      if(!states.includes(draft.state)||!db.dateOK(draft.date)||!$('#prDate').validity.valid)throw Error(db.warning('invalid'))
      if(old&&db.same(old,draft))throw Error(db.warning('duplicate'))
      db.resolved(draft,old)
      return draft
    }
    review({title:locked?L('要点を更新','Revise item'):L('プロジェクトに残す','Keep in a project'),body,
      label:db.native?L('非共有で保存','Save privately'):L('このタブに残す','Keep in this tab'),icon:'save',
      ack:L('保存先・出典・内容を確認しました。GitHub Copilot にはまだ渡しません。','I checked the project, source and content. This stays private.'),
      check,submit:async(data,live)=>{
        const p=await db.commit(project,data)
        if(live()){close();onSaved(p)}
      }})
    if(chooseDestination)$('#prSwitch').onclick=chooseDestination
  }
  function create(onSaved){
    review({title:L('新しいプロジェクト','New project'),body:nameField()+hint(where()),
      label:L('作成','Create'),ack:L('案件名に機密情報を含めていません','This name contains no private details'),
      check:()=>{
        const name=$('#prName').value.trim()
        if(!name)return null
        db.line(name,60)
        return {op:'create',name}
      },
      submit:async(data,live)=>{
        const p=await db.commit(null,data)
        if(live()){close();onSaved(p)}
      }})
  }
  function history(item){
    const rows=item.versions.map((v,i)=>{
      const at=new Date(v.at).toLocaleString(lang==='ja'?'ja-JP':'en-US')
      return `<section class="prPast"><h3>v${i+1} · ${esc(detail(v))}</h3>
        ${hint(L('記録日時　','Recorded ')+at)}
        ${i?compare(item.versions[i-1],v):`<p dir="auto">${esc(v.summary)}</p>`}
        ${v.note?hint(v.note):''}</section>`
    }).reverse().join('')
    modal(item.title,`<div class="prForm">${hint(L('この画面に旧版も表示します。直接連携で渡せるのは許可した現行版だけです。','This view includes history. Only the current approved version can be shared via MCP.'))}${rows}</div>`)
  }
  return {review,create,edit,history,detail,status,option,field,hint,where}
})()
