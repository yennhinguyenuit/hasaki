import {createApp,h} from 'vue/dist/vue.esm-bundler.js';
import Messenger from './social/messenger.js';
import Tracking from './social/tracking.js';
import Order from './social/order.js';
import {paths} from './social/shared.js';
import Header from './social/header.js';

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
 const route=this.$route;
 this.socialApp=createApp({components:{Header,Page},setup:()=>({navigate,route}),template:'<Header :route="route"/><Page :navigate="navigate" :route="route"/>'});this.socialApp.config.errorHandler=(error)=>{this.$el.dataset.renderError=error.name;console.error('Hasaki workspace render: '+String(error.message).slice(0,200));};this.socialApp.mount(this.$el);
},beforeUnmount(){this.socialApp?.unmount();}};}
function refreshNav(){
 const selected=router.currentRoute.value.path;
 document.body.classList.add('hasaki-crm-shell');
 const title=selected.startsWith('/orders')?'Đơn hàng':selected==='/social-tracking'?'Social Tracking':selected==='/messenger'?'Messenger':null;
 if(title&&document.title!==title+' | Hasaki CRM')document.title=title+' | Hasaki CRM';
 for(const brand of document.querySelectorAll('.hsk-brand'))brand.remove();
 document.body.classList.toggle('hasaki-social-route',expected.some(p=>selected===p||selected.startsWith(p+'/')));
 for(const panel of document.querySelectorAll('div.fixed.right-0.w-80')){if(panel.querySelector('button[aria-label="Minimize"],button[aria-label="Maximize"]')&&panel.querySelector('button[aria-label="Close"]'))panel.dataset.hskOnboarding='true';}

 for(const item of document.querySelectorAll('[data-hsk-route]')){const active=selected===item.dataset.hskRoute||(item.dataset.hskRoute==='/orders'&&selected.startsWith('/orders/'));item.classList.toggle('active',active);if(active)item.setAttribute('aria-current','page');else item.removeAttribute('aria-current');}
}
function link(label,path,icon){const a=document.createElement('a');a.href='/crm'+path;a.dataset.hskRoute=path;a.className='hsk-sidebar-link';a.innerHTML=svg(icon)+'<span>'+label+'</span>';a.title=label;a.onclick=e=>{if(e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;e.preventDefault();if(a.closest('[role=dialog]'))document.querySelector('[data-hsk-mobile-menu]')?.click();navigate(path);};return a;}
function sidebar(){
 const notices=document.querySelectorAll('#notifications-btn');
 for(const notice of notices){const container=notice.closest('[class*="group/sidebar-item"]')?.parentElement;if(!container||container.querySelector(':scope > .hsk-sidebar-social'))continue;
  container.closest('nav')?.classList.add('hsk-native-sidebar');
  container.classList.add('hsk-sidebar-scroll');
  const group=document.createElement('section');group.className='hsk-sidebar-social';group.setAttribute('aria-label','Social');
  const toggle=document.createElement('button');toggle.className='hsk-sidebar-heading';toggle.innerHTML='<span>Social</span>'+svg('down');toggle.setAttribute('aria-expanded','true');toggle.setAttribute('aria-label','Social');
  const items=document.createElement('nav');items.append(link('Messenger','/messenger','message'),link('Tracking','/social-tracking','chart'));toggle.onclick=()=>{items.hidden=!items.hidden;toggle.setAttribute('aria-expanded',String(!items.hidden));};group.append(toggle,items);container.append(group);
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
 router.addRoute({path:'/messenger',name:'Hasaki Messenger',component:bridge(Messenger)});
 router.addRoute({path:'/social-tracking',name:'Hasaki Social Tracking',component:bridge(Tracking)});
 router.addRoute({path:'/orders/:order?',name:'Hasaki Order',component:bridge(Order)});
 router.afterEach(()=>{refreshNav();setTimeout(sidebar,50);});
 observer=new MutationObserver(()=>{if(!document.querySelector('.hsk-sidebar-social'))sidebar();else refreshNav();});observer.observe(document.body,{childList:true,subtree:true});
 // A direct multi-segment URL can leave the core's first unmatched navigation
 // pending. Resolve it immediately after registration instead of waiting for it.
 const desired=location.pathname.replace(/^\/crm/,'')+location.search+location.hash;
 await router.replace(desired||'/');sidebar();document.documentElement.dataset.hasakiBridge='ready';
}
start();
