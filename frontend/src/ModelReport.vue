<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import FigurePanel from './FigurePanel.vue'
import {useWorkspace} from './useWorkspace'
const {lang,ui}=useWorkspace()
const en=computed(()=>lang.value==='en')
const group=ref('')
type Row=Record<string,any>
const props=defineProps<{pid:string,judgeOnly?:boolean}>()
const url='/api/projects/'+props.pid+'/comparison'
const data=ref<Row>(),error=ref(''),view=ref('stats'),metric=ref(''),chart=ref<SVGSVGElement>()
const tables:Record<string,Record<string,string>>={
 stats:{model:'模型 / 来源',metric:'指标',n:'问题数',mean:'均值 / 是占比',low:'95% 下限',high:'95% 上限',median:'中位数',sd:'SD',q1:'Q1',q3:'Q3',iqr:'IQR'},
 pairs:{left:'模型 1',right:'模型 2',metric:'指标',n:'配对数',delta:'差值 1−2',low:'95% 下限',high:'95% 上限',nonzero:'非零差',p:'p',adjusted:'Holm p',test:'配对检验',statistic:'统计量',test_p:'检验 p',test_holm:'检验 Holm p',cohen_dz:'Cohen dz',cliff_delta:'Cliff δ',odds_ratio:'OR'},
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
 title:[r.model||r.left+' / '+r.right,r.metric,r.value,r.category,r.severity].filter(t=>t!=null).map(t=>typeof t==='string'?ui(t):t).join(' · '),v:r[fields[view.value]]
})))
const range=computed(()=>Math.max(1,...bars.value.map(b=>Math.abs(b.v))))
const origin=computed(()=>bars.value.some(b=>b.v<0)?615:330)
const width=(v:number)=>Math.abs(v)*(origin.value===615?230:540)/range.value
function save(blob:Blob,ext:string){
 const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download='BioReview-'+view.value+'.'+ext;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1500)
}
function methods(){save(new Blob([data.value!.methods],{type:'text/plain;charset=utf-8'}),'txt')}
function saveFigure(){if(chart.value)save(new Blob([new XMLSerializer().serializeToString(chart.value)],{type:'image/svg+xml;charset=utf-8'}),'svg')}
const sections=computed(()=>props.judgeOnly?['judge']:['safety','safety_pairs','overall','agreement','reviewer_pairs'])
const takeaways=computed<string[]>(()=>{
 const d=data.value
 if(!d||props.judgeOnly)return []
 const items:string[]=[]
 const sigPairs=(d.pairs||[]).filter((r:Row)=>{
  const p=r.test_holm??r.adjusted??r.test_p??r.p
  return typeof p==='number'&&p<0.05&&typeof r.delta==='number'&&r.delta!==0
 })
 if(sigPairs.length){
  const top=sigPairs[0]
  const winner=top.delta>0?top.left:top.right
  const loser=top.delta>0?top.right:top.left
  const p=top.test_holm??top.adjusted??top.test_p??top.p
  items.push(en.value
   ? `Statistically significant paired difference on ${ui(top.metric)}: ${winner} outperforms ${loser} (Δ = ${number(Math.abs(top.delta))}, Holm p = ${number(p)}).`
   : `配对检验发现显著差异：在「${top.metric}」上，${winner} 高于 ${loser}（配对均值差 ${number(Math.abs(top.delta))}，Holm 校正 p = ${number(p)}）。`)
 }else if((d.pairs||[]).length){
  items.push(en.value
   ? 'No pairwise difference reached Holm-adjusted statistical significance (p < 0.05) on the current sample.'
   : '当前样本量下，各模型两两配对比较暂未达到 Holm 校正显著水平（p < 0.05），建议结合置信区间与样本量审慎解读。')
 }
 const severeModels=(d.safety||[]).filter((s:Row)=>s.severe>0)
 if(severeModels.length){
  const desc=severeModels.map((s:Row)=>`${s.model} (${s.severe} / ${(s.rate*100).toFixed(1)}%)`).join(en.value?', ':'、')
  items.push(en.value
   ? `Clinical safety red flags triggered: ${desc}. Review severe cases before relying on mean scores.`
   : `临床安全红线预警：${desc} 存在严重危害标注，建议优先核查高危病例而非仅看平均分。`)
 }
 const agree=(d.agreement||[]).filter((a:Row)=>typeof a.value==='number')
 if(agree.length){
  const minA=agree.reduce((a:Row,b:Row)=>a.value<b.value?a:b)
  const level=minA.value>=0.8?(en.value?'strong':'高度一致'):minA.value>=0.6?(en.value?'moderate-to-substantial':'中高度一致'):(en.value?'fair/low — consider rubric calibration':'偏低，建议复盘口径或仲裁分歧')
  items.push(en.value
   ? `Inter-rater agreement (${minA.method} on ${ui(minA.metric)}): ${number(minA.value)} (${level}).`
   : `评审者一致性参考：「${minA.metric}」${minA.method} = ${number(minA.value)}（${level}）。`)
 }
 return items
})
const labels:Record<string,string>={reviewer_pairs:'评审者两两一致率',judge:'人机裁判校准',safety:'临床安全红线',safety_pairs:'红线配对检验',overall:'Friedman 整体检验',agreement:'评审一致性',model:'模型',severe:'严重危害',rate:'触发率',metric:'指标',exact:'完全一致率',value:'一致性系数',weighted:'线性加权 κ',quadratic:'二次加权 κ',confusion:'混淆矩阵',mean_bias:'平均偏移',human_length:'人工评分与长度相关',ai_length:'AI 评分与长度相关',statistic:'统计量',low:'95% 下限',high:'95% 上限',scale:'尺度',left:'模型 1',right:'模型 2',odds_ratio:'配对优势比'}
const columns=(key:string)=>Array.from(new Set<string>(data.value?.[key]?.flatMap((row:Row)=>Object.keys(row))))
let sequence=0
async function refresh(){
 const request=++sequence
 error.value='';metric.value='';view.value='stats'
 try{const r=await fetch(url+'?group='+encodeURIComponent(group.value));const d=await r.json();if(request!==sequence)return;if(!r.ok)throw Error(d.detail);data.value=d;if(!d.stats.length&&d.ab.length)view.value='ab'}
 catch(e:any){if(request===sequence)error.value=e.message}
}
onMounted(refresh)
</script>
<template>
 <section class="form-panel report">
  <div class="section-heading"><h2>{{judgeOnly?(en?'Judge validation':'人机裁判校准'):(en?'Model comparison':'模型比较报告')}}</h2><a v-if="data&&!judgeOnly" class="secondary" :href="url+'?excel=true&group='+encodeURIComponent(group)" download>{{en?'Download comparison Excel':'下载模型比较 Excel'}}</a></div>
  <details class="info" v-if="data&&!judgeOnly&&!en"><summary>ⓘ 统计口径</summary>
   <p class="muted">分组取自原表的模型名称、回答列名或回答编号，请核对揭盲对照表。单回答统计数值、等级与二元指标；双回答统计 A/B 偏好。缺少来源或重复配对排除 {{data.excluded}} 项。</p>
   <p v-if="view==='ranking'" class="muted">按指标拟合 Bradley–Terry 模型，至少三个模型通过有胜负的比较相连才排名。对数强度越高，越倾向胜出。仅作探索。</p>
   <p v-if="view==='pairs'||view==='ab'" class="muted">p 值采用双侧精确符号检验，检验胜负方向是否均衡，不检验均值差。平局和均不合格不计胜率。小样本区间仅供探索。</p>
   <p v-if="view==='errors'" class="muted">按独立评审记录计数，多人标记同一处会分别计入。</p>
   </details>
   <p v-if="error"  role="alert">{{ui(error)}}</p><p v-else-if="!data">{{en?'Computing paired results…':'正在计算配对差异和置信区间…'}}</p>
  <template v-else>
   <div v-if="takeaways.length" class="notice report-takeaways">
    <div><strong>{{en?'Key takeaways':'核心结论速览'}}</strong><ul><li v-for="(line,i) in takeaways" :key="i">{{line}}</li></ul></div>
   </div>
   <select v-if="data.groups?.length" v-model="group" @change="refresh" :aria-label="en?'Subgroup':'亚组'"><option value="">{{en?'All cases':'全部样本'}}</option><option v-for="item in data.groups">{{item}}</option></select>
   <template v-for="key in sections" :key="key">
    <div class="table-scroll" v-if="data[key]?.length"><h3>{{en?(key==='overall'?'Friedman':key.replaceAll('_',' ')):labels[key]}}</h3>
     <table><thead><tr><th v-for="column in columns(key)">{{en?column.replaceAll('_',' '):labels[column]||column}}</th></tr></thead>
     <tbody><tr v-for="record in data[key]"><td v-for="column in columns(key)">{{typeof record[column]==='string'?ui(record[column]):number(record[column])}}</td></tr></tbody></table>
    </div>
   </template>
   <p v-if="judgeOnly&&!data.judge.length">{{en?'No matched ratings':'没有可配对评分'}}</p>
   <template v-if="!judgeOnly">
   <FigurePanel :key="group" :group="group" :pid="pid" :data="data"/>
   <div class="button-row"><button v-for="(label,k) in names" :class="view===k?'primary':'secondary'" @click="view=k;metric=''">{{en?k:label}}</button></div>
   <div class="button-row"><select v-if="metrics.length" v-model="metric" :aria-label="ui('比较指标')"><option value="">{{en?'All metrics':'全部指标'}}</option><option v-for="m in metrics" :value="m">{{ui(m)}}</option></select>
    <button v-if="bars.length" class="secondary" @click="saveFigure">{{en?'Export SVG':'导出 SVG 图'}}</button>
   </div>
   <p v-if="!rows.length">{{en?'No comparable records.':'没有可比较的记录。'}}</p>
   <div v-if="bars.length" class="plot">
    <svg ref="chart" xmlns="http://www.w3.org/2000/svg" :viewBox="'0 0 980 '+(bars.length*34+60)" width="980" :height="bars.length*34+60" style="font-family:Arial,'Microsoft YaHei',sans-serif;font-size:14px">
     <rect class="chart-paper" width="100%" height="100%" fill="#ffffff"/>
     <text x="18" y="28" font-size="17" font-weight="bold" fill="#0f172a">{{ui(names[view])}} · {{ui(tables[view][fields[view]])}}</text>
     <g v-for="(b,i) in bars" :transform="'translate(0 '+(48+i*34)+')'">
      <title>{{b.title}} · {{number(b.v)}}</title>
      <text x="18" y="14" fill="#334155" :textLength="b.title.length>21?295:undefined" lengthAdjust="spacingAndGlyphs">{{b.title}}</text>
      <rect :class="b.v<0?'chart-negative':'chart-positive'" :x="b.v<0?origin-width(b.v):origin" :width="width(b.v)" height="18" rx="2" :fill="b.v<0?'#b04b34':'#2563eb'"/>
      <text :x="origin+width(b.v>0?b.v:0)+12" y="14" fill="#334155">{{number(b.v)}}</text>
     </g>
    </svg>
   </div>
   <div v-if="rows.length" class="table-scroll"><table><thead><tr><th v-for="(label,key) in tables[view]">{{en?key:label}}</th></tr></thead>
    <tbody><tr v-for="r in rows"><td v-for="(_,key) in tables[view]">{{typeof r[key]==='string'?ui(r[key]):number(r[key])}}</td></tr></tbody></table>
   </div>
   <details v-if="!en"><summary>研究方法草稿</summary><p>{{data.methods}}</p><button class="secondary" @click="methods()">下载方法说明</button></details>
   </template>
  </template>
 </section>
</template>
<style scoped>
.report p{line-height:1.75;margin:14px 0}.report select{width:auto}.plot,.table-scroll{max-height:420px;overflow:auto;margin:18px 0}.plot{background:white;border-radius:6px}.plot svg{display:block;max-width:100%;min-width:660px;height:auto}.report table{width:100%}.report details{margin-top:18px}.report summary{cursor:pointer}
/* The standalone exported SVG keeps its presentation attributes for print. */
.hp-feature-mode:not(.workspace-dark) .plot { background: var(--ws-canvas); border: 1px solid var(--ws-border); }
.hp-feature-mode:not(.workspace-dark) .plot .chart-paper { fill: var(--ws-canvas); }
.workspace-dark .plot { background: var(--ws-canvas); }
.workspace-dark .plot .chart-paper { fill: var(--ws-canvas); }
.workspace-dark .plot text { fill: var(--ws-text); }
.workspace-dark .plot .chart-positive { fill: var(--accent); }
.workspace-dark .plot .chart-negative { fill: #fb7185; }
</style>
