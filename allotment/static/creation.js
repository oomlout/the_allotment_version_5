/* Post creation and tag controls. No publishing or browser-worker actions. */
(() => {
  const search=document.getElementById('tag-search');
  const filter=()=>document.querySelectorAll('.tag-choice').forEach(label=>{
    label.hidden=!`${label.dataset.tagName} ${label.dataset.tagGroup}`.toLocaleLowerCase().includes(search.value.toLocaleLowerCase());
  });
  search?.addEventListener('input',filter);
  document.getElementById('create-tag')?.addEventListener('click',async event=>{
    const button=event.currentTarget,message=document.getElementById('tag-message');
    const data=new FormData();data.set('csrf',document.querySelector('[name="csrf"]').value);
    data.set('name',document.getElementById('new-tag-name').value);data.set('group',document.getElementById('new-tag-group').value);
    button.disabled=true;
    try {
      const response=await fetch(document.querySelector('.tag-picker').dataset.tagSave,{method:'POST',body:data,headers:{Accept:'application/json'}});
      if(!response.ok)throw new Error('Could not add tag. Check the name and try again.');
      const tag=await response.json();
      let checkbox=Array.from(document.querySelectorAll('[name="tags"]')).find(c=>c.value===tag.id);
      if(!checkbox){
        const label=document.createElement('label');label.className='tag-choice';label.dataset.tagName=tag.name;label.dataset.tagGroup=tag.group;
        checkbox=document.createElement('input');checkbox.type='checkbox';checkbox.name='tags';checkbox.value=tag.id;
        const name=document.createElement('span');name.textContent=tag.name;const group=document.createElement('small');group.textContent=tag.group;
        label.append(checkbox,name,group);document.querySelector('.tag-options').append(label);
      }
      checkbox.checked=true;search.value='';filter();document.getElementById('new-tag-name').value='';message.textContent='Tag added.';
    }catch(error){message.textContent=error.message;}finally{button.disabled=false;}
  });
  document.getElementById('catalogue-search')?.addEventListener('input',event=>{
    document.querySelectorAll('.tag-row').forEach(row=>row.hidden=!row.dataset.search.toLocaleLowerCase().includes(event.target.value.toLocaleLowerCase()));
    document.querySelectorAll('.tag-group').forEach(group=>group.hidden=!Array.from(group.querySelectorAll('.tag-row')).some(row=>!row.hidden));
  });
  document.querySelectorAll('[data-variant-select]').forEach(select=>{
    const update=()=>{const image=document.querySelector(`[data-variant-preview="${select.dataset.variantSelect}"]`);if(image)image.src=select.selectedOptions[0].dataset.src;};
    select.addEventListener('change',update);update();
  });
  let urls=[];
  document.querySelector('input[name="media"]')?.addEventListener('change',event=>{
    const holder=document.getElementById('upload-previews');if(!holder)return;
    urls.forEach(url=>URL.revokeObjectURL(url));urls=[];holder.replaceChildren();
    for(const file of event.target.files){
      const video=/\.(mp4|webm|mov)$/i.test(file.name);
      if(!video&&!file.type.startsWith('image/'))continue;
      const item=document.createElement(video?'video':'img');
      if(video){item.controls=true;item.preload='metadata';item.playsInline=true;}
      else item.alt=file.name;
      item.src=URL.createObjectURL(file);urls.push(item.src);holder.append(item);
    }
  });

  const form=document.getElementById('post-form');if(!form)return;
  const autoFill=form.querySelector('[value="harvest_project"]'),repoInput=form.elements.github_repo;
  const toggleAutoFill=()=>{autoFill.disabled=!repoInput.value.trim();};
  repoInput.addEventListener('input',toggleAutoFill);
  window.addEventListener('pageshow',()=>{autoFill.textContent='Auto-fill files';toggleAutoFill();});
  toggleAutoFill();
  const frame=document.getElementById('image-editor-frame'),editor=document.getElementById('inline-image-editor'),message=document.getElementById('creation-status');
  const media = document.getElementById('post-media');
  let busy=false,submitting=false;
  let editorFile = null;
  const removedMedia = new Set();
  const closeEditor = () => {
    frame.contentWindow?.allotmentImageEditor?.discardPending();
    editor.hidden = true;
    editorFile = null;
    frame.src = 'about:blank';
  };
  const hideRemovedMedia = keep => {
    keep.disabled = true;
    keep.closest('.existing-attachment').querySelector('video')?.pause();
    keep.closest('.existing-attachment').hidden = true;
  };
  media.addEventListener('click', event => {
    const remove = event.target.closest('[data-remove-image]');
    if (!remove || busy || submitting) return;
    const keep = remove.closest('.existing-attachment').querySelector('[name=keep_media]');
    removedMedia.add(keep.value);
    hideRemovedMedia(keep);
    if (keep.value === editorFile) closeEditor();
    const next = media.querySelector('.existing-attachment:not([hidden]) [data-remove-image]');
    (next || form.querySelector('.plant-actions button')).focus();
  });
  frame.addEventListener('load',()=>{
    if(frame.getAttribute('src')==='about:blank')return;
    if(!frame.contentDocument?.getElementById('image-editor')){
      message.textContent=frame.contentDocument?.querySelector('.panel p')?.textContent||'Image editor unavailable. The original attachment is kept.';
      editor.hidden=true;
    }
  });
  const saveCrops=async()=>{
    if(editor.hidden)return true;
    let api;
    const deadline=Date.now()+10000;
    do {
      if(editor.hidden)return true;
      api=frame.contentWindow?.allotmentImageEditor;
      if(api?.isReady())break;
      await new Promise(resolve=>setTimeout(resolve,50));
    }while(Date.now()<deadline);
    if(!api?.isReady()){message.textContent='Image editor is still loading. Try saving again.';return false;}
    const ok=await api.savePending();if(!ok)message.textContent='Save the image crops before continuing.';return ok;
  };
  const saveInline=async intent=>{
    if(busy)return false;
    busy=true;message.textContent='Saving draft…';
    try{
      if(!await saveCrops())return false;
      const data=new FormData(form);data.set('intent',intent);
      form.inert=true;
      const response=await fetch(form.action,{method:'POST',body:data,headers:{Accept:'application/json'}});
      if(response.status===413)throw new Error('Upload too large. Keep the combined files under 250 MiB.');
      if(!response.ok){
        if(response.headers.get('Content-Type')?.includes('application/json'))throw new Error((await response.json()).error);
        const doc=new DOMParser().parseFromString(await response.text(),'text/html');
        throw new Error(doc.querySelector('.panel p')?.textContent||'Could not save this draft.');
      }
      const result=await response.json();form.querySelector('[name=post_id]').value=result.post_id;
      form.elements.existing_seed.value='1';
      for (const [name, value] of Object.entries(result.filled_fields || {})) {
        const field = form.elements.namedItem(name);
        if (field && field.value === data.get(name)) {
          field.value = value;
          field.dispatchEvent(new Event('change', {bubbles:true}));
        }
      }
      document.getElementById('seed-resources').innerHTML=result.resources_html;
      document.getElementById('project-status').innerHTML=result.project_html;
      form.elements.resources.value='';
      media.innerHTML = result.media_html;
      if (removedMedia.size && !editor.hidden) closeEditor();
      removedMedia.clear();
      form.querySelector('[name=media]').value='';document.getElementById('upload-previews').replaceChildren();document.getElementById('file-summary').textContent='';
      urls.forEach(url=>URL.revokeObjectURL(url));urls=[];
      history.replaceState(null,'',result.compose_url);
      if (result.editor_url && intent !== 'save_field') {
        editorFile = result.editor_file;
        editor.hidden = false;
        frame.src = result.editor_url;
      }
      message.textContent='Draft saved.';
      return true;
    }catch(error){message.textContent=error.message;return false;}finally{busy=false;form.inert=false;toggleAutoFill();}
  };
  function enableField(row){
    const input=row.querySelector('input,textarea'),button=row.querySelector('[data-field-toggle]');
    const caption=row.querySelector('label');
    function editing(open){
      input.readOnly=!open;
      input.tabIndex=open?0:-1;
      row.classList.toggle('editing',open);
      button.title=(open?'Save ':'Edit ')+caption.textContent;
      button.setAttribute('aria-label',button.title);
      button.querySelector('[data-check]').hidden=!open;
      button.querySelector('[data-pencil]').hidden=open;
    }
    editing(false);button.hidden=false;
    input.addEventListener('click',()=>editing(true));
    button.addEventListener('click',async()=>{
      if(input.readOnly){editing(true);input.focus();return;}
      if(!input.reportValidity())return;
      if(await saveInline('save_field')){editing(false);button.focus();}
      else input.focus();
    });
    return editing;
  }
  form.querySelectorAll('[data-plant-field]').forEach(enableField);
  form.querySelector('[name=media]').addEventListener('change',event=>{
    const files=Array.from(event.target.files);
    if(files.length)saveInline(files.every(f=>/\.(mp4|webm|mov)$/i.test(f.name))?'save_field':'images');
  });
  form.addEventListener('submit',async event=>{
    if(submitting){
      if(event.submitter===autoFill)autoFill.textContent='Copying project files…';
      return;
    }
    event.preventDefault();if(busy)return;
    const intent=event.submitter?.value||'save';
    if(intent==='images'||intent.startsWith('image:')){await saveInline(intent);return;}
    if(form.elements.seed_kind.value==='project'&&!repoInput.value.trim()){
      repoInput.click();repoInput.focus();
      message.textContent='Enter the GitHub repository for this project.';
      return;
    }
    busy=true;
    try{if(await saveCrops()){submitting=true;const button=event.submitter;setTimeout(()=>form.requestSubmit(button||undefined),0);}}
    finally{busy=false;}
  });
  document.getElementById('close-image-editor').addEventListener('click',async()=>{
    if(busy)return;busy=true;
    try{if(await saveCrops())closeEditor();}finally{busy=false;}
  });
  window.addEventListener('message',async event=>{
    if(event.origin!==location.origin||event.source!==frame.contentWindow)return;
    if(event.data?.type==='allotment-editor-height')frame.style.height=Math.min(5000,Math.max(500,Number(event.data.height)||500))+'px';
    if(event.data?.type==='allotment-crops-saved'&&!busy){
      const attachments = media.querySelector('.attachment-list');
      const id=form.querySelector('[name=post_id]').value,url=new URL(location.href);url.pathname=url.pathname.replace(/\/compose\/.*$/,'/compose/'+encodeURIComponent(id)+'/media');url.search='';
      const response=await fetch(url);if(!response.ok)return;
      const html = await response.text();
      if (busy || media.querySelector('.attachment-list') !== attachments) return;
      media.innerHTML = html;
      for (const keep of media.querySelectorAll('[name=keep_media]')) {
        if (removedMedia.has(keep.value)) hideRemovedMedia(keep);
      }
    }
  });
  const links=document.getElementById('post-links');
  const relabel=()=>[...links.children].forEach((row,index)=>{
    const label=row.querySelector('label'),input=row.querySelector('input'),toggle=row.querySelector('[data-field-toggle]');
    input.id='seed-link-'+(index+1);label.htmlFor=input.id;label.textContent='Link '+(index+1);
    toggle.setAttribute('aria-controls',input.id);
    toggle.title=(input.readOnly?'Edit ':'Save ')+label.textContent;toggle.setAttribute('aria-label',toggle.title);
  });
  document.getElementById('add-link').addEventListener('click',()=>{
    if(links.children.length>=12){message.textContent='Use up to 12 links including the repository.';return;}
    const row=document.getElementById('new-seed-link').content.firstElementChild.cloneNode(true);
    links.append(row);relabel();
    const edit=enableField(row.querySelector('[data-plant-field]'));
    edit(true);row.querySelector('input').focus();
  });
  links.addEventListener('click',event=>{if(event.target.closest('[data-remove-link]')){event.target.closest('.link-input-row').remove();relabel();}});
})();

const sourceMode = document.getElementById('content-mode');
if (sourceMode) {
  const showSource = () => document.querySelectorAll('[data-source-mode]').forEach(label => {
    label.hidden = label.dataset.sourceMode !== sourceMode.value;
  });
  sourceMode.addEventListener('change', showSource);
  showSource();
}

document.getElementById('seed-markdown')?.addEventListener('change', async event => {
  const file = event.target.files[0];
  if (file) document.querySelector('[name=full_post]').value = await file.text();
});
