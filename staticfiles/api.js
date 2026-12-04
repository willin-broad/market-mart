const API = {
  async req(method, path, body, isForm) {
    const opts = { method, credentials: 'include', headers: {} };
    if (body) {
      if (isForm) { opts.body = body; }
      else { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    }
    try {
      const r = await fetch(path, opts);
      if (r.status === 204) return null;
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        let msg = 'Request failed';
        if (typeof data.detail === 'string') {
          msg = data.detail;
        } else if (Array.isArray(data.detail)) {
          msg = data.detail.map(err => {
            const field = err.loc && err.loc.length > 1 ? `${err.loc[1]}: ` : '';
            return `${field}${err.msg}`;
          }).join(', ');
        }
        throw new Error(msg);
      }
      return data;
    } catch (err) {
      if (err.name === 'TypeError' && err.message.includes('fetch')) {
        throw new Error('Network error: Unable to connect to server. Please check your internet connection.');
      }
      throw err;
    }
  },
  get: (p) => API.req('GET', p),
  post: (p, b) => API.req('POST', p, b),
  postF: (p, b) => API.req('POST', p, b, true),
  patch: (p, b) => API.req('PATCH', p, b),
  patchF: (p, b) => API.req('PATCH', p, b, true),
  delete: (p) => API.req('DELETE', p),
  deleteF: (p, b) => API.req('DELETE', p, b, true),

  // Auth
  login: b => API.post('/api/auth/login', b),
  register: b => API.post('/api/auth/register', b),
  logout: () => API.post('/api/auth/logout'),
  me: () => API.get('/api/auth/me'),
  pwReset: b => API.post('/api/auth/password-reset', b),

  // Posts
  feed: () => API.get('/api/posts/'),
  createPost: fd => API.postF('/api/posts/', fd),
  deletePost: id => API.delete(`/api/posts/${id}`),
  likePost: id => API.post(`/api/posts/${id}/like`),
  dislikePost: id => API.post(`/api/posts/${id}/dislike`),
  getComments: id => API.get(`/api/posts/${id}/comments`),
  addComment: (id, fd) => API.postF(`/api/posts/${id}/comments`, fd),

  // Users
  users: (q, page = 1) => API.get(`/api/users/?page=${page}${q ? '&q=' + encodeURIComponent(q) : ''}`),
  getUser: u => API.get(`/api/users/${u}`),
  updateMe: fd => API.patchF('/api/users/me', fd),
  uploadAvatar: fd => API.postF('/api/users/me/avatar', fd),
  follow: u => API.post(`/api/users/${u}/follow`),
  blockUser: u => API.post(`/api/users/${u}/block`),
  blockedList: () => API.get('/api/users/me/blocked'),

  // Messages
  dmUsers: q => API.get(`/api/messages/users${q ? '?q=' + encodeURIComponent(q) : ''}`),
  dm: id => API.get(`/api/messages/${id}`),
  sendDm: fd => API.postF('/api/messages/', fd),

  // Marketplace
  products: (params = {}) => {
    const qs = new URLSearchParams({ page: params.page || 1 });
    if (params.q) qs.set('q', params.q);
    if (params.category) qs.set('category', params.category);
    if (params.condition) qs.set('condition', params.condition);
    if (params.min_price != null) qs.set('min_price', params.min_price);
    if (params.max_price != null) qs.set('max_price', params.max_price);
    if (params.sort) qs.set('sort', params.sort);
    return API.get(`/api/products/?${qs}`);
  },
  categories: () => API.get('/api/products/categories'),
  myProducts: (page = 1) => API.get(`/api/products/mine?page=${page}`),
  getProduct: id => API.get(`/api/products/${id}`),
  createProduct: fd => API.postF('/api/products/', fd),
  updateProduct: (id, fd) => API.patchF(`/api/products/${id}`, fd),
  deleteProduct: id => API.delete(`/api/products/${id}`),
  payForm: id => API.get(`/api/payments/form/${id}`),

  // Payments
  stkPush: b => API.post('/api/payments/stk', b),
  txnStatus: id => API.get(`/api/payments/${id}/status`),
  payments: (q, p) => API.get(`/api/payments/?page=${p || 1}${q ? '&q=' + encodeURIComponent(q) : ''}`),
  seller: () => API.get('/api/seller/me'),
  releaseEscrow: id => API.post(`/api/payments/${id}/release`),

  // Wallet
  wallet: () => API.get('/api/wallet/'),

  // Favorites
  favorites: (page = 1) => API.get(`/api/favorites/?page=${page}`),
  toggleFavorite: id => API.post(`/api/favorites/${id}`),
  collections: () => API.get('/api/favorites/collections'),
  createCollection: fd => API.postF('/api/favorites/collections', fd),
  addToCollection: (colId, productId) => API.post(`/api/favorites/collections/${colId}/add/${productId}`),
  deleteCollection: id => API.delete(`/api/favorites/collections/${id}`),

  // Notifications
  notifCount: () => API.get('/api/notifications/unread-count'),
  notifications: (page = 1) => API.get(`/api/notifications/?page=${page}`),
  markNotifRead: id => API.post(`/api/notifications/${id}/read`),
  markAllRead: () => API.post('/api/notifications/read-all'),

  // Reviews
  submitReview: fd => API.postF('/api/reviews/', fd),
  userReviews: (userId, page = 1) => API.get(`/api/reviews/?user_id=${userId}&page=${page}`),
  productReviews: (productId, page = 1) => API.get(`/api/reviews/product/${productId}?page=${page}`),
  deleteReview: id => API.delete(`/api/reviews/${id}`),

  // Safety
  submitReport: fd => API.postF('/api/reports/', fd),

  // Analytics
  sellerAnalytics: () => API.get('/api/analytics/seller'),
  buyerAnalytics: () => API.get('/api/analytics/buyer'),
  platformAnalytics: () => API.get('/api/analytics/platform'),

  // Admin
  adminStats: () => API.get('/api/admin/stats'),
  adminUsers: (q, page = 1) => API.get(`/api/admin/users?page=${page}${q ? '&q=' + encodeURIComponent(q) : ''}`),
  adminSuspend: (id, fd) => API.patchF(`/api/admin/users/${id}/suspend`, fd),
  adminDeleteUser: (id, fd) => API.deleteF(`/api/admin/users/${id}`, fd),
  adminListings: (q, page = 1) => API.get(`/api/admin/listings?page=${page}${q ? '&q=' + encodeURIComponent(q) : ''}`),
  adminDeleteListing: (id, fd) => API.deleteF(`/api/admin/listings/${id}`, fd),
  adminFeatureListing: id => API.patch(`/api/admin/listings/${id}/feature`),
  adminTransactions: (page = 1) => API.get(`/api/admin/transactions?page=${page}`),
  adminRefund: (id, fd) => API.postF(`/api/admin/transactions/${id}/refund`, fd),
  adminReports: (page = 1) => API.get(`/api/reports/?page=${page}`),
};

window.API = API;
