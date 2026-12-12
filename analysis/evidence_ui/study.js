"use strict";
const pick = document.querySelector("select");
const form = document.querySelector("form");
const checks = [...form.querySelectorAll("input")];
const claims = document.querySelector("#claims");
const params = new URLSearchParams(location.search);
const byField = params.get("view") !== "layer";
const institutions = {
  "read-coop-sce": "READ-COOP SCE",
  "wienbibliothek-im-rathaus": "Wienbibliothek im Rathaus",
  "kunstsammlungen-der-akademie-der-bildenden-kuenste-wien": "Kunstsammlungen der Akademie der bildenden Künste Wien",
  "internationale-gustav-mahler-gesellschaft": "Internationale Gustav Mahler Gesellschaft"
};
function tag(name, text) {
  const element = document.createElement(name);
  if (text) element.textContent = text;
  return element;
}
function link(text, url) {
  if (!/^https?:\/\//i.test(url)) return tag("span", text);
  const a = tag("a", text);
  a.href = url;
  return a;
}
const paths = {
  source:"M5 3h10l4 4v14H5z M9 11h6M9 15h6",
  roles:"M4 7h16M4 17h16M8 4v6M16 14v6",
  links:"M10 14l4-4M7 11l-2 2a4 4 0 005.7 5.7l2-2M17 13l2-2a4 4 0 00-5.7-5.7l-2 2",

  arrow:"M6 18 18 6M6 6h12v12",more:"M9 5l7 7-7 7",
  download:"M12 3v12M7 10l5 5 5-5M4 17v4h16v-4"
};
function icon(name) {
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 24 24");
  svg.setAttribute("aria-hidden","true");
  const path=document.createElementNS(svg.namespaceURI,"path");
  for (const [k,v] of Object.entries({d:paths[name],fill:"none",stroke:"currentColor","stroke-width":1.8,"stroke-linecap":"round","stroke-linejoin":"round"})) path.setAttribute(k,v);
  svg.append(path);
  return svg;
}
checks.forEach((c,i)=>c.parentElement.prepend(icon(["source","roles","links"][i])));
form.querySelector("button").textContent="Reset layers";
function external(text,url){
  const a=link(text,url);
  if(a.tagName==="A") a.append(icon("arrow"));
  return a;
}
function entries(item){
  const time=item.time;
  const rows=[{field:time.sourceField,type:"Year",value:String(time.start),role:"Created",
    rule:time.producer,reason:"The project assigns creation. The rule reads the year."}];
  if(item.fields.temporal) rows.push({field:"temporal",type:"Period",value:item.fields.temporal.join(" / ")});
  for(const p of item.places){
    const role={creation:"Made in",depicted:"Depicts",publication:"Publication",unknown:"Unspecified"}[p.role];
    const reason=p.role==="publication"?"The provider rule assigns publication. The field only names a place.":
      p.role==="unknown"?"The field leaves the role open.":"The catalogue wording specifies this role.";
    rows.push({field:p.field,type:"Place",value:item.title.includes("möglicherweise "+p.label) ? p.label+" ?" : p.label,role,reason,rule:p.rule,place:p});
  }
  return rows;
}
function row(item,r,cat,role,links,data){
  const el=tag("details");
  el.dataset.field=r.field;
  const summary=tag("summary");
  const p=r.place;
  const value=tag("b",r.value);
  const mark=tag("span");
  mark.className="tag";
  if(links && p){
    mark.textContent=p.uri?(p.uri.includes("geonames")?"Disputed GeoNames ID":"Disputed GND ID"):"No linked ID";
  }
  const label=role && r.role && r.role!=="Unspecified" ? r.role : r.type;
  if(cat && role && r.role) {
    value.className="sourced";
    value.title=item.fields[r.field].join(" / ");
    value.prepend(icon("source"));
  }
  summary.append(tag("span",label),value,mark,icon("more"));
  const body=tag("div");
  const original=tag("p",item.fields[r.field].join(" / "));
  body.append(tag("strong","Catalogue / "+r.field),original);
  if(p && r.value!==p.label) body.append(tag("p","The title qualifies this identification as possible."));
  if(role && r.role) body.append(tag("p",r.reason));
  if(links && p){
    if(p.uri){
      body.append(tag("p",p.inField?"This field contains the identifier.":"The shared place entry supplies the link. It is absent from this field."),
        tag("p","CRASH marks this match as disputed. The export gives no reason."),
        external((p.uri.includes("geonames")?"GeoNames ":"GND ")+p.uri.split("/").filter(Boolean).pop(),p.uri));
    }else body.append(tag("p","No authority identifier in this export."));
  }
  if(role && r.role) el.dataset.rule=r.rule;
  if(links && p && p.uri){
    for(const [key,other] of Object.entries(data)){
      if(item.id===other.id || !other.places.some(x=>x.node===p.node && x.uri===p.uri)) continue;
      const next = new URL(location.href);
      next.searchParams.set("record",key);
      const otherName = [...pick.options].find(x=>x.value===key).textContent;
      body.append(link("Same place entry: "+otherName,next.href));
    }
  }
  el.append(summary,body);
  return el;
}
function render(data) {
  const item=data[pick.value];
  document.querySelector("h1").textContent=item.title;
  document.querySelector("#source").replaceChildren(external(institutions[item.collection],item.record));
  const file=tag("a","JSON");
  file.href="data:application/json;charset=utf-8,"+encodeURIComponent(JSON.stringify(item,null,2));
  file.download=item.id+".json";
  file.prepend(icon("download"));
  document.querySelector("footer").replaceChildren(external("Kulturpool",item.portal),external(item.rights.includes("/zero/")?"Metadata CC0":"Metadata rights",item.rights),file);
  params.set("record",pick.value);
  params.set("layers",checks.filter(c=>c.checked).map(c=>c.value).join(","));
  history.replaceState(null,"","?"+params);
  claims.replaceChildren();
  const [cat,role,links]=checks.map(c=>c.checked);
  const all=entries(item);
  if(byField){
    for(const r of all) if(cat || (role && r.role) || (links && r.place))
      claims.append(row(item,r,cat,role,links,data));
  }else{
    checks.forEach((c,i)=>{
      if(!c.checked) return;
      const section=tag("section");
      section.append(tag("strong",["Catalogue","Roles","Links"][i]));
      for(const r of all) if(!i || (i===1?r.role:r.place))
        section.append(row(item,r,i===0,i===1,i===2,data));
      claims.append(section);
    });
  }
  if(!claims.children.length) claims.append(tag("p","Select a layer to show the record."));
}
async function start() {
  const response = await fetch("cases.json");
  if (!response.ok) throw Error(response.status);
  const data = await response.json();
  if (Object.hasOwn(data,params.get("record"))) pick.value=params.get("record");
  if (params.has("layers")) {
    for (const c of checks) c.checked=params.get("layers").split(",").includes(c.value);
  }
  pick.onchange=form.onchange=()=>render(data);
  form.onreset=()=>queueMicrotask(()=>render(data));
  render(data);
}
start().catch(()=>{
  document.querySelector("h1").textContent="Records unavailable";
  claims.textContent="Reload this page to try again.";
  form.hidden=pick.disabled=true;
});
