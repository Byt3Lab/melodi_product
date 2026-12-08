import{createApp as n}from"/static/base/melodiJS/index.js";import{store as i}from"./store.js";import{router as o}from"./router.js";function r(){const s=document.getElementById("melodi-product-i18n");if(!s)return{};try{return JSON.parse(s.textContent||"{}")}catch{return{}}}function b(s,l){const e=window._url;if(typeof e=="function")return e("icons",l?{name:s,fill:l}:{name:s});const a=new URLSearchParams({name:s});return l&&a.set("fill",l),`/static_base_icons?${a.toString()}`}function c(){if(!document.getElementById("melodi-product-app"))return;const l=r();let e=null;const a=n({store:i,router:o,data(){return{labels:l,modalType:null,editingId:null,prdForm:{sku:"",name:"",product_type:"service",category_id:"",uom_id:"",unit_price:"0",currency_code:"XAF",tax_rate:"0",description:"",is_active:!0},catForm:{code:"",name:"",description:"",is_active:!0},uomForm:{code:"",name:"",symbol:""}}},computed:{newBtnLabel(){const t=this.$store.state.activeTab;return t==="categories"?this.labels.newCategory||"Nouvelle cat\xE9gorie":t==="uoms"?this.labels.newUom||"Nouvelle unit\xE9":this.labels.newProduct||"Nouveau produit"}},template:`
      <div>
        <div class="d-flex flex-column flex-md-row justify-content-between align-items-stretch align-items-md-center gap-3 mb-3">
          <div>
            <h1 class="h4 fw-bold mb-1">[[ labels.title ]]</h1>
            <p class="text-muted small mb-0">[[ labels.subtitle ]]</p>
          </div>
          <div class="d-flex flex-column flex-sm-row gap-2">
            <button type="button" class="ds-btn ds-btn-outline ds-btn-sm" :disabled="$store.state.seeding" @click="onSeed">
              <img :src="icon('auto_fix_high')" alt="" width="16" height="16">
              <span>[[ labels.seedDefaults ]]</span>
            </button>
            <button type="button" class="ds-btn ds-btn-secondary ds-btn-sm" :disabled="$store.state.loading" @click="$store.dispatch('fetchAll')">
              <img :src="icon('refresh')" alt="" width="16" height="16">
              <span>[[ labels.refresh ]]</span>
            </button>
            <button type="button" class="ds-btn ds-btn-primary ds-btn-sm" @click="openNewModal">
              <img :src="icon('add', 'white')" alt="" width="16" height="16">
              <span>[[ newBtnLabel ]]</span>
            </button>
          </div>
        </div>

        <div v-if="$store.state.error" class="ds-alert ds-alert-danger mb-3 d-flex justify-content-between align-items-center">
          <span>[[ $store.state.error ]]</span>
          <button type="button" class="ds-close-btn" @click="$store.commit('SET_ERROR', null)">\u2715</button>
        </div>

        <!-- KPIs -->
        <div class="row g-2 g-md-3 mb-3">
          <div class="col-6 col-md-3">
            <div class="prd-kpi-card">
              <div class="prd-kpi-icon"><img :src="icon('inventory_2', '#4f46e5')" alt="" width="20" height="20"></div>
              <div>
                <div class="prd-kpi-value">[[ $store.state.stats.products ]]</div>
                <div class="prd-kpi-label">[[ labels.kpiProducts ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="prd-kpi-card">
              <div class="prd-kpi-icon"><img :src="icon('check_circle', '#10b981')" alt="" width="20" height="20"></div>
              <div>
                <div class="prd-kpi-value">[[ $store.state.stats.active_products ]]</div>
                <div class="prd-kpi-label">[[ labels.kpiActive ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="prd-kpi-card">
              <div class="prd-kpi-icon"><img :src="icon('category', '#4f46e5')" alt="" width="20" height="20"></div>
              <div>
                <div class="prd-kpi-value">[[ $store.state.stats.categories ]]</div>
                <div class="prd-kpi-label">[[ labels.kpiCategories ]]</div>
              </div>
            </div>
          </div>
          <div class="col-6 col-md-3">
            <div class="prd-kpi-card">
              <div class="prd-kpi-icon"><img :src="icon('straighten', '#4f46e5')" alt="" width="20" height="20"></div>
              <div>
                <div class="prd-kpi-value">[[ $store.state.stats.uoms ]]</div>
                <div class="prd-kpi-label">[[ labels.kpiUoms ]]</div>
              </div>
            </div>
          </div>
        </div>

        <!-- Onglets & Filtres -->
        <div class="ds-card p-3 mb-3">
          <div class="prd-tabs-scroll mb-3">
            <button type="button" class="ds-btn ds-btn-sm prd-tab-btn" :class="$store.state.activeTab === 'products' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('products')">[[ labels.tabProducts ]]</button>
            <button type="button" class="ds-btn ds-btn-sm prd-tab-btn" :class="$store.state.activeTab === 'categories' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('categories')">[[ labels.tabCategories ]]</button>
            <button type="button" class="ds-btn ds-btn-sm prd-tab-btn" :class="$store.state.activeTab === 'uoms' ? 'ds-btn-primary' : 'ds-btn-secondary'" @click="setTab('uoms')">[[ labels.tabUoms ]]</button>
          </div>
          <div v-if="$store.state.activeTab === 'products'" class="row g-2">
            <div class="col-12 col-md-7">
              <input type="search" class="ds-input w-100" :value="$store.state.search" :placeholder="labels.searchPlaceholder" @input="onSearch($event.target.value)" />
            </div>
            <div class="col-12 col-md-5">
              <input type="text" class="ds-input w-100" :value="$store.state.sourceModuleFilter" :placeholder="labels.filterSourcePlaceholder" @input="onSourceFilter($event.target.value)" />
            </div>
          </div>
        </div>

        <div v-if="$store.state.loading" class="ds-card p-3">
          <div class="ds-skeleton-line mb-2" style="height: 44px;"></div>
          <div class="ds-skeleton-line" style="height: 44px;"></div>
        </div>

        <!-- PRODUITS -->
        <div v-else-if="$store.state.activeTab === 'products'">
          <div v-if="$store.state.products.length === 0" class="ds-card p-4 text-center">
            <h2 class="h6 fw-bold mb-1">[[ labels.emptyTitle ]]</h2>
            <p class="text-muted small mb-0">[[ labels.emptyDesc ]]</p>
          </div>
          <div v-else class="ds-card p-0 overflow-hidden">
            <div class="table-responsive">
              <table class="ds-table w-100 mb-0">
                <thead>
                  <tr>
                    <th>[[ labels.colSku ]]</th>
                    <th>[[ labels.colName ]]</th>
                    <th class="d-none d-sm-table-cell">[[ labels.colType ]]</th>
                    <th>[[ labels.colPrice ]]</th>
                    <th class="d-none d-md-table-cell">[[ labels.colSource ]]</th>
                    <th class="text-end">[[ labels.colActions ]]</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="p in $store.state.products" :key="p.id">
                    <td><span class="ds-badge ds-badge-neutral prd-code-chip">[[ p.sku ]]</span></td>
                    <td class="fw-semibold">[[ p.name ]]</td>
                    <td class="d-none d-sm-table-cell"><span class="ds-badge ds-badge-neutral">[[ p.product_type ]]</span></td>
                    <td class="fw-semibold">[[ p.unit_price ]] [[ p.currency_code ]]</td>
                    <td class="d-none d-md-table-cell">
                      <a v-if="p.source_url" :href="p.source_url" class="ds-badge ds-badge-info ds-badge-pill text-decoration-none">[[ p.source_module ]]</a>
                      <span v-else class="ds-badge ds-badge-info ds-badge-pill">[[ p.source_module ]]</span>
                    </td>
                    <td class="text-end text-nowrap">
                      <button type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="openEditProduct(p)"><img :src="icon('edit')" alt="" width="16" height="16"></button>
                      <button type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="onDelete('products', p.id)"><img :src="icon('delete', '#dc2626')" alt="" width="16" height="16"></button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- CAT\xC9GORIES -->
        <div v-else-if="$store.state.activeTab === 'categories'" class="ds-card p-0 overflow-hidden">
          <div class="table-responsive">
            <table class="ds-table w-100 mb-0">
              <thead>
                <tr>
                  <th>[[ labels.colCode ]]</th>
                  <th>[[ labels.colName ]]</th>
                  <th class="d-none d-md-table-cell">[[ labels.colSource ]]</th>
                  <th class="text-end">[[ labels.colActions ]]</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="c in $store.state.categories" :key="c.id">
                  <td><span class="ds-badge ds-badge-neutral prd-code-chip">[[ c.code ]]</span></td>
                  <td class="fw-semibold">[[ c.name ]]</td>
                  <td class="d-none d-md-table-cell"><span class="ds-badge ds-badge-info ds-badge-pill">[[ c.source_module ]]</span></td>
                  <td class="text-end text-nowrap">
                    <button type="button" class="ds-btn ds-btn-ghost ds-btn-sm" @click="onDelete('categories', c.id)"><img :src="icon('delete', '#dc2626')" alt="" width="16" height="16"></button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- UOMS -->
        <div v-else class="ds-card p-0 overflow-hidden">
          <div class="table-responsive">
            <table class="ds-table w-100 mb-0">
              <thead>
                <tr>
                  <th>[[ labels.colCode ]]</th>
                  <th>[[ labels.colName ]]</th>
                  <th>[[ labels.colSymbol ]]</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="u in $store.state.uoms" :key="u.id">
                  <td><span class="ds-badge ds-badge-neutral prd-code-chip">[[ u.code ]]</span></td>
                  <td class="fw-semibold">[[ u.name ]]</td>
                  <td>[[ u.symbol ]]</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- MODALE -->
        <div v-if="modalType" class="prd-modal-backdrop" @click.self="modalType = null">
          <div class="prd-modal-dialog">
            <div class="d-flex justify-content-between align-items-center mb-3">
              <h2 class="h5 fw-bold mb-0">[[ editingId ? labels.edit : newBtnLabel ]]</h2>
              <button type="button" class="ds-close-btn" @click="modalType = null">\u2715</button>
            </div>

            <form v-if="modalType === 'products'" @submit.prevent="submitProduct" class="row g-3">
              <div class="col-12 col-sm-4">
                <label class="ds-label mb-1">[[ labels.fieldSku ]]</label>
                <input type="text" class="ds-input w-100" v-model="prdForm.sku" placeholder="AUTO" />
              </div>
              <div class="col-12 col-sm-8">
                <label class="ds-label mb-1">[[ labels.fieldName ]] *</label>
                <input type="text" class="ds-input w-100" v-model="prdForm.name" required />
              </div>
              <div class="col-12 col-sm-6">
                <label class="ds-label mb-1">[[ labels.fieldType ]]</label>
                <select class="ds-input w-100" v-model="prdForm.product_type">
                  <option value="service">[[ labels.typeService ]]</option>
                  <option value="goods">[[ labels.typeGoods ]]</option>
                  <option value="membership">[[ labels.typeMembership ]]</option>
                  <option value="subscription">[[ labels.typeSubscription ]]</option>
                  <option value="digital">[[ labels.typeDigital ]]</option>
                </select>
              </div>
              <div class="col-12 col-sm-6">
                <label class="ds-label mb-1">[[ labels.fieldCategory ]]</label>
                <select class="ds-input w-100" v-model="prdForm.category_id">
                  <option value="">--</option>
                  <option v-for="c in $store.state.categories" :key="c.id" :value="c.id">[[ c.name ]]</option>
                </select>
              </div>
              <div class="col-6 col-sm-4">
                <label class="ds-label mb-1">[[ labels.fieldPrice ]] *</label>
                <input type="number" step="any" min="0" class="ds-input w-100" v-model="prdForm.unit_price" required />
              </div>
              <div class="col-6 col-sm-4">
                <label class="ds-label mb-1">[[ labels.fieldCurrency ]]</label>
                <input type="text" maxlength="3" class="ds-input w-100" v-model="prdForm.currency_code" />
              </div>
              <div class="col-12 col-sm-4">
                <label class="ds-label mb-1">[[ labels.fieldTaxRate ]]</label>
                <input type="number" step="any" min="0" class="ds-input w-100" v-model="prdForm.tax_rate" />
              </div>
              <div class="col-12 d-flex flex-column-reverse flex-sm-row justify-content-end gap-2 mt-3">
                <button type="button" class="ds-btn ds-btn-secondary" @click="modalType = null">[[ labels.cancel ]]</button>
                <button type="submit" class="ds-btn ds-btn-primary" :disabled="$store.state.saving">[[ labels.save ]]</button>
              </div>
            </form>

            <form v-else-if="modalType === 'categories'" @submit.prevent="submitCategory" class="row g-3">
              <div class="col-12 col-sm-4">
                <label class="ds-label mb-1">[[ labels.fieldCode ]] *</label>
                <input type="text" class="ds-input w-100" v-model="catForm.code" required />
              </div>
              <div class="col-12 col-sm-8">
                <label class="ds-label mb-1">[[ labels.fieldName ]] *</label>
                <input type="text" class="ds-input w-100" v-model="catForm.name" required />
              </div>
              <div class="col-12 d-flex flex-column-reverse flex-sm-row justify-content-end gap-2 mt-3">
                <button type="button" class="ds-btn ds-btn-secondary" @click="modalType = null">[[ labels.cancel ]]</button>
                <button type="submit" class="ds-btn ds-btn-primary" :disabled="$store.state.saving">[[ labels.save ]]</button>
              </div>
            </form>

            <form v-else @submit.prevent="submitUom" class="row g-3">
              <div class="col-12 col-sm-4">
                <label class="ds-label mb-1">[[ labels.fieldCode ]] *</label>
                <input type="text" class="ds-input w-100" v-model="uomForm.code" required />
              </div>
              <div class="col-12 col-sm-5">
                <label class="ds-label mb-1">[[ labels.fieldName ]] *</label>
                <input type="text" class="ds-input w-100" v-model="uomForm.name" required />
              </div>
              <div class="col-12 col-sm-3">
                <label class="ds-label mb-1">[[ labels.fieldSymbol ]] *</label>
                <input type="text" class="ds-input w-100" v-model="uomForm.symbol" required />
              </div>
              <div class="col-12 d-flex flex-column-reverse flex-sm-row justify-content-end gap-2 mt-3">
                <button type="button" class="ds-btn ds-btn-secondary" @click="modalType = null">[[ labels.cancel ]]</button>
                <button type="submit" class="ds-btn ds-btn-primary" :disabled="$store.state.saving">[[ labels.save ]]</button>
              </div>
            </form>
          </div>
        </div>
      </div>
    `,methods:{icon(t,d){return b(t,d)},setTab(t){this.$store.commit("SET_TAB",t),this.$router.push("/"+t)},onSearch(t){this.$store.commit("SET_SEARCH",t),e&&clearTimeout(e),e=setTimeout(()=>this.$store.dispatch("fetchAll"),250)},onSourceFilter(t){this.$store.commit("SET_SOURCE_FILTER",t),e&&clearTimeout(e),e=setTimeout(()=>this.$store.dispatch("fetchAll"),250)},openNewModal(){this.editingId=null;const t=this.$store.state.activeTab;t==="categories"?(this.catForm={code:"",name:"",description:"",is_active:!0},this.modalType="categories"):t==="uoms"?(this.uomForm={code:"",name:"",symbol:""},this.modalType="uoms"):(this.prdForm={sku:"",name:"",product_type:"service",category_id:"",uom_id:"",unit_price:"0",currency_code:"XAF",tax_rate:"0",description:"",is_active:!0},this.modalType="products")},openEditProduct(t){this.editingId=t.id,this.prdForm={sku:t.sku,name:t.name,product_type:t.product_type||"service",category_id:t.category_id||"",uom_id:t.uom_id||"",unit_price:String(t.unit_price),currency_code:t.currency_code||"XAF",tax_rate:String(t.tax_rate||0),description:t.description||"",is_active:t.is_active!==!1},this.modalType="products"},async submitProduct(){await this.$store.dispatch("saveEntity",{type:"products",id:this.editingId,payload:this.prdForm,successMessage:this.labels.savedSuccess})&&(this.modalType=null)},async submitCategory(){await this.$store.dispatch("saveEntity",{type:"categories",id:this.editingId,payload:this.catForm,successMessage:this.labels.savedSuccess})&&(this.modalType=null)},async submitUom(){await this.$store.dispatch("saveEntity",{type:"uoms",id:null,payload:this.uomForm,successMessage:this.labels.savedSuccess})&&(this.modalType=null)},async onDelete(t,d){window.confirm(this.labels.deleteConfirm||"Confirmer ?")&&await this.$store.dispatch("deleteEntity",{type:t,id:d,successMessage:this.labels.deletedSuccess})},async onSeed(){window.confirm(this.labels.seedConfirm||"Initialiser ?")&&await this.$store.dispatch("seedDefaults",this.labels.seedSuccess)}},mounted(){const t=(window.location.hash||"").replace(/^#\/?/,"").split("?")[0];["products","categories","uoms"].includes(t)&&this.$store.commit("SET_TAB",t),this.$store.dispatch("fetchAll")}});a.use(i),a.use(o),a.mount("#melodi-product-app")}document.readyState==="loading"?document.addEventListener("DOMContentLoaded",c):c();
//# sourceMappingURL=app.js.map
