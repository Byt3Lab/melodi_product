// @ts-nocheck
/**
 * JavaScript helper utilities for melodi_product admin interface
 */

window.MelodiProductAdmin = {
  async calculatePrice(productId, branchId, resultElementId) {
    if (!productId || !branchId) return;
    try {
      const resp = await fetch(`/admin/api/melodi_product/products/calculate_price?product_id=${productId}&branch_id=${branchId}`);
      const res = await resp.json();
      if (res.status === 'success') {
        const data = res.data;
        const el = document.getElementById(resultElementId);
        if (el) {
          el.innerHTML = `
            <div class="p-3 bg-indigo-50 border border-indigo-100 rounded-lg text-xs space-y-1">
              <div><strong>Prix de Base :</strong> ${data.base_price.toFixed(2)} FCFA</div>
              <div><strong>Prix Branche :</strong> ${data.branch_price ? data.branch_price.toFixed(2) + ' FCFA' : 'Par défaut'}</div>
              <div><strong>Remise :</strong> ${data.discount_amount.toFixed(2)} FCFA ${data.applied_promotion ? '(' + data.applied_promotion.name + ')' : ''}</div>
              <div class="text-sm font-bold text-indigo-700 mt-1"><strong>Prix Effectif :</strong> ${data.effective_price.toFixed(2)} FCFA</div>
            </div>
          `;
        }
      }
    } catch (err) {
      console.error('Erreur lors du calcul du prix:', err);
    }
  },

  async updateBranchPrice(branchId, productId, price, reason = '') {
    try {
      const resp = await fetch('/admin/api/melodi_product/branch_prices/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ branch_id: branchId, product_id: productId, selling_price: price, reason: reason })
      });
      const res = await resp.json();
      if (res.status === 'success') {
        alert('Prix mis à jour avec succès !');
        window.location.reload();
      } else {
        alert('Erreur: ' + res.message);
      }
    } catch (err) {
      alert('Erreur réseau lors de la mise à jour');
    }
  },

  validateJsonInput(textareaId) {
    const el = document.getElementById(textareaId);
    if (!el) return true;
    const val = el.value.strip ? el.value.strip() : el.value.trim();
    if (!val) return true;
    try {
      JSON.parse(val);
      el.classList.remove('border-red-500');
      return true;
    } catch (e) {
      el.classList.add('border-red-500');
      alert('Format JSON invalide dans le champ ' + textareaId);
      return false;
    }
  }
};
