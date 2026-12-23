var b0=document.getElementById("board");
var bi=Number(b0.dataset.boardId);
var un=b0.dataset.username;
var st0=null;
var dr=null;
var es=null;
var p0=document.getElementById("presence");
var c0=document.getElementById("connection");
var f0=document.getElementById("column-form");
var i0=document.getElementById("column-title");
var qq=0;
function sc(a){
if(a){c0.innerHTML="на связи";c0.className="connection";}
else{c0.innerHTML="переподключение";c0.className="connection offline";}
}
function dp(a){
var s='<span class="presence-label">'+a.length+" онлайн</span>";
for(var i=0;i<a.length;i++){
var n=a[i];
if(n==un){
s+='<span class="presence-chip me"><span class="dot"></span>'+n+"</span>";
}else{
s+='<span class="presence-chip"><span class="dot"></span>'+n+"</span>";
}
}
p0.innerHTML=s;
}
function draw(a){
st0=a;
var s="";
for(var i=0;i<a.columns.length;i++){
var c=a.columns[i];
s+='<section class="column" data-column-id="'+c.id+'">';
s+='<header class="column-head"><h2 class="column-title">'+c.title+'</h2><span class="column-count">'+c.tasks.length+"</span></header>";
s+='<div class="tasks" data-column-id="'+c.id+'">';
for(var j=0;j<c.tasks.length;j++){
var t=c.tasks[j];
s+='<article class="task" draggable="true" data-task-id="'+t.id+'">';
s+='<div class="task-title" title="Автор: '+t.created_by+'">'+t.title+"</div>";
s+='<div class="task-meta">'+t.created_by+"</div>";
s+='<button type="button" class="task-delete" title="Удалить задачу">×</button>';
s+="</article>";
}
s+="</div>";
s+='<div class="column-foot"><form class="add-task" data-column-id="'+c.id+'"><input type="text" placeholder="Новая задача" autocomplete="off"><button type="submit" class="add-submit" title="Добавить задачу">+</button></form></div>';
s+="</section>";
}
b0.innerHTML=s;
}
function rq(m,u,d){
var o={method:m,headers:{}};
if(d!=undefined && d!=null){
o.headers["Content-Type"]="application/json";
o.body=JSON.stringify(d);
}
return fetch(u,o).then(function(r){
return r.json().then(function(j){
if(r.ok==false){
alert(j.error||"Ошибка запроса");
throw new Error("request failed");
}
return j;
});
});
}
function go(){
if(es!=null){es.close();}
sc(false);
es=new EventSource("/events?board_id="+bi);
es.addEventListener("state",function(e){
var j=JSON.parse(e.data);
draw(j);
sc(true);
});
es.addEventListener("presence",function(e){
var j=JSON.parse(e.data);
dp(j.users);
});
es.addEventListener("ping",function(e){
sc(true);
});
es.onopen=function(){
sc(true);
};
es.onerror=function(){
sc(false);
};
}
b0.addEventListener("dragstart",function(e){
var c=e.target.closest(".task");
if(!c){return;}
dr=c;
c.className="task dragging";
e.dataTransfer.effectAllowed="move";
e.dataTransfer.setData("text/plain",c.getAttribute("data-task-id"));
});
b0.addEventListener("dragover",function(e){
var l=e.target.closest(".tasks");
if(!l || dr==null){return;}
e.preventDefault();
e.dataTransfer.dropEffect="move";
var cs=l.querySelectorAll(".task:not(.dragging)");
var af=null;
var bo=-99999999;
for(var i=0;i<cs.length;i++){
var rc=cs[i].getBoundingClientRect();
var of=e.clientY-rc.top-rc.height/2;
if(of<0 && of>bo){bo=of;af=cs[i];}
}
if(af==null){l.appendChild(dr);}else{l.insertBefore(dr,af);}
});
b0.addEventListener("drop",function(e){
var l=e.target.closest(".tasks");
if(!l || dr==null){return;}
e.preventDefault();
var cs=l.querySelectorAll(".task");
var po=-1;
for(var i=0;i<cs.length;i++){if(cs[i]==dr){po=i;break;}}
var id=dr.getAttribute("data-task-id");
var cid=Number(l.getAttribute("data-column-id"));
dr.className="task";
dr=null;
if(po>=0){rq("POST","/api/tasks/"+id+"/move",{column_id:cid,position:po}).catch(function(){});}
});
b0.addEventListener("dragend",function(e){
if(dr==null){return;}
dr.className="task";
dr=null;
if(st0!=null){draw(st0);}
});
b0.addEventListener("click",function(e){
var bt=e.target.closest(".task-delete");
if(!bt){return;}
var cd=bt.closest(".task");
if(!cd){return;}
if(confirm("Удалить задачу?")==false){return;}
var id=cd.getAttribute("data-task-id");
rq("DELETE","/api/tasks/"+id).catch(function(){});
});
b0.addEventListener("dblclick",function(e){
if(e.target.closest(".task-delete")){return;}
var cd=e.target.closest(".task");
if(!cd){return;}
var tt=cd.querySelector(".task-title");
var nv=prompt("Название задачи",tt.textContent);
if(nv==null){return;}
nv=nv.replace(/^\s+|\s+$/g,"");
if(nv=="" || nv==tt.textContent){return;}
var id=cd.getAttribute("data-task-id");
rq("PATCH","/api/tasks/"+id,{title:nv}).catch(function(){});
});
b0.addEventListener("submit",function(e){
var fm=e.target.closest(".add-task");
if(!fm){return;}
e.preventDefault();
var ip=fm.querySelector("input");
var v=ip.value.replace(/^\s+|\s+$/g,"");
if(v==""){return;}
ip.value="";
var cid=fm.getAttribute("data-column-id");
rq("POST","/api/columns/"+cid+"/tasks",{title:v}).catch(function(){});
});
if(f0){
f0.addEventListener("submit",function(e){
e.preventDefault();
var v=i0.value.replace(/^\s+|\s+$/g,"");
if(v==""){return;}
i0.value="";
rq("POST","/api/boards/"+bi+"/columns",{title:v}).catch(function(){});
});
}
rq("GET","/api/boards/"+bi).then(function(j){draw(j);}).catch(function(){});
go();
