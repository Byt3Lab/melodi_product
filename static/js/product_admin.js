window.MelodiProductAdmin={async calculatePrice(t,e,i){if(!(!t||!e))try{const a=await(await fetch(`/admin/api/melodi_product/products/calculate_price?product_id=${t}&branch_id=${e}`)).json();if(a.status==="success"){const r=a.data,o=document.getElementById(i);o&&(o.innerHTML=`
            <div class="p-3 bg-indigo-50 border border-indigo-100 rounded-lg text-xs space-y-1">
              <div><strong>Prix de Base :</strong> ${r.base_price.toFixed(2)} FCFA</div>
              <div><strong>Prix Branche :</strong> ${r.branch_price?r.branch_price.toFixed(2)+" FCFA":"Par d\xE9faut"}</div>
              <div><strong>Remise :</strong> ${r.discount_amount.toFixed(2)} FCFA ${r.applied_promotion?"("+r.applied_promotion.name+")":""}</div>
              <div class="text-sm font-bold text-indigo-700 mt-1"><strong>Prix Effectif :</strong> ${r.effective_price.toFixed(2)} FCFA</div>
            </div>
          `)}}catch(s){console.error("Erreur lors du calcul du prix:",s)}},async updateBranchPrice(t,e,i,s=""){try{const r=await(await fetch("/admin/api/melodi_product/branch_prices/update",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({branch_id:t,product_id:e,selling_price:i,reason:s})})).json();r.status==="success"?(alert("Prix mis \xE0 jour avec succ\xE8s !"),window.location.reload()):alert("Erreur: "+r.message)}catch{alert("Erreur r\xE9seau lors de la mise \xE0 jour")}},validateJsonInput(t){const e=document.getElementById(t);if(!e)return!0;const i=e.value.strip?e.value.strip():e.value.trim();if(!i)return!0;try{return JSON.parse(i),e.classList.remove("border-red-500"),!0}catch{return e.classList.add("border-red-500"),alert("Format JSON invalide dans le champ "+t),!1}}};
//# sourceMappingURL=product_admin.js.map
