// App-owned CRM overlay; core router, sidebar and pipeline remain untouched.
(() => {
  if (document.getElementById('hasaki-social-launcher')) return;
  const nav=document.createElement('nav');nav.id='hasaki-social-launcher';nav.setAttribute('aria-label','Hasaki Social Inbox');
  Object.assign(nav.style,{position:'fixed',right:'18px',bottom:'18px',zIndex:'60',display:'flex',gap:'8px',padding:'10px',background:'#fff',border:'1px solid #ddd',borderRadius:'12px',boxShadow:'0 2px 12px #0002'});
  const dialog=document.createElement('dialog');dialog.id='hasaki-social-panel';dialog.setAttribute('aria-label','Social Inbox trong CRM');
  Object.assign(dialog.style,{width:'min(1500px,96vw)',height:'94vh',padding:'0',border:'1px solid #cbd5cd',borderRadius:'12px',overflow:'hidden'});
  const bar=document.createElement('div');Object.assign(bar.style,{display:'flex',justifyContent:'space-between',alignItems:'center',padding:'10px 16px',borderBottom:'1px solid #ddd',background:'#fff'});
  const title=document.createElement('strong'),close=document.createElement('button');close.textContent='Đóng Social Inbox';close.onclick=()=>dialog.close();bar.append(title,close);
  const frame=document.createElement('iframe');frame.title='Social Inbox';Object.assign(frame.style,{border:'0',width:'100%',height:'calc(100% - 52px)'});dialog.append(bar,frame);document.body.append(dialog);
  dialog.addEventListener('close',()=>{frame.src='about:blank';});
  for(const [label,path] of [['Messenger','/hasaki-messenger']]){
    const a=document.createElement('a');a.textContent=label;a.href=path;Object.assign(a.style,{padding:'6px 12px',color:'#166534',fontWeight:'600'});
    a.onclick=e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();title.textContent=label+' · Hasaki CRM';frame.src=path+'?embedded=1';dialog.showModal();};nav.append(a);
  }
  document.body.append(nav);
})();
