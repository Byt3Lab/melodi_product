const p=[{code:"fr",label:"Fran\xE7ais"},{code:"en",label:"English"},{code:"es",label:"Espa\xF1ol"},{code:"de",label:"Deutsch"},{code:"pt",label:"Portugu\xEAs"},{code:"ar",label:"\u0627\u0644\u0639\u0631\u0628\u064A\u0629"},{code:"zh",label:"\u4E2D\u6587"},{code:"it",label:"Italiano"},{code:"nl",label:"Nederlands"},{code:"ja",label:"\u65E5\u672C\u8A9E"}],f=[{value:"banner",label:"Banni\xE8re"},{value:"thumbnail",label:"Miniature"},{value:"gallery",label:"Galerie"},{value:"icon",label:"Ic\xF4ne"},{value:"video",label:"Vid\xE9o"},{value:"document",label:"Document"}];function g(t,i,l){const e=document.getElementById(t),s=document.getElementById(i);if(!e||!s)return;let a=[];if(l&&typeof l=="object")for(const[o,n]of Object.entries(l))typeof n=="object"&&a.push({lang:o,name:n.name||"",description:n.description||""});function d(){e.innerHTML="",a.length===0&&(e.innerHTML=`
        <div class="text-center py-3 text-muted small border rounded" style="background:#fafafa;">
          <img src="/static_base_icons?name=translate&fill=%23bbb" alt="" style="width:24px;height:24px;" class="d-block mx-auto mb-1 opacity-75">
          Aucune traduction ajout\xE9e
        </div>`),a.forEach(function(o,n){const r=document.createElement("div");r.className="border rounded p-3 mb-2 position-relative",r.style.background="#fafbfc",r.style.animation="mp-fadeIn 0.25s ease forwards",r.innerHTML=`
        <button type="button" class="btn btn-sm position-absolute top-0 end-0 mt-1 me-1 p-0 border-0" 
                onclick="removeTranslation('${t}', '${i}', ${n})" 
                title="Supprimer cette traduction" style="line-height:1;">
          <img src="/static_base_icons?name=close&fill=%23dc2626" alt="" style="width:16px;height:16px;">
        </button>
        <div class="row g-2">
          <div class="col-md-3">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Langue</label>
            <select class="form-select form-select-sm" onchange="updateTranslation('${t}', '${i}', ${n}, 'lang', this.value)">
              ${p.map(c=>`<option value="${c.code}" ${c.code===o.lang?"selected":""}>${c.label} (${c.code})</option>`).join("")}
            </select>
          </div>
          <div class="col-md-4">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Nom traduit</label>
            <input type="text" class="form-control form-control-sm" value="${m(o.name)}" placeholder="Nom dans cette langue"
                   onchange="updateTranslation('${t}', '${i}', ${n}, 'name', this.value)">
          </div>
          <div class="col-md-5">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Description</label>
            <input type="text" class="form-control form-control-sm" value="${m(o.description)}" placeholder="Description traduite (optionnel)"
                   onchange="updateTranslation('${t}', '${i}', ${n}, 'description', this.value)">
          </div>
        </div>`,e.appendChild(r)}),u()}function u(){const o={};a.forEach(function(n){if(n.lang){const r={};n.name&&(r.name=n.name),n.description&&(r.description=n.description),Object.keys(r).length>0&&(o[n.lang]=r)}}),s.value=JSON.stringify(o)}e._entries=a,e._render=d,e._serialize=u,d()}function h(t,i){const l=document.getElementById(t);!l||!l._entries||(l._entries.push({lang:"en",name:"",description:""}),l._render())}function v(t,i,l){const e=document.getElementById(t);!e||!e._entries||(e._entries.splice(l,1),e._render())}function y(t,i,l,e,s){const a=document.getElementById(t);!a||!a._entries||(a._entries[l][e]=s,a._serialize())}function $(t,i,l){const e=document.getElementById(t),s=document.getElementById(i);if(!e||!s)return;let a=[];Array.isArray(l)&&l.forEach(function(o){a.push({url:o.url||"",type:o.type||"banner",alt:o.alt||""})});function d(){e.innerHTML="",a.length===0&&(e.innerHTML=`
        <div class="text-center py-3 text-muted small border rounded" style="background:#fafafa;">
          <img src="/static_base_icons?name=perm_media&fill=%23bbb" alt="" style="width:24px;height:24px;" class="d-block mx-auto mb-1 opacity-75">
          Aucun m\xE9dia ajout\xE9
        </div>`),a.forEach(function(o,n){const r=document.createElement("div");r.className="border rounded p-3 mb-2 position-relative",r.style.background="#fafbfc",r.style.animation="mp-fadeIn 0.25s ease forwards",r.innerHTML=`
        <button type="button" class="btn btn-sm position-absolute top-0 end-0 mt-1 me-1 p-0 border-0" 
                onclick="removeMedia('${t}', '${i}', ${n})" 
                title="Supprimer ce m\xE9dia" style="line-height:1;">
          <img src="/static_base_icons?name=close&fill=%23dc2626" alt="" style="width:16px;height:16px;">
        </button>
        <div class="row g-2">
          <div class="col-md-6">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">URL du m\xE9dia</label>
            <input type="url" class="form-control form-control-sm" value="${m(o.url)}" placeholder="https://example.com/image.jpg"
                   onchange="updateMedia('${t}', '${i}', ${n}, 'url', this.value)">
          </div>
          <div class="col-md-3">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Type</label>
            <select class="form-select form-select-sm" onchange="updateMedia('${t}', '${i}', ${n}, 'type', this.value)">
              ${f.map(c=>`<option value="${c.value}" ${c.value===o.type?"selected":""}>${c.label}</option>`).join("")}
            </select>
          </div>
          <div class="col-md-3">
            <label class="form-label" style="font-size:0.7rem; font-weight:700; text-transform:uppercase; color:#6b7280;">Texte alt</label>
            <input type="text" class="form-control form-control-sm" value="${m(o.alt)}" placeholder="Description"
                   onchange="updateMedia('${t}', '${i}', ${n}, 'alt', this.value)">
          </div>
        </div>
        ${o.url&&b(o.url)?`<div class="mt-2"><img src="${m(o.url)}" alt="preview" style="max-height:48px; border-radius:6px; border:1px solid #e5e7eb;"></div>`:""}
      `,e.appendChild(r)}),u()}function u(){const o=a.filter(function(n){return n.url}).map(function(n){const r={url:n.url,type:n.type};return n.alt&&(r.alt=n.alt),r});s.value=JSON.stringify(o)}e._entries=a,e._render=d,e._serialize=u,d()}function _(t,i){const l=document.getElementById(t);!l||!l._entries||(l._entries.push({url:"",type:"banner",alt:""}),l._render())}function x(t,i,l){const e=document.getElementById(t);!e||!e._entries||(e._entries.splice(l,1),e._render())}function E(t,i,l,e,s){const a=document.getElementById(t);!a||!a._entries||(a._entries[l][e]=s,a._serialize())}function m(t){return t?t.replace(/&/g,"&amp;").replace(/"/g,"&quot;").replace(/</g,"&lt;").replace(/>/g,"&gt;"):""}function b(t){return/\.(jpg|jpeg|png|gif|webp|svg|bmp)(\?.*)?$/i.test(t)}
//# sourceMappingURL=dynamic_fields.js.map
