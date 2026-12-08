import {ref, watch} from 'vue/dist/vue.esm-bundler.js';
const csrf=()=>document.getElementById('social-inbox').dataset.csrf;
export default {
  props:['conversation','channel','items','identityConfirmed','linksSaved','orders','selectedOrder'],
  emits:['updated'],
  setup(props,{emit}) {
    const data=ref(null),busy=ref(false),error=ref(''),notice=ref(''),first=ref(''),last=ref(''),email=ref(''),phone=ref(''),manualOwner=ref('');
    const kind=ref('lead'),stage=ref(''),reason=ref(''),lostNotes=ref(''),note=ref(''),purpose=ref('followup'),due=ref('');
    const quotePreview=ref(null),quote=ref(''),orderStage=ref('Processing'),ack=ref(null);
    let noteId=null,taskId=null,quoteId=null,ackId=null,loaded=null,loadSequence=0;
    const quoteRequests=new Map();
    async function api(method,args={},post=true,blob=false){
      const body={conversation:props.conversation.name,channel:'Facebook',...args};
      const res=await fetch('/api/method/hasaki_social_inbox.workflow.'+method+(post?'':'?'+new URLSearchParams(body)),{method:post?'POST':'GET',credentials:'same-origin',cache:'no-store',headers:post?{'Content-Type':'application/json','X-Frappe-CSRF-Token':csrf()}:{},body:post?JSON.stringify(body):undefined});
      if(!res.ok) {
        let text='Thao tác CRM02 thất bại. Kiểm tra quyền, liên kết CRM và tải lại dữ liệu.';
        try{const value=await res.json();const messages=JSON.parse(value._server_messages||'[]');const last=messages.length?JSON.parse(messages[messages.length-1]):null;if(last?.message)text=String(last.message).replace(/<[^>]*>/g,'');}catch{}
        throw new Error(text);
      }
      if(blob){if(!(res.headers.get('content-type')||'').includes('application/pdf'))throw new Error('Không nhận được PDF hợp lệ.');return res.blob();}
      const value=await res.json();if(value.exc)throw new Error('Không thể thực hiện thao tác CRM02.');return value.message;
    }
    async function load(){const id=props.conversation.name,sequence=++loadSequence;const value=await api('summary',{_request:crypto.randomUUID()},false);if(props.conversation.name===id&&sequence===loadSequence){data.value=value;loaded=id;}}
    async function run(fn){if(busy.value)return;busy.value=true;error.value='';notice.value='';try{if(!props.linksSaved)throw new Error('Lưu liên kết CRM trước khi thực hiện CRM02.');await fn();}catch(e){error.value=e.message;}finally{busy.value=false;}}
    async function changed(){quotePreview.value=null;await load();emit('updated');}
    function verified(){if(!props.identityConfirmed||!props.conversation.customer)throw new Error('Xác minh Contact và đánh dấu xác nhận danh tính trước.');}
    async function createLead(){const r=await api('create_lead',{first_name:first.value,last_name:last.value,email:email.value,mobile_no:phone.value,manual_owner:manualOwner.value});notice.value='Đã liên kết Lead '+r.lead+' · '+r.assignment_mode;await changed();}
    async function convert(){verified();const r=await api('convert_lead',{identity_confirmed:1});notice.value='Đã chuyển theo controller CRM: '+r.deal;await changed();}
    async function saveStage(){const row=data.value?.[kind.value];if(!row)throw new Error('Chưa có hồ sơ CRM.');await api('set_stage',{kind:kind.value,status:stage.value,modified:row.modified,version:row.version,lost_reason:reason.value,lost_notes:lostNotes.value});notice.value='Đã cập nhật pipeline và lịch sử CRM.';await changed();}
    async function saveNote(){noteId ||= crypto.randomUUID();await api('add_note',{note:note.value,request_id:noteId});note.value='';noteId=null;notice.value='Đã lưu ghi chú nhu cầu vào lịch sử CRM.';await changed();}
    async function previewQuote(){verified();quotePreview.value=await api('preview_quote',{items:props.items,identity_confirmed:1});quoteId=crypto.randomUUID();}
    async function saveQuote(){verified();if(!quotePreview.value||!quoteId)return;const r=await api('save_quote',{items:props.items,preview_token:quotePreview.value.preview_token,identity_confirmed:1,request_id:quoteId});quote.value=r.quote;notice.value='Đã lưu báo giá '+r.quote+' và cập nhật sản phẩm trên Deal.';await changed();}
    async function pdf(){const blob=await api('download_quote',{quote:quote.value},true,true);const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=quote.value+'.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
    async function sendQuote(){verified();const key=props.conversation.name+':'+quote.value;if(!quoteRequests.has(key))quoteRequests.set(key,crypto.randomUUID());const r=await api('send_quote',{quote:quote.value,request_id:quoteRequests.get(key),identity_confirmed:1});notice.value='Báo giá gửi qua kênh: '+r.delivery_status+(r.duplicate?' · Không gửi lặp.':'');emit('updated');}
    async function task(){taskId ||= crypto.randomUUID();const r=await api('schedule_task',{purpose:purpose.value,due_date:due.value,request_id:taskId});taskId=null;notice.value='Đã tạo lịch '+r.task;await changed();}
    async function done(row){await api('complete_task',{task:row.name});notice.value='Đã hoàn tất công việc.';await changed();}
    async function track(){const row=props.orders.find(r=>r.name===props.selectedOrder);if(!row)throw new Error('Chọn đơn thuộc hội thoại trước.');await api('track_order',{order:row.name,status:orderStage.value,modified:row.modified});notice.value='Đã cập nhật trạng thái đơn và lịch sử. Thanh toán được đối soát riêng.';await changed();}
    async function previewAck(){ack.value=await api('acknowledgement_preview');}
    async function sendAck(){ackId ||= crypto.randomUUID();const r=await api('send_acknowledgement',{request_id:ackId});notice.value=r.duplicate?'Yêu cầu email này đã được đưa vào hàng đợi.':'Đã đưa email vào hàng đợi; chưa xác nhận giao thành công.';await changed();}
    watch(()=>props.conversation.name,()=>{data.value=null;quotePreview.value=null;quote.value='';ack.value=null;first.value=last.value=email.value=phone.value=note.value=manualOwner.value=reason.value=lostNotes.value=stage.value=due.value='';kind.value='lead';purpose.value='followup';loadSequence++;noteId=taskId=quoteId=ackId=loaded=null;error.value=notice.value='';});
    watch(()=>JSON.stringify([props.items,props.identityConfirmed,props.conversation.customer,props.conversation.lead,props.conversation.deal]),()=>{quotePreview.value=null;quoteId=null;});
    function toggle(e){if(e.target.open&&loaded!==props.conversation.name)run(load);}
    const money=v=>new Intl.NumberFormat('vi-VN',{style:'currency',currency:'VND'}).format(Number(v||0));
    return {data,busy,error,notice,first,last,email,phone,manualOwner,kind,stage,reason,lostNotes,note,purpose,due,quotePreview,quote,orderStage,ack,run,load,createLead,convert,saveStage,saveNote,previewQuote,saveQuote,pdf,sendQuote,task,done,track,previewAck,sendAck,toggle,money,noteChanged:()=>noteId=null,taskChanged:()=>taskId=null};
  },
  template:`<details class="workflow-panel" @toggle="toggle"><summary>Quy trình CRM02 · Lead → Báo giá → Giao hàng → Chăm sóc</summary>
  <p v-if="error" role="alert" class="error">{{error}}</p><p v-if="notice" role="status">{{notice}}</p>
  <p v-if="conversation.platform==='Demo'">Demo cho phép xem dữ liệu và xem trước báo giá; các thao tác ghi CRM chỉ dùng hội thoại Live đã xác minh.</p>
  <button @click="run(load)" :disabled="busy">Tải trạng thái CRM02</button>
  <section v-if="data"><p>Lead: {{data.lead?.name||'Chưa liên kết'}} · {{data.lead?.status||''}} | Deal: {{data.deal?.name||'Chưa liên kết'}} · {{data.deal?.status||''}}</p>
  <p>Nhân viên Available trong Assignment Rule hiện tại: {{data.available_staff_count}}. Email: {{data.email_muted?'Đang tắt tại site':'Cho phép, cần tài khoản gửi hợp lệ'}}.</p>
  <details v-if="!conversation.lead"><summary>Tạo Lead từ thông tin khách đã cung cấp</summary><label>Tên <input v-model="first" maxlength="100"></label><label>Họ <input v-model="last" maxlength="100"></label><label>Email <input v-model="email" type="email"></label><label>Điện thoại <input v-model="phone" maxlength="30"></label><label v-if="data.can_manual_assign">Phân công thủ công (User ID, tùy chọn cho quản lý) <input v-model="manualOwner" placeholder="Để trống để chọn Available"></label><button @click="run(createLead)" :disabled="busy||!first.trim()||conversation.platform==='Demo'">Tạo Lead và phân công</button><p>Trùng email/điện thoại cần xác minh và liên kết hồ sơ có sẵn; không tự gộp khách. Để trống User ID sẽ dùng nhân viên Available trong rule hiện tại.</p></details>
  <button v-if="conversation.lead&&!conversation.deal" @click="run(convert)" :disabled="busy||!identityConfirmed||conversation.platform==='Demo'">Đánh giá đạt và chuyển Lead thành Deal</button>
  <label>Hồ sơ <select v-model="kind"><option value="lead" v-if="data.lead">Lead</option><option value="deal" v-if="data.deal">Deal</option></select></label>
  <label>Trạng thái pipeline <select v-model="stage"><option value="">Chọn trạng thái</option><option v-for="s in (kind==='lead'?data.lead_statuses:data.deal_statuses)" :key="s.name" :value="s.name">{{s.name}}</option></select></label>
  <label>Lý do không đạt / thất bại (ID) <input v-model="reason"></label><label>Ghi rõ lý do <textarea v-model="lostNotes" maxlength="4000"></textarea></label><button @click="run(saveStage)" :disabled="busy||!stage||!data[kind]||conversation.platform==='Demo'">Cập nhật pipeline</button>
  <label>Nhu cầu, loại da và nội dung tư vấn đã được khách đồng ý lưu <textarea v-model="note" @input="noteChanged" maxlength="4000"></textarea></label><button @click="run(saveNote)" :disabled="busy||!note.trim()||conversation.platform==='Demo'">Lưu lịch sử tư vấn</button>
  <h3>Báo giá từ giỏ sản phẩm</h3><button @click="run(previewQuote)" :disabled="busy||!items.length||!conversation.deal||!identityConfirmed">Xem trước báo giá</button>
  <div v-if="quotePreview" class="quote-preview"><p v-for="r in quotePreview.preview.items" :key="r.product">{{r.product_name}} × {{r.qty}} · {{money(r.line_total)}}</p><strong>Tổng báo giá: {{money(quotePreview.preview.grand_total)}}</strong><p>Báo giá chưa gồm phí giao hàng; lập đơn có bước xem trước riêng.</p><button @click="run(saveQuote)" :disabled="busy||quotePreview.demo">Lưu báo giá vào Deal</button></div>
  <label>Phiên bản báo giá <select v-model="quote"><option value="">Chọn báo giá</option><option v-for="q in data.quotes" :key="q.name" :value="q.name">{{q.name}} · {{q.creation}}</option></select></label><button @click="run(pdf)" :disabled="busy||!quote">Tải báo giá PDF</button> <button @click="run(sendQuote)" :disabled="busy||!quote||!identityConfirmed||conversation.platform==='Demo'">Gửi báo giá qua kênh</button>
  <h3>Hẹn liên hệ và chăm sóc sau bán</h3><label>Công việc <select v-model="purpose" @change="taskChanged"><option value="followup">Liên hệ lại</option><option value="aftercare">Chăm sóc sau bán</option></select></label><label>Thời hạn (giờ site) <input type="datetime-local" v-model="due" @input="taskChanged"></label><button @click="run(task)" :disabled="busy||!due||conversation.platform==='Demo'">Tạo lịch CRM Task</button>
  <ul><li v-for="t in data.tasks" :key="t.name">{{t.title}} · {{t.due_date}} · {{t.status}} <button v-if="t.app_owned&&!['Done','Canceled'].includes(t.status)" @click="run(()=>done(t))" :disabled="busy||conversation.platform==='Demo'">Hoàn tất</button></li></ul>
  <h3>Theo dõi đơn đã chọn trong hội thoại</h3><label>Trạng thái tiếp theo <select v-model="orderStage"><option v-for="s in ['Processing','Shipping','Completed','Cancelled']">{{s}}</option></select></label><button @click="run(track)" :disabled="busy||!selectedOrder||conversation.platform==='Demo'">Cập nhật đơn đã chọn</button><p>Chuyển theo thứ tự Pending → Processing → Shipping → Completed; có thể Cancelled trước hoàn tất. Thanh toán không tự đổi khi giao hàng hoặc gửi PDF.</p>
  <h3>Xác nhận tiếp nhận qua email</h3><button @click="run(previewAck)" :disabled="busy||!conversation.lead">Xem email xác nhận</button><div v-if="ack"><strong>{{ack.subject}}</strong><p>{{ack.content}}</p><p>{{ack.recipient_present?'Lead có email':'Chưa có email Lead'}} · {{ack.email_muted?'Site đang tắt gửi mail':'Chưa gửi'}}</p><button @click="run(sendAck)" :disabled="busy||ack.email_muted||!ack.recipient_present||conversation.platform==='Demo'">Đưa email xác nhận vào hàng đợi</button></div>
  </section></details>`
};
