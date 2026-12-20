const get = id => document.getElementById(id)
const sidebar = get('toggleSidebar')
if (sidebar) {
  try { document.body.classList.toggle('collapsed',localStorage.getItem('isle.sidebar')==='closed') } catch {}
  sidebar.onclick=()=>{
    const closed=document.body.classList.toggle('collapsed')
    try { localStorage.setItem('isle.sidebar',closed?'closed':'open') } catch {}
  }
}
if (get('searchForm')) {
  const rows = Array.from(document.querySelectorAll('tr[data-stage]'))
  const filters = Array.from(document.querySelectorAll('[data-filter]'))
  function filter(stage) {
    filters.forEach(btn=>btn.setAttribute('aria-pressed',btn.dataset.filter===stage))
    refresh()
  }
  function refresh(page=1) {
    const stage=filters.find(btn=>btn.getAttribute('aria-pressed')==='true').dataset.filter
    const query=get('query').value.trim().toLowerCase()
    const topic=get('topic').value
    const results=rows.filter(row=>
      (!stage||row.dataset.stage===stage) && (!topic||topic===row.dataset.topic) &&
      row.querySelector('.story-title').textContent.toLowerCase().includes(query))
    rows.forEach(row=>row.hidden=true)
    results.slice((page-1)*8,page*8).forEach(row=>row.hidden=false)
    const unit=get('resultCount').dataset.unit || '篇'
    get('resultCount').textContent=results.length?'共 '+results.length+' '+unit:'沒有符合條件的資料'
    get('pages').replaceChildren()
    for(let i=1;i<=Math.ceil(results.length/8);i++){
      const button=document.createElement('button')
      button.textContent=i
      button.className='btn '+(i===page?'btn-brand':'btn-outline-brand')
      button.onclick=()=>refresh(i)
      get('pages').append(button)
    }
  }
  filters.forEach(btn=>btn.onclick=()=>filter(btn.dataset.filter))
  get('searchForm').onsubmit=e=>e.preventDefault()
  get('searchForm').onreset=()=>queueMicrotask(()=>filter(''))
  get('searchForm').oninput=()=>refresh()
  document.querySelectorAll('[data-withdraw]').forEach(form=>form.onsubmit=()=>confirm('確定下架這篇文章？讀者將無法再開啟文章。'))
  refresh()
}
if (get('editor')) {
  function update(){
    get('cover').className='cover mb-2 photo-'+get('Photo').value
    get('words').textContent=get('Body').value.length+' 字'
    if(get('actionType')){
      const scheduled=get('actionType').value==='schedule'
      get('Schedule').disabled=!scheduled
      get('Schedule').required=scheduled
      get('schedule').hidden=!scheduled
      get('submitStory').textContent=get('actionType').selectedOptions[0].textContent
    }
  }
  get('editor').oninput=update
  update()
  get('preview').addEventListener('show.bs.modal',()=>{
    const find=sel=>get('preview').querySelector(sel)
    find('h1').textContent=get('Title').value||'未命名文章'
    find('small').textContent=get('TopicId').selectedOptions[0]?.textContent||''
    find('blockquote').textContent=get('Summary').value
    find('.cover').className='cover my-4 photo-'+get('Photo').value
    find('.copy').replaceChildren()
    for(const line of get('Body').value.split(/\r?\n/).filter(Boolean)){
      const heading=line.startsWith('## ')
      const el=document.createElement(heading?'h3':'p')
      el.textContent=heading?line.slice(3):line
      find('.copy').append(el)
    }
    const bottle=get('BottleId').selectedOptions[0]
    find('strong').textContent=bottle?.dataset.visible==='yes'?'文中酒款　'+bottle.textContent:''
  })
}
if (get('topics')) {
  const topics=get('topics')
  let dragging=null
  function number(){
    Array.from(topics.children).forEach((row,i)=>{
      row.querySelector('.position').textContent=i+1
      row.querySelector('[data-shift="-1"]').disabled=i===0
      row.querySelector('[data-shift="1"]').disabled=i===topics.children.length-1
    })
  }
  for(const row of topics.children){
    row.ondragstart=()=>dragging=row
    row.ondragend=()=>dragging=null
    row.ondragover=e=>e.preventDefault()
    row.ondrop=e=>{
      e.preventDefault()
      if(dragging && dragging!==row){
        const rect=row.getBoundingClientRect()
        topics.insertBefore(dragging,e.clientY>rect.top+rect.height/2?row.nextElementSibling:row)
        number()
      }
    }
    row.querySelectorAll('[data-shift]').forEach(btn=>btn.onclick=()=>{
      if(btn.dataset.shift==='1')row.nextElementSibling?.after(row)
      else row.previousElementSibling?.before(row)
      number()
    })
  }
  number()
  get('order').onsubmit=()=>{
    get('order').querySelectorAll('input[name="ids"]').forEach(field=>field.remove())
    for(const row of topics.children){
      const field=document.createElement('input')
      field.type='hidden'
      field.name='ids'
      field.value=row.dataset.id
      get('order').append(field)
    }
  }
}

document.querySelectorAll('[data-listing]').forEach(form=>{
  form.onsubmit=()=>{
    const entity=form.dataset.listing
    if(!entity) return true
    const note=entity==='酒廠'?'旗下商品也會暫時隱藏。':''
    return confirm('確定下架這筆'+entity+'？'+note)
  }
})
if(get('catalogEditor')){
  const upload=get('Upload'), saved=get('savedImage'), reset=get('ResetImage')
  const canvas=get('selectedImage'), stock=get('stock')
  function display(){
    const file=upload.files[0]
    if(reset) reset.disabled=!!file
    const existing=saved && !reset?.checked
    if(saved) saved.hidden=!!file||!existing
    stock.hidden=!!file||!!existing
    if(stock.classList.contains('thumb')) stock.className='thumb photo-'+get('Photo').value
    canvas.hidden=!file
  }
  get('Photo').onchange=display
  if(reset)reset.onchange=display
  upload.onchange=async()=>{
    const file=upload.files[0]
    upload.setCustomValidity('')
    if(!file){display();return}
    try{
      if(file.size>5242880) throw new Error('too large')
      const bitmap=await createImageBitmap(file,{resizeWidth:640, imageOrientation:'from-image'})
      if(upload.files[0]!==file){bitmap.close();return}
      canvas.width=bitmap.width
      canvas.height=Math.min(bitmap.height,2048)
      canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height)
      bitmap.close()
    }catch{
      if(upload.files[0]!==file)return
      upload.setCustomValidity('圖片無法預覽，請選擇 5 MB 以內的 JPG、PNG 或 WebP。')
      upload.reportValidity()
    }
    display()
  }
  display()
}

// Guard rapid clicks and Enter submissions while a form navigation is pending.
document.addEventListener('submit', event => {
  const form = event.target
  if (event.defaultPrevented || form.method !== 'post') return
  if (form.dataset.pending) {
    event.preventDefault()
    return
  }
  form.dataset.pending = 'true'
})
window.addEventListener('pageshow', () => {
  document.querySelectorAll('form[data-pending]').forEach(form => delete form.dataset.pending)
})
