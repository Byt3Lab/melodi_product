// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';

const EmptyView = { template: '<div></div>' };

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    { path: '/', name: 'product-root', component: EmptyView },
    { path: '/products', name: 'product-list', component: EmptyView },
    { path: '/categories', name: 'product-categories', component: EmptyView },
    { path: '/uoms', name: 'product-uoms', component: EmptyView },
    { path: '*', name: 'product-fallback', component: EmptyView },
  ],
});
