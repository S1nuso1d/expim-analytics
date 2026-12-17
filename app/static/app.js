const $=id=>document.getElementById(id);
let state={data:null,products:[]};
const rub=v=>new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB',maximumFractionDigits:0}).format((v||0)/100);
const num=v=>new Intl.NumberFormat('ru-RU').format(v||0);
async function request(url,opts){const r=await fetch(url,opts);const data=await r.json();if(!r.ok)throw new Error(data.detail||'Ошибка запроса');return data}
async function load(){
 const from=$('date-from').value,to=$('date-to').value;
 state.data=await request(`/api/analytics?date_from=${from}&date_to=${to}`);
 state.products=await request('/api/products');
 render();
}
function render(){
 const d=state.data,t=d.totals;
 $('revenue').textContent=rub(t.revenue);$('profit').textContent=rub(t.profit);
 $('margin').textContent=`${t.margin_percent.toLocaleString('ru-RU')}%`;
 const stockValue=d.stock.reduce((s,p)=>s+p.stock_value_kopecks,0),stockQty=d.stock.reduce((s,p)=>s+p.stock_qty,0);
 $('stock-value').textContent=rub(stockValue);$('stock-units').textContent=`${num(stockQty)} шт. на остатках`;
 const max=Math.max(1,...d.by_product.map(x=>x.profit));
 $('product-bars').innerHTML=d.by_product.map(p=>`<div class="bar-row"><span>${p.name}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.max(0,p.profit)/max*100}%"></div></div><span class="bar-value">${rub(p.profit)}</span></div>`).join('')||'<span class="muted">Нет продаж за период</span>';
 const labels={commission:'Комиссии',logistics:'Логистика',advertising:'Реклама'};
 $('expense-list').innerHTML=Object.entries(d.expense_breakdown).map(([k,v])=>`<div class="expense-item"><i class="expense-dot"></i><span>${labels[k]||k}</span><strong>${rub(v)}</strong></div>`).join('')||'<span>Нет расходов</span>';
 $('market-table').innerHTML=d.by_marketplace.map(m=>`<tr><td><b>${m.marketplace}</b></td><td>${rub(m.revenue)}</td><td>${rub(m.cogs)}</td><td>${rub(m.expenses)}</td><td class="positive">${rub(m.profit)}</td></tr>`).join('');
 $('sales-table').innerHTML=d.sales.slice().reverse().map(s=>saleRow(s,true)).join('');
 $('sales-table-all').innerHTML=d.sales.slice().reverse().map(s=>saleRow(s,false)).join('');
 $('products-table').innerHTML=d.stock.map(p=>{const a=d.by_product.find(x=>x.product_id===p.product_id);return `<tr><td><b>${p.name}</b></td><td>${p.sku}</td><td>${num(p.sold_qty)} шт.</td><td>${num(p.stock_qty)} шт.</td><td class="money">${rub(p.stock_value_kopecks)}</td><td class="positive">${rub(a?.profit||0)}</td></tr>`}).join('');
}
function saleRow(s,short){return `<tr><td>${s.date}</td><td>${s.marketplace}</td><td><b>${s.product}</b></td><td>${s.quantity}</td><td class="money">${rub(s.revenue)}</td>${short?'':`<td>${rub(s.cogs)}</td>`}<td class="positive">${rub(s.profit)}</td><td><button class="link-btn" onclick="showDetails(${s.id})">Детали ↗</button></td></tr>`}
async function showDetails(id){const d=await request(`/api/sales/${id}/details`);$('detail-content').innerHTML=`<div class="detail-line"><span>Товар / площадка</span><b>${d.product} · ${d.marketplace}</b></div><div class="detail-line"><span>Дата и количество</span><b>${d.date} · ${d.quantity} шт.</b></div><div class="detail-line"><span>Выручка</span><b>${rub(d.revenue)}</b></div><div class="detail-title">Списание FIFO</div>${d.fifo.map(x=>`<div class="detail-line"><span>Партия #${x.purchase_id}: ${x.quantity} × ${rub(x.unit_cost)}</span><b>${rub(x.total)}</b></div>`).join('')}<div class="detail-title">Расходы</div>${d.expenses.map(x=>`<div class="detail-line"><span>${({commission:'Комиссия',logistics:'Логистика',advertising:'Реклама'})[x.type]||x.type}</span><b>${rub(x.amount)}</b></div>`).join('')}`;$('detail-modal').classList.remove('hidden')}
function openModal(type){
 const purchase=type==='purchase';$('modal-title').textContent=purchase?'Новое поступление':'Новая продажа';
 $('modal-subtitle').textContent='После сохранения FIFO и аналитика пересчитаются автоматически';
 const products=state.products.map(p=>`<option value="${p.id}">${p.name}</option>`).join('');
 $('form-fields').innerHTML=`<div class="form-grid"><div class="field"><label>Товар</label><select name="product_id" required>${products}</select></div><div class="field"><label>Дата</label><input name="${purchase?'purchase_date':'sale_date'}" type="date" value="2026-12-08" required></div><div class="field"><label>Количество, шт.</label><input name="quantity" type="number" min="1" value="1" required></div><div class="field"><label>${purchase?'Цена закупки':'Цена продажи'} за единицу, ₽</label><input name="${purchase?'unit_cost_rub':'unit_price_rub'}" type="number" min="0.01" step="0.01" value="${purchase?'900':'1500'}" required></div>${purchase?'<div class="field"><label>Номер документа</label><input name="document_number" value="MANUAL"></div>':`<div class="field"><label>Маркетплейс</label><select name="marketplace"><option>Ozon</option><option>WB</option></select></div><div class="field"><label>Комиссия, ₽</label><input name="commission_rub" type="number" min="0" step=".01" value="0"></div><div class="field"><label>Логистика, ₽</label><input name="logistics_rub" type="number" min="0" step=".01" value="0"></div><div class="field"><label>Реклама, ₽</label><input name="advertising_rub" type="number" min="0" step=".01" value="0"></div><div class="field"><label>Внешний ID (необязательно)</label><input name="external_id"></div>`}</div>`;
 $('form-error').textContent='';$('operation-form').dataset.type=type;$('modal').classList.remove('hidden');
}
async function submitForm(e){e.preventDefault();const form=e.currentTarget,type=form.dataset.type;const data=Object.fromEntries(new FormData(form).entries());data.product_id=Number(data.product_id);data.quantity=Number(data.quantity);for(const k of ['unit_cost_rub','unit_price_rub','commission_rub','logistics_rub','advertising_rub'])if(data[k]!==undefined)data[k]=Number(data[k]);try{await request(type==='purchase'?'/api/purchases':'/api/sales',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});$('modal').classList.add('hidden');await load()}catch(err){$('form-error').textContent=err.message}}
document.querySelectorAll('.nav').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.nav').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.querySelectorAll('[id$="-view"]').forEach(x=>x.classList.add('hidden'));$(`${b.dataset.view}-view`).classList.remove('hidden');$('page-title').textContent=({overview:'Обзор бизнеса',sales:'Продажи',purchases:'Поступления',products:'Товары и остатки'})[b.dataset.view]}));
$('apply-filter').onclick=()=>load().catch(e=>alert(e.message));$('open-sale').onclick=()=>openModal('sale');$('open-purchase').onclick=()=>openModal('purchase');
$('close-modal').onclick=$('cancel-modal').onclick=()=>$('modal').classList.add('hidden');$('close-detail').onclick=()=>$('detail-modal').classList.add('hidden');$('operation-form').onsubmit=submitForm;
load().catch(e=>alert(e.message));
