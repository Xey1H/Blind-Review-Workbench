type Obj = Record<string, any>
export function visibleMetrics(metrics:Obj[],ratings:Obj,items:Obj[]=[]){
 const visible=new Set<string>()
 return metrics.filter(metric=>{
  if(metric.case_specific&&!items.length)return false
  const rule=metric.condition
  if(rule){
   const value=ratings[rule.parent]?.value
   if(!visible.has(rule.parent)||missing(value))return false
   const equal=(Array.isArray(value)?value:[value]).map(String).includes(String(rule.value))
   if(equal!==(rule.op==='eq'))return false
  }
  visible.add(metric.id);return true
 })
}
export const missing = (v:any) => v == null || v === '' || (Array.isArray(v) && !v.length)
export function reasonRequirement(m:Obj, v:any):string {
 if(missing(v)) return ''
 if(m.reason_required) return '该指标要求填写理由'
 if(m.low_reason && ((m.scheme.kind==='level' && ['1','2'].includes(String(v))) || (['hallucination','harmfulness'].includes(m.id) && v==='yes'))) return '低分或风险项需说明理由'
 if((m.scheme.options||[]).some((o:Obj)=>(Array.isArray(v)?v:[v]).map(String).includes(String(o.value))&&o.reason_required)) return '所选选项要求填写理由'
 return ''
}
export function ratingProblem(m:Obj,r:Obj={},includeReason=true):string {
 const v=r.value,s=m.scheme
 if(missing(v)) return m.required?'请先选择当前指标的评分。':''
 if(v==='na'&&!s.allow_na || v==='unknown'&&!s.allow_unknown) return '当前指标不允许此选项。'
 if(!['na','unknown'].includes(v)) {
  if(s.kind==='numeric') {
   const n=Number(v),q=(n-s.min)/s.step
   if(!Number.isFinite(n)||n<s.min||n>s.max||Math.abs(q-Math.round(q))>1e-6) return `请输入 ${s.min}–${s.max} 范围内、步长为 ${s.step} 的评分。`
  } else if((Array.isArray(v)?v:[v]).some(x=>!(s.options||[]).some((o:Obj)=>String(o.value)===String(x)))) return '请选择有效评分。'
 }
 return includeReason&&reasonRequirement(m,v)&&!String(r.reason||'').trim()?'此评分需要填写评价理由。':''
}
export function filteredRows(tasks:Obj[],filter:string):Obj[] {
 const rows:Obj[]=[]
 tasks.forEach((task,index)=>{
  const include=filter==='all'||(filter==='flagged'?(task.revised_review||task.review)?.flag||(task.disagreement&&!task.disagreement_resolved):filter==='completed'?task.review?.status==='completed':task.review?.status!=='completed')
  if(include)rows.push({index,sample_id:task.sample_id,response_id:task.response_id})
 })
 return rows
}
export function adjacentIndex(rows:Obj[],position:number,delta:number):number {
 const i=rows.findIndex(r=>r.index===position),next=rows[i+delta]
 return i<0||!next?-1:next.index
}
