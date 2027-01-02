import React, {useEffect, useState} from 'react';

const CONFIG = {
  "title": "Order history",
  "description": "Inspect completed purchases and restock inventory without disrupting existing orders.",
  "endpoint": "/api/orders",
  "auto": true,
  "fields": [
    [
      "limit",
      "Maximum orders",
      "number"
    ]
  ],
  "action": {
    "title": "Restock a product",
    "endpoint": "/api/products/{product_id}/restock",
    "method": "POST",
    "fields": [
      [
        "product_id",
        "Product ID",
        "number"
      ],
      [
        "quantity",
        "Units to add",
        "number"
      ]
    ],
    "body": [
      "quantity"
    ]
  }
};
const API = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://localhost:8000' : window.location.origin);

function describe(key) {
  return key.replaceAll('_',' ').replace(/\b\w/g, c => c.toUpperCase());
}
function createPath(pattern, fields, allowedQuery) {
  const path = pattern.replace(/\{(\w+)\}/g, (_, key) => {
    if (!String(fields[key] ?? '').trim()) throw new Error(`Please provide ${describe(key)}`);
    return encodeURIComponent(fields[key]);
  });
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(fields)) {
    if (allowedQuery.includes(key) && String(value ?? '').trim()) params.set(key, String(value));
  }
  return path + (params.size ? `?${params}` : '');
}
function Value({value}) {
  if (value === null) return '—';
  if (Array.isArray(value)) return value.length ? <ul className="insight-list">{value.map((item,i)=><li key={i}><Value value={item}/></li>)}</ul> : '—';
  if (typeof value === 'object') return Object.entries(value).map(([key,item],i)=><React.Fragment key={key}>{i ? ' · ' : ''}{describe(key)}: <Value value={item}/></React.Fragment>);
  return String(value);
}
function DataCard({item}) {
  const pairs = Object.entries(item).filter(([key])=>key !== 'body').slice(0, 9);
  return <article className="insight-card"><dl>
    {pairs.map(([key,value])=><React.Fragment key={key}><dt>{describe(key)}</dt><dd><Value value={value}/></dd></React.Fragment>)}
  </dl></article>;
}
function Result({data}) {
  if (data === null) return null;
  if (Array.isArray(data)) return <div className="insight-results">{data.length ? data.slice(0,30).map((item,i)=><DataCard key={item.id??i} item={item}/>) : <p className="insight-empty">No matching records yet.</p>}</div>;
  return <div className="insight-results"><DataCard item={data}/></div>;
}
function FieldSet({fields, values, update}) {
  return fields.map(([key,label,type])=><label key={key} className="insight-field">{label}
    {type==='textarea' ? <textarea rows="3" value={values[key]||''} onChange={e=>update(key,e.target.value)} /> :
     <input type={type} value={values[key]??''} onChange={e=>update(key,e.target.value)} />}
  </label>);
}
export default function ProjectExtras({request,refresh}) {
  const [filters,setFilters]=useState({});
  const [actionFields,setActionFields]=useState({});
  const [data,setData]=useState(null);
  const [result,setResult]=useState(null);
  const [status,setStatus]=useState('');
  const [loading,setLoading]=useState(false);
  const update=(setter)=>(key,value)=>setter(previous=>({...previous,[key]:value}));
  async function load(e){
    e?.preventDefault(); setLoading(true);setStatus('');
    try {
      const path=createPath(CONFIG.endpoint,filters,CONFIG.fields.map(([key])=>key));
      setData(await request(path));
    } catch(err) {setStatus(`Unable to load: ${err.message}`);} finally {setLoading(false);}
  }
  async function perform(e) {
    e.preventDefault(); setLoading(true);setStatus('');
    try {
      const action=CONFIG.action;
      const body=Object.fromEntries((action.body||[]).map(key=>[key,actionFields[key]]));
      const url=createPath(action.endpoint,actionFields,action.method==='GET'?action.fields.map(([key])=>key):[]);
      const options=action.method==='GET'?{}:{method:action.method,...(action.body.length?{body:JSON.stringify(body)}:{})};
      const response=await request(url,options);
      setResult(response || {status:'Completed'});setStatus('Operation completed.');
      await refresh();
      if (CONFIG.auto) await load();
    } catch(err) {setStatus(`Action failed: ${err.message}`);} finally {setLoading(false);}
  }
  useEffect(()=>{if(CONFIG.auto){load();}},[]);
  return <><section className="panel enhancements" id="insights" aria-label="Advanced project tools">
    <div className="panelhead"><div><span className="eyebrow">ADVANCED TOOLS / VERSION 0.3</span><h2>{CONFIG.title}</h2><p className="insight-description">{CONFIG.description}</p></div><span className="chip">Live API</span></div>
    <form className="insight-form" onSubmit={load}>
      <div className="insight-inputs"><FieldSet fields={CONFIG.fields} values={filters} update={update(setFilters)}/></div>
      <button className="secondary" type="submit" disabled={loading}>{loading?'Loading…':'View report'}</button>
      {CONFIG.export&&<a className="insight-export" href={API+CONFIG.export} download>Download CSV</a>}
    </form>
    <Result data={data}/>
    {CONFIG.action&&<div className="insight-action"><h3>{CONFIG.action.title}</h3><form onSubmit={perform} className="insight-form"><div className="insight-inputs"><FieldSet fields={CONFIG.action.fields} values={actionFields} update={update(setActionFields)}/></div><button className="secondary" disabled={loading} type="submit">{loading?'Working…':'Run action'}</button></form><Result data={result}/></div>}
    {status&&<p role="status" className="insight-status">{status}</p>}
  </section><ReviewedWorkflow request={request} refresh={refresh}/></>;
}
function ReviewedWorkflow({request,refresh}){
 const [items,setItems]=useState([]),[plan,setPlan]=useState(null),[attempted,setAttempted]=useState(false),[busy,setBusy]=useState(false),[status,setStatus]=useState('');
 async function load(){setBusy(true);setPlan(null);setItems([]);try{const list=await request('/api/items');setItems(list.filter(x=>x.stock>0&&Number.isSafeInteger(x.price_cents)).slice(0,50).map(x=>({...x,quantity:0})));setStatus('Loaded available products (up to 50).');}catch(e){setStatus(e.message)}finally{setBusy(false)}}
 function review(){const lines=items.filter(x=>x.quantity!==0);if(!lines.length||lines.some(x=>!Number.isSafeInteger(x.quantity)||x.quantity<1||x.quantity>x.stock||x.quantity>10000)){setStatus('Choose valid quantities within stock.');return;}try{setAttempted(false);setPlan({lines:lines.map(x=>({product_id:x.id,quantity:x.quantity,expected_price_cents:x.price_cents})),key:crypto.randomUUID(),total:lines.reduce((a,x)=>a+x.quantity*x.price_cents,0)});setStatus('Review the cart. No order created.');}catch(e){setStatus('Open the application on localhost to create a secure request identifier.');}}
 async function commit(){if(!plan)return;setAttempted(true);setBusy(true);try{const r=await request('/api/cart/checkout',{method:'POST',body:JSON.stringify({lines:plan.lines,idempotency_key:plan.key})});setStatus('Checkout confirmed: '+(r.total_cents/100).toFixed(2)+' · '+r.orders.length+' order lines'+(r.replayed?' · receipt recovered':''));setPlan(null);setItems([]);await refresh();}catch(e){setStatus('Checkout not confirmed: '+e.message+' Retry the exact reviewed cart if the connection was interrupted. Reload only after checking order history.');}finally{setBusy(false)}}
 return <section className="panel"><span className="eyebrow">COMMERCE / REVIEW</span><h2>Multi-product checkout</h2><p>Review prices and quantities before creating orders. No live payment is taken.</p><button disabled={busy||!!plan} onClick={load}>Load available products</button><div style={{maxHeight:440,overflow:'auto'}}>{items.map(x=><div className="result" key={x.id}><b>{x.name}</b><p>{(x.price_cents/100).toFixed(2)} · {x.stock} available</p><label>Quantity<input type="number" min="0" max={Math.min(10000,x.stock)} value={x.quantity} disabled={busy||!!plan} onChange={e=>setItems(old=>old.map(p=>p.id===x.id?{...p,quantity:e.target.value===''?0:Number(e.target.value)}:p))}/></label></div>)}</div><button disabled={busy||!!plan||!items.length} onClick={review}>Review cart</button>{plan&&<div className="insight-action"><h3>Review {plan.lines.length} product lines</h3>{plan.lines.map(x=><p key={x.product_id}>Product #{x.product_id} · {x.quantity} × {(x.expected_price_cents/100).toFixed(2)}</p>)}<h3>Total: {(plan.total/100).toFixed(2)}</h3><p>Keep this review open if the network fails; retrying uses the same request key.</p><button disabled={busy} onClick={commit}>Commit / retry exact cart</button> <button disabled={busy} onClick={()=>{if(attempted&&!window.confirm('Verify order history before discarding an attempted cart. A request may already have committed. Discard this review?'))return;setPlan(null);setAttempted(false);setItems([]);setStatus('Review discarded. Reload products before another cart.')}}>Discard review</button></div>}<p role="status">{status}</p></section>;
}
