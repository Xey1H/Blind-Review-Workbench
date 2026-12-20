import {ref,computed} from 'vue'

export function useDialog(){
 type DialogOptions={title:string,message:string,confirmLabel:string,inputLabel?:string,expected?:string}
 const dialog=ref<DialogOptions|null>(null),dialogText=ref('')
 let resolveDialog:((value:string|null)=>void)|undefined
 function ask(options:DialogOptions){
  if(dialog.value)return Promise.resolve(null)
  dialogText.value=''
  dialog.value=options
  return new Promise<string|null>(resolve=>resolveDialog=resolve)
 }
 function closeDialog(value:string|null=null){
  dialog.value=null
  resolveDialog?.(value)
  resolveDialog=undefined
 }
 const dialogValid=computed(()=>!dialog.value?.inputLabel||(dialog.value.expected!==undefined?dialogText.value===dialog.value.expected:!!dialogText.value.trim()))
 return {dialog,dialogText,ask,closeDialog,dialogValid}
}
