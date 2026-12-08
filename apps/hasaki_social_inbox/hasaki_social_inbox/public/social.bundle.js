import {createApp,h,shallowRef} from 'vue/dist/vue.esm-bundler.js';
import Messenger from './social/messenger.js';
import Tracking from './social/tracking.js';
import Order from './social/order.js';
import {paths} from './social/shared.js';
import Header from './social/header.js';
import Home from './social/home.js';
import Directory from './social/directory.js';
const policy=window.hasaki_capabilities||{};
const responsibilities=window.hasaki_social_responsibilities||{};
const initialDestination=window.hasaki_initial_destination??(location.pathname.replace(/^\/crm/,'')+location.search);
const can=action=>!(policy.permissions_enabled||policy.enabled)||!!policy.actions?.[action];

// Version-scoped bridge: only the root Vue app lookup is private. Routes use the
// public Vue Router addRoute API; the native CRM layout and guards stay in charge.
const expected=['/messenger','/social-tracking','/orders'];
const svg=name=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>';
let router,observer;
function brandTitle(){
 const plain=document.title.replace(/\s*(?:\||·|—|-)\s*(?:Frappe CRM|Hasaki CRM)\s*$/,'').trim();
 const next=['','CRM','Frappe CRM','Hasaki CRM'].includes(plain)?'Hasaki CRM':plain+' | Hasaki CRM';
 if(document.title!==next)document.title=next;
}
const titleObserver=new MutationObserver(brandTitle);titleObserver.observe(document.head,{childList:true,subtree:true,characterData:true});brandTitle();

function navigate(path,query={}){return router.push({path,query});}
function bridge(Page){return {name:'HasakiSocialRoute',render(){return h('div',{class:'hasaki-social-root'});},mounted(){
 const route=shallowRef(router.currentRoute.value);
 this.stopSocialRoute=router.afterEach((to,from,failure)=>{if(!failure)route.value=router.currentRoute.value;});
 this.socialApp=createApp({components:{Header,Page},setup:()=>({navigate,route}),template:'<Header :route="route"/><Page :navigate="navigate" :route="route"/>'});this.socialApp.config.errorHandler=(error)=>{this.$el.dataset.renderError=error.name;console.error('Hasaki workspace render: '+String(error.message).slice(0,200));};this.socialApp.mount(this.$el);
},beforeUnmount(){this.stopSocialRoute?.();this.socialApp?.unmount();}};}
function refreshNav(){
 const selected=router.currentRoute.value.path;
 document.body.classList.add('hasaki-crm-shell');
 if((policy.permissions_enabled||policy.enabled)){
  document.body.classList.add('hsk-business-workspace');
  for(const block of document.querySelectorAll('.hsk-native-sidebar .mt-auto > .mb-1'))block.dataset.hskOnboarding='true';
  for(const panel of document.querySelectorAll('.fixed')){const text=panel.textContent||'';if(/getting started/i.test(text)&&/welcome to/i.test(text)&&panel.getBoundingClientRect().width<=420)panel.dataset.hskOnboarding='true';}
  for(const button of document.querySelectorAll('button')){if(/^getting started/i.test(button.textContent.trim()))(button.closest('.mb-1')||button).dataset.hskOnboarding='true';}
 }
 const title=selected.startsWith('/orders')?'Đơn hàng':selected==='/social-tracking'?'Theo dõi hiệu quả':selected==='/messenger'?'Messenger':null;
 if(title&&document.title!==title+' | Hasaki CRM')document.title=title+' | Hasaki CRM';
 for(const brand of document.querySelectorAll('.hsk-brand'))brand.remove();
 document.body.classList.toggle('hasaki-social-route',expected.some(p=>selected===p||selected.startsWith(p+'/')));
 for(const panel of document.querySelectorAll('div.fixed.right-0.w-80')){if(panel.querySelector('button[aria-label="Minimize"],button[aria-label="Maximize"]')&&panel.querySelector('button[aria-label="Close"]'))panel.dataset.hskOnboarding='true';}

 for(const item of document.querySelectorAll('[data-hsk-route]')){const matchesPath=selected===item.dataset.hskRoute||(item.dataset.hskRoute==='/orders'&&selected.startsWith('/orders/'));const active=matchesPath&&(item.dataset.hskView===undefined||item.dataset.hskView===(router.currentRoute.value.query.view||''))&&(item.dataset.hskPanel===undefined||item.dataset.hskPanel===(router.currentRoute.value.query.panel||''));item.classList.toggle('active',active);if(active)item.setAttribute('aria-current','page');else item.removeAttribute('aria-current');}
}
function link(label,path,icon){const a=document.createElement('a');a.href='/crm'+path;a.dataset.hskRoute=path;a.className='hsk-sidebar-link';a.innerHTML=svg(icon)+'<span>'+label+'</span>';a.title=label;a.onclick=e=>{if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;e.preventDefault();if(a.closest('[role=dialog]'))document.querySelector('[data-hsk-mobile-menu]')?.click();navigate(path);};return a;}
const nativeRecordPolicies=new Map();
function nativeActionAllowed(label){
 if(!(policy.permissions_enabled||policy.enabled)||policy.role==='admin')return true;
 const path=router.currentRoute.value.path;
 if(/^(Create|Tạo)$/i.test(label)){
  if(path.startsWith('/leads'))return policy.role==='marketing'||policy.role==='manager';
  if(path.startsWith('/deals'))return policy.role==='manager';
  if(path.startsWith('/tasks'))return policy.role!=='warehouse';
 }
 if(/convert.*deal|chuyển.*cơ hội/i.test(label)){
  if(!can('qualify'))return false;
  const match=path.match(/^\/leads\/([^/]+)$/);
  const known=match&&nativeRecordPolicies.get(match[1]);return !!known?.can_write&&!known?.social_case;
 }
 if(/import|nhập dữ liệu/i.test(label))return can('configure');
 if(/delete|xóa|export|xuất dữ liệu/i.test(label))return can('reports');
 if(/customiz|tùy chỉnh|cấu hình|enrich|làm giàu/i.test(label))return can('configure');
 return true;
}
function vnodeText(v){if(typeof v==='string')return v;if(Array.isArray(v))return v.map(vnodeText).join('');return v&&typeof v==='object'?vnodeText(v.children):'';}
const guardedNativeInstances=new Set();
function guardNativeRender(instance,name){
 if(policy.role==='admin'||instance.__hasakiActionGuard)return;
 // Header slots are teleported into AppHeader: their Vue parent is not the
 // record page. Resolve business context from the native router, not ancestry.
 if(!/^\/(leads|deals|contacts|tasks)(?:\/|$)/.test(router.currentRoute.value.path))return;
 if(!['Button','Dropdown','AssignTo','CustomActions','EnrichFromWebsite'].includes(name))return;
 instance.__hasakiActionGuard=true;guardedNativeInstances.add(instance);const original=instance.render;
 if(typeof original!=='function')return;
 instance.render=function(...args){
  if(['CustomActions','EnrichFromWebsite'].includes(name))return null;
  if(name==='AssignTo'&&!can('assign'))return null;
  if(name==='Dropdown'&&Array.isArray(instance.props.options)){
   const current=instance.props.options,allowedOptions=current.filter(o=>nativeActionAllowed(o.label||''));
   if(allowedOptions.length!==current.length)instance.props.options=allowedOptions;
  }
  const rendered=original.apply(this,args);
  if(name==='Button'&&!nativeActionAllowed(String(instance.props.label||vnodeText(rendered)).trim()))return null;
  return rendered;
 };
 instance.update();
 const match=router.currentRoute.value.path.match(/^\/leads\/([^/]+)$/);
 if(match&&!nativeRecordPolicies.has(match[1])){
  nativeRecordPolicies.set(match[1],null);
  fetch('/api/method/hasaki_social_inbox.business_dashboard.native_record_policy?'+new URLSearchParams({doctype:'CRM Lead',name:match[1]}),{credentials:'same-origin'}).then(r=>r.ok?r.json():null).then(r=>{nativeRecordPolicies.set(match[1],r?.message||{});for(const c of guardedNativeInstances){if(c.isUnmounted)guardedNativeInstances.delete(c);else c.update();}}).catch(()=>{});
 }
}
const ownedSidebars=new Set();
const foldedGroups=new Set();
const scopedSidebar=()=>!!(policy.permissions_enabled||policy.enabled)&&policy.role!=='admin';
function sidebarItem(item){
 const u=new URL(item.url,location.origin),route=router.currentRoute.value;
 const active=('/crm'+route.path===u.pathname||(u.pathname==='/crm/orders'&&route.path.startsWith('/orders/')))&&(u.searchParams.get('view')||'')===(route.query.view||'')&&(u.searchParams.get('panel')||'')===(route.query.panel||'');
 return h('a',{href:item.url,class:['hsk-sidebar-link',active?'active':''],'data-capability':item.key,'data-hsk-route':u.pathname.slice(4),'data-hsk-view':u.searchParams.get('view')||'','data-hsk-panel':u.searchParams.get('panel')||'','aria-current':active?'page':undefined,onClick:e=>{if(!u.pathname.startsWith('/crm')||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();navigate(u.pathname.slice(4),Object.fromEntries(u.searchParams));}},[h('span',{innerHTML:svg(item.icon)}),h('span',item.key==='home'?'Dashboard':item.label)]);
}
function sidebarGroup(title,items){
 if(!items.length)return null;
 const folded=foldedGroups.has(title);
 return h('section',{class:'hsk-restored-group'},[
  h('button',{class:'hsk-sidebar-heading','aria-expanded':!folded,onClick:()=>{folded?foldedGroups.delete(title):foldedGroups.add(title);for(const instance of ownedSidebars)if(!instance.isUnmounted)instance.update();}},[h('span',title),h('span',{class:folded?'folded':'',innerHTML:svg('down')})]),
  h('div',{class:'hsk-business-nav',hidden:folded},items.map(sidebarItem))
 ]);
}
async function logout(){
 await fetch('/api/method/logout',{method:'POST',credentials:'same-origin',headers:{'X-Frappe-CSRF-Token':window.csrf_token}});
 // Frappe's native login remains in charge. Discard all app stores across users.
 location.replace('/login?redirect-to=/crm/');
}
function businessSidebar(){
 // CRM 1.92 has no sidebar extension hook. The version-pinned adapter replaces
 // AppSidebar's render function with server-owned capabilities, NOT hidden DOM.
 // Native router/core source remain untouched; no shared settings menu survives.
 const nativeApp=document.getElementById('app')?.__vue_app__;
 const root=nativeApp?._instance||nativeApp?._container?._vnode?.component;
 const seen=new Set();
 function walk(v){
  if(!v||typeof v!=='object'||seen.has(v))return;seen.add(v);
  const instance=v.component;
  if(instance){
   const name=instance.type?.__name||instance.type?.name;
   if(['CommandPalette','Settings','HelpModal','IntermediateStepModal'].includes(name)&&policy.role!=='admin'&&!instance.__hasakiRestricted){instance.__hasakiRestricted=true;instance.render=()=>null;instance.update();return;}
   if(name==='AppSidebar'&&!ownedSidebars.has(instance)){
    ownedSidebars.add(instance);
    instance.render=()=>h('nav',{class:'hsk-owned-sidebar', 'aria-label':'Nghiệp vụ'},[
     h('div',{class:'hsk-owned-brand'},[h('img',{src:'/assets/hasaki_social_inbox/branding/hasaki-icon.png',alt:'Hasaki'}),h('div',[h('strong','Hasaki CRM'),h('small',policy.user_label||'')])]),
     sidebarGroup('Workspace',(policy.navigation||[]).filter(item=>!['inbox','tracking'].includes(item.key))),
     sidebarGroup('Social',(policy.navigation||[]).filter(item=>['inbox','tracking'].includes(item.key))),
     h('button',{class:'hsk-sidebar-link hsk-owned-logout',onClick:logout},'Đăng xuất')
    ]);
    instance.update();
    return;
   }
   guardNativeRender(instance,name);
   walk(instance.subTree);
  }
  if(Array.isArray(v.children))v.children.forEach(walk);
 }
 walk(root?.subTree);
 // Explicit updates also handle router refs belonging to the native Vue app.
 for(const instance of ownedSidebars){if(instance.isUnmounted)ownedSidebars.delete(instance);else instance.update();}
 document.body.classList.add('hsk-business-workspace');
 refreshNav();
}

function sidebar(){
 if(scopedSidebar()){businessSidebar();return;}

 const notices=document.querySelectorAll('#notifications-btn');
 for(const notice of notices){const container=notice.closest('[class*="group/sidebar-item"]')?.parentElement;if(!container||container.querySelector(':scope > .hsk-sidebar-social'))continue;
  container.closest('nav')?.classList.add('hsk-native-sidebar');
  container.classList.add('hsk-sidebar-scroll');
  const group=document.createElement('section');group.className='hsk-sidebar-social';group.setAttribute('aria-label','Social');
  const toggle=document.createElement('button');toggle.className='hsk-sidebar-heading';toggle.innerHTML='<span>Social</span>'+svg('down');toggle.setAttribute('aria-expanded','true');toggle.setAttribute('aria-label','Social');
  const items=document.createElement('nav');if(!responsibilities.enabled||responsibilities.chat)items.append(link('Messenger','/messenger','message'));if(!responsibilities.enabled||responsibilities.tracking)items.append(link('Tracking','/social-tracking','chart'));toggle.onclick=()=>{items.hidden=!items.hidden;toggle.setAttribute('aria-expanded',String(!items.hidden));};group.append(toggle,items);container.append(group);
  const firstNav=container.querySelector('nav');
  if(firstNav&&!container.querySelector('.hsk-workspace-heading')){const heading=document.createElement('button');heading.className='hsk-sidebar-heading hsk-workspace-heading';heading.innerHTML='<span>Workspace</span>'+svg('down');heading.setAttribute('aria-expanded','true');heading.setAttribute('aria-label','Workspace');heading.onclick=()=>{firstNav.hidden=!firstNav.hidden;heading.setAttribute('aria-expanded',String(!firstNav.hidden));};firstNav.before(heading);}
  for(const row of container.querySelectorAll(':scope > [class*="group/sidebar-item"]'))row.dataset.hskToolbar='true';
  const nativeNav=container.closest('nav');const bottom=nativeNav?.querySelector(':scope > div > .mt-auto');
  if(bottom&&!bottom.querySelector('.hsk-settings-link')){const settings=document.createElement('button');settings.className='hsk-sidebar-link hsk-settings-link';settings.innerHTML=svg('settings')+'<span>Cài đặt</span>';settings.setAttribute('aria-label','Cài đặt CRM');settings.onclick=()=>{nativeNav.querySelector(':scope > div > button')?.click();setTimeout(()=>{const item=[...document.querySelectorAll('[role=menuitem]')].find(e=>/^(Settings|Cài đặt)(\s|$)/.test(e.textContent.trim()));item?.click();},100);};bottom.prepend(settings);}
  const gettingStarted=nativeNav?.querySelector(':scope > div > .mt-auto > .mb-1');if(gettingStarted)gettingStarted.dataset.hskOnboarding='true';
if(firstNav&&!container.querySelector('.hsk-orders-link')){const orders=link('Đơn hàng','/orders','bag');orders.classList.add('hsk-orders-link');firstNav.append(orders);}

 }
 refreshNav();
}
async function start(){
 for(let i=0;i<200;i++){const app=document.getElementById('app')?.__vue_app__;router=app?.config.globalProperties.$router;if(router)break;await new Promise(r=>setTimeout(r,100));}
 if(!router){document.documentElement.dataset.hasakiBridge='unavailable';return;}

 if(window.__hasakiSocialRoutes)return;window.__hasakiSocialRoutes=true;
 if((policy.permissions_enabled||policy.enabled))router.addRoute({path:'/workspace',name:'Hasaki Workspace',component:bridge(Home)});
 router.beforeEach(to=>{
  if(responsibilities.enabled&&((to.path.startsWith('/messenger')&&!responsibilities.chat)||(to.path.startsWith('/social-tracking')&&!responsibilities.tracking)))return {path:responsibilities.landing};
  if(!(policy.permissions_enabled||policy.enabled)||policy.role==='admin')return;
  const path=to.path;let action;
  if(path.startsWith('/orders')&&((to.query.view==='delivery'&&!can('fulfill'))||(to.query.view==='payments'&&!can('reconcile'))))return {path:'/orders'};
  if(path==='/products')action='products';else if(path==='/skin-profiles')action='skin';else if(path.startsWith('/messenger'))action='inbox';else if(path.startsWith('/social-tracking'))action='tracking';else if(path.startsWith('/orders'))action='order_read';else if(path.startsWith('/leads'))action='lead';else if(path.startsWith('/deals'))action='deal';else if(path.startsWith('/contacts'))action='contact';else if(path.startsWith('/tasks'))action='tasks';
  const relatedRead=(/^\/deals\/(?!view(?:\/|$))[^/]+$/.test(path)&&can('qualify'))||(/^\/leads\/(?!view(?:\/|$))[^/]+$/.test(path)&&can('deal'));
  if((action&&!can(action)&&!relatedRead)||(!action&&path!=='/workspace'))return {path:'/workspace'};
 });
 router.addRoute({path:'/messenger',name:'Hasaki Messenger',component:bridge(Messenger)});
 router.addRoute({path:'/social-tracking',name:'Hasaki Social Tracking',component:bridge(Tracking)});
 router.addRoute({path:'/products',name:'Hasaki Products',component:bridge(Directory)});
 router.addRoute({path:'/skin-profiles',name:'Hasaki Skin Profiles',component:bridge(Directory)});
 router.addRoute({path:'/orders/:order?',name:'Hasaki Order',component:bridge(Order)});
 router.afterEach(()=>{refreshNav();setTimeout(sidebar,50);});
 observer=new MutationObserver(()=>{if(scopedSidebar())businessSidebar();else if(!document.querySelector('.hsk-sidebar-social'))sidebar();else refreshNav();});observer.observe(document.body,{childList:true,subtree:true});
 // A direct multi-segment URL can leave the core's first unmatched navigation
 // pending. Resolve it immediately after registration instead of waiting for it.
 const desired=['','/'].includes(initialDestination)?(scopedSidebar()?'/workspace':'/dashboard'):initialDestination+location.hash;
 await router.isReady();await router.replace(desired||'/');sidebar();document.documentElement.dataset.hasakiBridge='ready';
}
start();
