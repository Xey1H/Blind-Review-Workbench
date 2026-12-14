<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
type Row=Record<string,any>
const props=defineProps<{pid:string}>()
const url='/api/projects/'+props.pid+'/comparison'
const data=ref<Row>(),error=ref(''),view=ref('stats'),metric=ref(''),chart=ref<SVGSVGElement>()
const tables:Record<string,Record<string,string>>={
 stats:{model:'模型 / 来源',metric:'指标',n:'问题数',mean:'均值 / 是占比',low:'95% 下限',high:'95% 上限'},
 pairs:{left:'模型 1',right:'模型 2',metric:'指标',n:'配对数',delta:'差值 1−2',low:'95% 下限',high:'95% 上限',nonzero:'非零差',p:'p',adjusted:'Holm p'},
 ab:{left:'模型 1',right:'模型 2',metric:'指标',wins:'胜',losses:'负',ties:'平',neither:'均不合格',rate:'模型 1 胜率',low:'95% 下限',high:'95% 上限',p:'p',adjusted:'Holm p'},
 ranking:{metric:'指标',rank:'名次',model:'模型',ability:'相对对数强度'},
 distribution:{model:'模型',metric:'指标',value:'分值',n:'问题数'},
 errors:{model:'模型',category:'错误类型',severity:'严重度',count:'标注数'}
}
const names:Record<string,string>={stats:'模型汇总',pairs:'配对比较',ab:'A/B 胜率',ranking:'综合排名',distribution:'评分分布',errors:'错误标注'}
const fields:Record<string,string>={stats:'mean',pairs:'delta',ab:'rate',ranking:'ability',distribution:'n',errors:'count'}
const metrics=computed(()=>Array.from(new Set<string>((data.value?.[view.value]||[]).map((r:Row)=>r.metric).filter(Boolean))))
const rows=computed<Row[]>(()=>data.value?.[view.value].filter((r:Row)=>!metric.value||r.metric===metric.value)||[])
const number=(n:any)=>n==null?'—':typeof n!=='number'?n:n!==0&&Math.abs(n)<0.0001?n.toExponential(2):Number(n.toFixed(4))
const bars=computed(()=>rows.value.filter(r=>r[fields[view.value]]!=null).map(r=>({
 title:[r.model||r.left+' / '+r.right,r.metric,r.value,r.category,r.severity].filter(t=>t!=null).join(' · '),v:r[fields[view.value]]
})))
const range=computed(()=>Math.max(1,...bars.value.map(b=>Math.abs(b.v))))
const origin=computed(()=>bars.value.some(b=>b.v<0)?615:330)
const width=(v:number)=>Math.abs(v)*(origin.value===615?230:540)/range.value
function save(blob:Blob,ext:string){
 const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='BioReview-'+view.value+'.'+ext;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1500)
}
function methods(){save(new Blob([data.value!.methods],{type:'text/plain;charset=utf-8'}),'txt')}
function saveFigure(){if(chart.value)save(new Blob([new XMLSerializer().serializeToString(chart.value)],{type:'image/svg+xml;charset=utf-8'}),'svg')}
onMounted(async()=>{
 try{const r=await fetch(url);const d=await r.json();if(!r.ok)throw Error(d.detail);data.value=d;if(!d.stats.length&&d.ab.length)view.value='ab'}
 catch(e:any){error.value=e.message}
})
</script>
<template>
 <section class="form-panel report">
  <div class="section-heading"><h2>模型比较报告</h2><a v-if="data" class="secondary" :href="url+'?excel=true'" download>下载模型比较 Excel</a></div>
  <details class="info" v-if="data"><summary>ⓘ 统计口径</summary>
   <p class="muted">分组取自原表的模型名称、回答列名或回答编号，请核对揭盲对照表。单回答统计数值、等级与二元指标；双回答统计 A/B 偏好。缺少来源或重复配对排除 {{data.excluded}} 项。</p>
   <p v-if="view==='ranking'" class="muted">按指标拟合 Bradley–Terry 模型，至少三个模型通过有胜负的比较相连才排名。对数强度越高，越倾向胜出。仅作探索。</p>
   <p v-if="view==='pairs'||view==='ab'" class="muted">p 值采用双侧精确符号检验，检验胜负方向是否均衡，不检验均值差。平局和均不合格不计胜率。小样本区间仅供探索。</p>
   <p v-if="view==='errors'" class="muted">按独立评审记录计数，多人标记同一处会分别计入。</p>
   </details>
   <p v-if="error"  role="alert">{{error}}</p><p v-else-if="!data">正在计算配对差异和置信区间…</p>
  <template v-else>
   <div class="button-row"><button v-for="(label,k) in names" :class="view===k?'primary':'secondary'" @click="view=k;metric=''">{{label}}</button></div>
   <div class="button-row"><select v-if="metrics.length" v-model="metric" aria-label="比较指标"><option value="">全部指标</option><option v-for="m in metrics">{{m}}</option></select>
    <button v-if="bars.length" class="secondary" @click="saveFigure">导出 SVG 图</button>
   </div>
   <p v-if="!rows.length">没有可比较的记录。</p>
   <div v-if="bars.length" class="plot">
    <svg ref="chart" xmlns="http://www.w3.org/2000/svg" :viewBox="'0 0 980 '+(bars.length*34+60)" width="980" :height="bars.length*34+60" style="font-family:Arial,'Microsoft YaHei',sans-serif;font-size:14px">
     <rect class="chart-paper" width="100%" height="100%" fill="#ffffff"/>
     <text x="18" y="28" font-size="17" font-weight="bold" fill="#0f172a">{{names[view]}} · {{tables[view][fields[view]]}}</text>
     <g v-for="(b,i) in bars" :transform="'translate(0 '+(48+i*34)+')'">
      <title>{{b.title}} · {{number(b.v)}}</title>
      <text x="18" y="14" fill="#334155" :textLength="b.title.length>21?295:undefined" lengthAdjust="spacingAndGlyphs">{{b.title}}</text>
      <rect :class="b.v<0?'chart-negative':'chart-positive'" :x="b.v<0?origin-width(b.v):origin" :width="width(b.v)" height="18" rx="2" :fill="b.v<0?'#b04b34':'#2563eb'"/>
      <text :x="origin+width(b.v>0?b.v:0)+12" y="14" fill="#334155">{{number(b.v)}}</text>
     </g>
    </svg>
   </div>
   <div v-if="rows.length" class="table-scroll"><table><thead><tr><th v-for="label in tables[view]">{{label}}</th></tr></thead>
    <tbody><tr v-for="r in rows"><td v-for="(_,key) in tables[view]">{{number(r[key])}}</td></tr></tbody></table>
   </div>
   <details><summary>研究方法草稿</summary><p>{{data.methods}}</p><button class="secondary" @click="methods()">下载方法说明</button></details>
  </template>
 </section>
</template>
<style scoped>
.report p{line-height:1.75;margin:14px 0}.report select{width:auto}.plot,.table-scroll{max-height:420px;overflow:auto;margin:18px 0}.plot{background:white;border-radius:6px}.plot svg{display:block;max-width:100%;min-width:660px;height:auto}.report table{width:100%}.report details{margin-top:18px}.report summary{cursor:pointer}
/* Keep the standalone SVG's white background for print. */
.workspace-dark .plot { background: var(--ws-canvas); }
.workspace-dark .plot .chart-paper { fill: var(--ws-canvas); }
.workspace-dark .plot text { fill: var(--ws-text); }
.workspace-dark .plot .chart-positive { fill: var(--accent); }
.workspace-dark .plot .chart-negative { fill: #fb7185; }
</style>
