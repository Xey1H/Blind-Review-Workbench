import { ref } from 'vue'
import {useWorkspace} from './useWorkspace'
export type Row=Record<string,any>
export type Ask=(options:any)=>Promise<string|null>
export const when=(time:string|number)=>new Date(time).toLocaleString('zh-CN')

export function useProjectAction(ask:Ask){
 const {ui}=useWorkspace()
 const loading=ref(false),error=ref(''),status=ref('')
async function run(fn:()=>Promise<void>){
 if(loading.value)return
 loading.value=true;error.value='';status.value=''
 try{await fn()}catch(e:any){error.value=e.message}finally{loading.value=false}
}
async function request(path:string,body?:Row|FormData,filename?:string){
 const options:RequestInit=body instanceof FormData?{method:'POST',body}:body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{}
 const r=await fetch('/api'+path,{...options,cache:'no-store'})
 if(!r.ok){
  const data=await r.json().catch(()=>({}))
  throw new Error(typeof data.detail==='string'?data.detail:'操作失败，请检查文件和服务状态')
 }
 if(!filename)return r.json()
 const a=document.createElement('a')
 a.href=URL.createObjectURL(await r.blob());a.download=filename;a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 status.value=ui('已生成 {filename}',{filename})
}
async function confirm(title:string,message:string,confirmLabel:string,expected?:string){
 return await ask({title,message,confirmLabel,...(expected?{expected,inputLabel:'项目名称'}:{})})!==null
}
 return {loading,error,status,run,request,confirm}
}
