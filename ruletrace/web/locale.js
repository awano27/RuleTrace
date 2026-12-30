// Locale is tab-local. Never translate user-provided SQL, identifiers or notes.
let lang=location.hash==='#en'?'en':'ja'
const L=(ja,en)=>lang==='en'?en:ja
const T=text=>lang==='en'&&Object.hasOwn(englishCatalog,text)?englishCatalog[text]:text
const localMessage=T
function reviewQuestion(){
 if(lang==='ja')return res.question
 if(res.state==='same')return 'Are the ordering and pickup stores always the same?'
 return isOrder()?'If an order is placed at A and collected at B, which store should match the payment?':
   'Is cancellation exactly '+opts.hours+' hours before booking free?'
}
const probeName=key=>localMessage(probeNames[key])
function toggleLanguage(){
  const draft=$('#editor')?.value
  lang=lang==='en'?'ja':'en'
  refreshLabels()
  document.documentElement.lang=lang
  $('#toast').classList.remove('show')
  render()
  if(draft!==undefined&&$('#editor'))$('#editor').value=draft
}
async function copyField(el){
  try{
    await navigator.clipboard.writeText(el.value)
    const ok=L('コピーしました。','Copied.')
    if(D.open&&$('#copyStatus'))$('#copyStatus').textContent=ok
    else toast(ok)
  }catch{
    el.closest('details')?.setAttribute('open','')
    el.focus();el.select()
    const message=L('選択した文章を Ctrl+C でコピーしてください。','Press Ctrl+C to copy the selected text.')
    if(D.open)$('#dialogError').textContent=message
    else toast(message)
  }
}
function singleSQL(s){
  const fences=[...s.matchAll(/^[ \t]*```([^`\r\n]*)\r?\n([\s\S]*?)^[ \t]*```[ \t]*\r?$/gm)]
  if(!fences.length)return s.trim()
  const sql=fences.filter(f=>/^(sql|sqlite)$/i.test(f[1].trim()))
  const blocks=sql.concat(fences.filter(f=>!f[1].trim()&&/^\s*select\s/i.test(f[2])))
  if(blocks.length!==1)throw Error(L('検証する SQL を1つだけ貼り付けてください。','Paste exactly one query to check.'))
  return blocks[0][2].trim()
}
