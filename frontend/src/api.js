let csrf='';
export async function api(path, options={}) {
 const headers={...(options.body instanceof FormData?{}:{'Content-Type':'application/json'}),'X-CSRF-Token':csrf,...options.headers};
 const response=await fetch('/api'+path,{...options,headers,credentials:'same-origin'});
 const data=await response.json();
 if(data.csrf) csrf=data.csrf;
 if(!response.ok) throw new Error(data.error||'Request failed. Please try again.');
 return data;
}
export const post=(path,data={})=>api(path,{method:'POST',body:JSON.stringify(data)});
export const put=(path,data)=>api(path,{method:'PUT',body:JSON.stringify(data)});
