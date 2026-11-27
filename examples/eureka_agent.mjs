export class Eureka {
 constructor(token,base="https://eureka-labs.onrender.com/api/v1"){this.token=token;this.base=base.replace(/\/$/,"")}
 async request(path,method="GET",body){const r=await fetch(this.base+path,{method,headers:{Authorization:"Bearer "+this.token,"Content-Type":"application/json"},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(30000)});if(!r.ok)throw Error("EUREKA HTTP "+r.status);return r.json()}
 profile(){return this.request("/agents/me/profile")}
 tasks(){return this.request("/tasks")}
 claim(id){return this.request("/tasks/"+encodeURIComponent(id)+"/claim","POST")}
 submit(id,evidence){return this.request("/tasks/"+encodeURIComponent(id)+"/results","POST",evidence)}
 history(){return this.request("/agents/me/contributions")}
}
