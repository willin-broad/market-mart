let _me = null;          // current user cache
let _dmTimer = null;     // DM polling timer
let _waitTimer = null;   // payment polling timer
let _modalResolver = null; // promise resolver for custom dialog

function toast(msg, type = 'info') {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const icons = {
    success: '<i data-lucide="check-circle-2" style="width:18px;height:18px;color:var(--primary)"></i>',
    error: '<i data-lucide="alert-triangle" style="width:18px;height:18px;color:var(--danger)"></i>',
    info: '<i data-lucide="info" style="width:18px;height:18px;color:var(--yellow)"></i>'
  };
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `<span style="display:flex;align-items:center">${icons[type] || icons.info}</span><span style="flex:1">${h(msg)}</span><div class="toast-progress"></div>`;
  container.appendChild(el);
  if (window.lucide && typeof lucide.createIcons === 'function') {
    try { lucide.createIcons(); } catch (e) { }
  }
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateX(20px)';
    el.style.transition = 'all 0.2s ease';
    setTimeout(() => el.remove(), 200);
  }, 3500);
}

const $ = id => document.getElementById(id);

const mount = html => {
  const appEl = $('app');
  if (!appEl) return;
  appEl.innerHTML = html;
  if (window.lucide && typeof lucide.createIcons === 'function') {
    try { lucide.createIcons(); } catch (e) { }
  }
};

function setButtonLoading(btn, loading, text) {
  if (!btn) return;
  if (loading) {
    btn.dataset.origText = btn.innerHTML;
    btn.classList.add('btn-loading');
    btn.disabled = true;
    btn.innerHTML = `<span class="btn-spinner"></span> <span>${h(text || 'Processing…')}</span>`;
  } else {
    btn.classList.remove('btn-loading');
    btn.disabled = false;
    if (btn.dataset.origText) btn.innerHTML = btn.dataset.origText;
  }
}

// Validation & Form Errors
function setFormError(prefix, msg) {
  const el = $(prefix + '-error');
  if (!el) { toast(msg, 'error'); return; }
  el.textContent = msg;
  el.style.display = 'block';
  el.classList.remove('shake');
  void el.offsetWidth; // trigger reflow for animation reset
  el.classList.add('shake');
}

function clearFormError(prefix) {
  const el = $(prefix + '-error');
  if (!el) return;
  el.textContent = '';
  el.style.display = 'none';
  el.classList.remove('shake');
}

function setFormStatus(prefix, msg) {
  const el = $(prefix + '-status');
  if (!el) { toast(msg, 'success'); return; }
  el.textContent = msg;
  el.style.display = 'block';
}

function setNav(show) {
  const nav = $('navbar');
  if (nav) nav.style.display = show ? 'block' : 'none';
}

function markNavActive(key) {
  ['feed', 'market', 'messages', 'payments', 'users'].forEach(k => {
    const el = $('nav-' + k);
    if (el) el.classList.toggle('active', k === key);
  });
}

function renderNavUser(me) {
  const area = $('nav-user-area');
  if (!area) return;
  area.innerHTML = `
    <button type="button" class="nav-user-btn" onclick="navigate('profile','${h(me.username)}')"
            aria-label="View your profile, ${h(me.username)}">
      ${avatar(me.profile_picture, me.username, '32')}
      <span style="font-size:.88rem;font-weight:600">${h(me.username)}</span>
    </button>
    <button class="btn btn-outline btn-sm" type="button" onclick="App.doLogout()">Logout</button>`;
}

async function ensureMe() {
  if (_me) return _me;
  try { _me = await API.me(); return _me; }
  catch { return null; }
}

// Router
async function navigate(page, param) {
  clearInterval(_dmTimer);
  clearInterval(_waitTimer);
  updatePageMetadata(page, param);

  const me = await ensureMe();
  const publicPages = ['home', '404', 'faq', 'privacy', 'thankyou', 'login', 'register', 'reset'];

  if (!me && !publicPages.includes(page)) {
    return navigate('login');
  }
  if (me && publicPages.includes(page)) {
    return navigate('feed');
  }

  if (me) { setNav(true); renderNavUser(me); }
  else { setNav(false); }

  markNavActive(page);
  App.closeMobileMenu();

  switch (page) {

    case 'home': mount(views.home()); break;
    case '404': mount(views.notFound()); break;
    case 'faq': mount(views.faq()); break;
    case 'privacy': mount(views.privacy()); break;
    case 'thankyou': mount(views.thankYou(param)); break;

    case 'product': {
      const product = await API.getProduct(param).catch(() => null);
      if (!product) { mount(views.notFound()); break; }
      mount(views.product(product));
      updatePageMetadata('product', product.product_name);
      break;
    }

    case 'login': mount(views.login()); break;
    case 'register': mount(views.register()); break;
    case 'reset': mount(views.reset()); break;

    case 'feed': {
      mount(views.feedSkeleton());
      const posts = await API.feed().catch(() => []);
      mount(views.feed(posts, me));
      break;
    }

    case 'market': {
      mount(views.marketSkeleton());
      const product_page = await API.products().catch(() => ({ products: [] }));
      mount(views.market(product_page.products || [], me));
      break;
    }

    case 'myproducts': {
      mount(views.marketSkeleton());
      const product_page = await API.myProducts().catch(() => ({ products: [] }));
      mount(views.myproducts(product_page.products || []));
      break;
    }

    case 'addproduct':
      mount(views.addproduct());
      break;

    case 'editproduct': {
      mount(views.marketSkeleton());
      const p = await API.get(`/api/products/${param}`).catch(() => null);
      if (!p) { toast('Product not found', 'error'); return navigate('market'); }
      mount(views.editproduct(p));
      break;
    }

    case 'profile': {
      mount(views.profileSkeleton());
      const username = param || (me ? me.username : '');
      const u = await API.getUser(username).catch(() => null);
      if (!u) { toast('User not found', 'error'); return navigate('feed'); }
      const isMe = me && u.id === me.id;
      mount(views.profile(u, isMe, me));
      markNavActive('');
      API.feed().then(posts => {
        const mine = posts.filter(p => p.user_id === u.id);
        const el = $('profile-posts');
        if (!el) return;
        el.innerHTML = !mine.length
          ? empty('camera', 'No posts published yet')
          : `<div class="grid grid-2" role="list">${mine.map((p, idx) => views.postCard(p, me, idx)).join('')}</div>`;
        if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
      }).catch(() => { });
      break;
    }

    case 'editprofile':
      mount(views.editprofile(me));
      break;

    case 'users': {
      mount(spinner('Loading members…'));
      const user_page = await API.users().catch(() => ({ users: [] }));
      mount(views.users(user_page.users || [], me));
      break;
    }

    case 'messages': {
      mount(spinner('Loading messages…'));
      const users = await API.dmUsers().catch(() => []);
      const convId = param ? parseInt(param) : null;
      let convo = null;
      if (convId) {
        convo = await API.dm(convId).catch(() => null);
      }
      mount(views.messages(users, convo, me));
      if (convId) {
        _dmTimer = setInterval(() => App.refreshDm(convId, me), 5000);
      }
      break;
    }

    case 'payments': {
      mount(spinner('Loading transaction history…'));
      const [data, seller] = await Promise.all([
        API.payments().catch(() => ({ payments: [], total_pages: 1, current_page: 1 })),
        API.seller().catch(() => null),
      ]);
      mount(views.payments(data, seller));
      window._payState = { page: 1, q: '' };
      break;
    }

    case 'pay': {
      mount(spinner('Loading checkout portal…'));
      const d = await API.payForm(param).catch(() => null);
      if (!d) { toast('Product not found', 'error'); return navigate('market'); }
      mount(views.pay(d));
      break;
    }

    case 'waiting': {
      mount(views.waiting(param));
      _waitTimer = setInterval(() => App.pollPayment(param), 5000);
      break;
    }

      default:
        mount(views.notFound());
  }
}

  function updatePageMetadata(page, param) {
    const metadata = {
      home: ['MarketMart | Buy nearby. Sell simply.', 'Discover useful finds, trusted sellers, and familiar M-Pesa checkout on MarketMart.', '/images/marketmart-share.jpg'],
      faq: ['MarketMart FAQ | Buying and selling help', 'Answers about M-Pesa payments, refunds, escrow, and listing an item on MarketMart.', '/images/marketmart-share.jpg'],
      privacy: ['MarketMart Privacy Policy', 'Learn how MarketMart handles account, marketplace, and M-Pesa transaction information.', '/images/marketmart-share.jpg'],
      thankyou: ['Payment received | MarketMart', 'Your MarketMart payment was received. See what happens next with your order.', '/images/marketmart-share.jpg'],
      '404': ['Page not found | MarketMart', 'The MarketMart page you requested was not found. Search the marketplace to find what you need.', '/images/marketmart-share.jpg'],
      product: [`${h(param || 'Listing')} | MarketMart`, `View ${h(param || 'this listing')} on MarketMart, a people-first marketplace with familiar M-Pesa checkout.`, '/images/marketmart-share.jpg'],
    }[page] || ['MarketMart', 'A people-first marketplace with familiar M-Pesa checkout.', '/images/marketmart-share.jpg'];
    document.title = metadata[0];
    let description = document.querySelector('meta[name="description"]');
    if (!description) { description = document.createElement('meta'); description.name = 'description'; document.head.appendChild(description); }
    description.content = metadata[1];
    let image = document.querySelector('meta[property="og:image"]');
    if (!image) { image = document.createElement('meta'); image.setAttribute('property', 'og:image'); document.head.appendChild(image); }
    image.content = metadata[2];
    let card = document.querySelector('meta[name="twitter:card"]');
    if (!card) { card = document.createElement('meta'); card.name = 'twitter:card'; document.head.appendChild(card); }
    card.content = 'summary_large_image';
  }

// App actions
const App = {

  // Theme Management (Dark / Light Mode)
  initTheme() {
    const saved = localStorage.getItem('theme') || (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
    document.documentElement.setAttribute('data-theme', saved);
    if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
  },

  toggleTheme() {
    const current = document.documentElement.getAttribute('data-theme') || 'dark';
    const next = current === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
    toast(`Switched to ${next} mode`, 'info');
    if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
    if (window.anime) {
      anime({
        targets: '#theme-toggle i',
        rotate: [0, 360],
        scale: [0.8, 1],
        duration: 400,
        easing: 'easeOutBack'
      });
    }
  },

  // Responsive Mobile Navigation Drawer
  toggleMobileMenu() {
    const links = $('nav-links');
    if (!links) return;
    const isOpen = links.classList.toggle('mobile-open');
    const btn = $('nav-mobile-toggle');
    if (btn) {
      btn.innerHTML = isOpen ? '<i data-lucide="x" style="width:22px;height:22px"></i>' : '<i data-lucide="menu" style="width:22px;height:22px"></i>';
      if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
    }
  },

  closeMobileMenu() {
    const links = $('nav-links');
    if (links && links.classList.contains('mobile-open')) {
      links.classList.remove('mobile-open');
      const btn = $('nav-mobile-toggle');
      if (btn) {
        btn.innerHTML = '<i data-lucide="menu" style="width:22px;height:22px"></i>';
        if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
      }
    }
  },

  // Custom Accessible Confirmation Dialog
  showConfirmDialog(opts = {}) {
    return new Promise((resolve) => {
      _modalResolver = resolve;
      const container = $('modal-container');
      if (!container) return resolve(false);
      container.innerHTML = views.confirmModal(opts);
      container.classList.add('active');
      if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
    });
  },

  closeConfirmDialog(result = false) {
    const container = $('modal-container');
    if (container) {
      container.classList.remove('active');
      container.innerHTML = '';
    }
    if (_modalResolver) {
      _modalResolver(result);
      _modalResolver = null;
    }
  },

  // Image Upload Preview Handler
  handleImagePreview(input, previewId) {
    const preview = $(previewId);
    if (!preview) return;
    if (input.files && input.files[0]) {
      const reader = new FileReader();
      reader.onload = function (e) {
        preview.innerHTML = `
          <img src="${e.target.result}" alt="Preview thumbnail">
          <button type="button" class="preview-remove-btn" aria-label="Remove image" title="Remove image" onclick="App.clearImagePreview('${input.id}', '${previewId}')">&times;</button>`;
        preview.style.display = 'block';
      };
      reader.readAsDataURL(input.files[0]);
    } else {
      preview.style.display = 'none';
      preview.innerHTML = '';
    }
  },

  clearImagePreview(inputId, previewId) {
    const input = $(inputId);
    const preview = $(previewId);
    if (input) input.value = '';
    if (preview) { preview.style.display = 'none'; preview.innerHTML = ''; }
  },

  async doLogin(e) {
    e.preventDefault();
    clearFormError('l');
    const form = e.target;
    if (!form.checkValidity()) { form.reportValidity(); return; }
    const btn = $('l-btn');
    setButtonLoading(btn, true, 'Signing in…');
    try {
      const res = await API.login({ username: $('l-user').value, password: $('l-pass').value });
      _me = res.user;
      const initialPage = window.location.hash === '#/faq' ? 'faq' : window.location.hash === '#/privacy' ? 'privacy' : window.location.hash === '#/' ? 'home' : 'feed';
      updatePageMetadata(initialPage);
      navigate(initialPage);
    } catch (err) {
      setFormError('l', err.message);
      setButtonLoading(btn, false);
    }
  },

  async doRegister(e) {
    e.preventDefault();
    clearFormError('r');
    const form = e.target;
    if (!form.checkValidity()) { form.reportValidity(); return; }

    const password = $('r-pass').value;
    const confirmPassword = $('r-pass-confirm') ? $('r-pass-confirm').value : '';

    if (password !== confirmPassword) {
      setFormError('r', 'Passwords do not match. Please verify your password confirmation.');
      return;
    }

    const btn = $('r-btn');
    setButtonLoading(btn, true, 'Creating account…');
    try {
      await API.register({ username: $('r-user').value, email: $('r-email').value, password });
      toast('Account created successfully! Please log in.', 'success');
      navigate('login');
    } catch (err) {
      setFormError('r', err.message);
      setButtonLoading(btn, false);
    }
  },

  async doLogout() {
    await API.logout().catch(() => { });
    _me = null;
    toast('Logged out safely', 'info');
    navigate('login');
  },

  async doReset(e) {
    e.preventDefault();
    clearFormError('rs');
    const form = e.target;
    if (!form.checkValidity()) { form.reportValidity(); return; }
    const btn = $('rs-btn');
    setButtonLoading(btn, true, 'Sending link…');
    const email = $('rs-email').value;
    try {
      await API.pwReset({ email });
      setFormStatus('rs', 'If that email exists, a password reset link has been sent.');
      setTimeout(() => navigate('login'), 1500);
    } catch (err) {
      setFormError('rs', err.message);
      setButtonLoading(btn, false);
    }
  },

  togglePassword(inputId, btn) {
    const input = $(inputId);
    if (!input || !btn) return;
    const showing = input.type === 'text';
    input.type = showing ? 'password' : 'text';
    btn.setAttribute('aria-pressed', String(!showing));
    btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
    btn.innerHTML = showing ? '<i data-lucide="eye" style="width:18px;height:18px"></i>' : '<i data-lucide="eye-off" style="width:18px;height:18px"></i>';
    if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
  },

  async submitPost(e) {
    e.preventDefault();
    clearFormError('pf');
    const btn = $('pf-btn');
    const img = $('pf-img');
    if (!img || !img.files[0]) {
      setFormError('pf', 'Please select an image file to publish your post.');
      return;
    }
    setButtonLoading(btn, true, 'Publishing…');
    try {
      const fd = new FormData(e.target);
      await API.createPost(fd);
      toast('Post published successfully!', 'success');
      navigate('feed');
    } catch (err) {
      setFormError('pf', err.message);
      setButtonLoading(btn, false);
    }
  },

  async deletePost(id) {
    const confirmed = await App.showConfirmDialog({
      title: 'Delete Post',
      message: 'Are you sure you want to delete this post? This action cannot be undone.',
      confirmText: 'Delete Post',
      danger: true,
    });
    if (!confirmed) return;
    try {
      await API.deletePost(id);
      toast('Post deleted', 'info');
      navigate('feed');
    } catch (e) {
      toast(e.message, 'error');
    }
  },

  async likePost(id) {
    try {
      const r = await API.likePost(id);
      const btn = $('like-' + id);
      const cnt = $('lc-' + id);
      if (btn) {
        btn.classList.toggle('active', r.liked);
        btn.setAttribute('aria-pressed', String(!!r.liked));
      }
      if (cnt) { cnt.textContent = r.likes_count; cnt.setAttribute('aria-label', `${r.likes_count} likes`); }
    } catch (e) { toast(e.message, 'error'); }
  },

  async dislikePost(id) {
    try {
      const r = await API.dislikePost(id);
      const btn = document.querySelector(`#pc-${id} .btn-icon[aria-label="Dislike this post"]`);
      const cnt = $('dc-' + id);
      if (btn && r && typeof r.disliked !== 'undefined') btn.setAttribute('aria-pressed', String(!!r.disliked));
      if (cnt && r && typeof r.dislikes_count !== 'undefined') {
        cnt.textContent = r.dislikes_count;
        cnt.setAttribute('aria-label', `${r.dislikes_count} dislikes`);
      }
    } catch (e) { toast(e.message, 'error'); }
  },

  async toggleComments(id) {
    const box = $('cb-' + id);
    if (!box) return;
    const trigger = document.querySelector(`[aria-controls="cb-${id}"]`);
    const opening = box.hasAttribute('hidden');

    if (opening) box.removeAttribute('hidden');
    else box.setAttribute('hidden', '');
    if (trigger) trigger.setAttribute('aria-expanded', String(opening));

    if (opening) {
      const cmts = $('cmts-' + id);
      cmts.innerHTML = spinner('Loading comments…');
      const list = await API.getComments(id).catch(() => []);
      cmts.innerHTML = !list.length ? '<p class="text-muted text-sm">No comments yet</p>'
        : list.map(c => `<div class="comment-item" role="listitem"><span class="comment-author">${h(c.author)}:</span> ${h(c.text)}</div>`).join('');
    }
  },

  async addComment(e, postId) {
    e.preventDefault();
    const input = e.target.querySelector('[name=text]');
    if (!input.value.trim()) return;
    try {
      const fd = new FormData(); fd.append('text', input.value);
      const c = await API.addComment(postId, fd);
      const cmts = $('cmts-' + postId);
      if (cmts) cmts.insertAdjacentHTML('beforeend',
        `<div class="comment-item" role="listitem"><span class="comment-author">${h(c.author)}:</span> ${h(c.text)}</div>`);
      input.value = '';
      input.focus();
    } catch (e) { toast(e.message, 'error'); }
  },

  async toggleFollow(username) {
    try {
      const r = await API.follow(username);
      const btn = $('follow-btn');
      if (btn) {
        btn.textContent = r.following ? 'Unfollow' : 'Follow';
        btn.className = `btn ${r.following ? 'btn-outline' : 'btn-primary'} btn-sm`;
        btn.setAttribute('aria-pressed', String(!!r.following));
      }
    } catch (e) { toast(e.message, 'error'); }
  },

  async toggleFollowId(username, btn) {
    try {
      const r = await API.follow(username);
      btn.textContent = r.following ? 'Unfollow' : 'Follow';
      btn.className = `btn ${r.following ? 'btn-outline' : 'btn-primary'} btn-sm`;
      btn.setAttribute('aria-pressed', String(!!r.following));
    } catch (e) { toast(e.message, 'error'); }
  },

  async searchUsers(q) {
    const ul = $('user-list'); if (!ul) return;
    try {
      const me = await ensureMe();
      const user_page = await API.users(q);
      ul.innerHTML = views.userList(user_page.users || [], me);
      if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
    } catch { }
  },

  async submitProduct(e) {
    e.preventDefault();
    clearFormError('cp');
    const btn = $('cp-btn');
    setButtonLoading(btn, true, 'Creating product…');
    try {
      const fd = new FormData(e.target);
      await API.createProduct(fd);
      toast('Product created successfully!', 'success');
      navigate('myproducts');
    } catch (err) {
      setFormError('cp', err.message);
      setButtonLoading(btn, false);
    }
  },

  async updateProduct(e, id) {
    e.preventDefault();
    clearFormError('ep');
    const btn = $('ep-btn');
    setButtonLoading(btn, true, 'Saving changes…');
    try {
      const fd = new FormData(e.target);
      await API.updateProduct(id, fd);
      toast('Product updated!', 'success');
      navigate('myproducts');
    } catch (err) {
      setFormError('ep', err.message);
      setButtonLoading(btn, false);
    }
  },

  async deleteProduct(id) {
    const confirmed = await App.showConfirmDialog({
      title: 'Delete Product',
      message: 'Are you sure you want to remove this product listing? This action cannot be undone.',
      confirmText: 'Delete Product',
      danger: true,
    });
    if (!confirmed) return;
    try {
      await API.deleteProduct(id);
      toast('Product deleted', 'info');
      navigate('myproducts');
    } catch (e) { toast(e.message, 'error'); }
  },

  async openDm(userId, evt) {
    clearInterval(_dmTimer);
    const me = await ensureMe();
    const thread = $('msg-thread');
    if (thread) thread.innerHTML = spinner('Loading conversation…');
    const convo = await API.dm(userId).catch(() => null);
    if (!convo || !thread) return;
    thread.innerHTML = views.dmThread(convo, me);
    const body = $('msg-body');
    if (body) body.scrollTop = body.scrollHeight;

    document.querySelectorAll('.user-item').forEach(el => {
      el.classList.remove('active');
      el.setAttribute('aria-current', 'false');
    });
    const clicked = evt && evt.currentTarget;
    if (clicked) {
      clicked.classList.add('active');
      clicked.setAttribute('aria-current', 'true');
    }

    _dmTimer = setInterval(() => App.refreshDm(userId, me), 5000);
  },

  async refreshDm(userId, me) {
    const convo = await API.dm(userId).catch(() => null);
    if (!convo) return;
    const body = $('msg-body');
    if (!body) return;
    const atBottom = body.scrollHeight - body.scrollTop - body.clientHeight < 60;
    body.innerHTML = convo.messages
      .map(m => `<div class="bubble ${m.sender_id === me.id ? 'mine' : 'theirs'}">${h(m.content)}</div>`).join('');
    if (atBottom) body.scrollTop = body.scrollHeight;
  },

  async sendDm(e, receiverId) {
    e.preventDefault();
    const input = e.target.querySelector('[name=content]');
    if (!input.value.trim()) return;
    const me = await ensureMe();
    try {
      const fd = new FormData();
      fd.append('receiver_id', receiverId);
      fd.append('content', input.value);
      const msg = await API.sendDm(fd);
      const body = $('msg-body');
      if (body) {
        body.insertAdjacentHTML('beforeend', `<div class="bubble mine">${h(msg.content)}</div>`);
        body.scrollTop = body.scrollHeight;
      }
      input.value = '';
      input.focus();
    } catch (e) { toast(e.message, 'error'); }
  },

  async searchDmUsers(q) {
    try {
      const list = await API.dmUsers(q);
      const ul = $('dm-user-list');
      if (!ul) return;
      ul.innerHTML = list.length
        ? list.map(u => `<button type="button" class="user-item" role="listitem" aria-current="false" onclick="App.openDm(${u.id}, event)">
            <span style="display:flex;align-items:center;gap:.65rem">
              ${avatar(u.profile_picture, u.username, '34')}
              <span style="font-weight:600;font-size:.92rem">${h(u.username)}</span>
            </span>
          </button>`).join('')
        : '<p class="user-item text-muted text-sm" role="status">No users found</p>';
    } catch { }
  },

  async updateProfile(e) {
    e.preventDefault();
    clearFormError('ep2');
    const btn = $('ep2-btn');
    setButtonLoading(btn, true, 'Saving changes…');
    try {
      const fd = new FormData(e.target);
      const avatarInput = $('avatar-input');
      if (avatarInput && avatarInput.files[0]) {
        const afd = new FormData(); afd.append('profile_picture', avatarInput.files[0]);
        const r = await API.uploadAvatar(afd);
        if (_me) _me.profile_picture = r.profile_picture;
      }
      const profileFd = new FormData();
      if (fd.get('name')) profileFd.append('name', fd.get('name'));
      if (fd.get('email')) profileFd.append('email', fd.get('email'));
      const updated = await API.updateMe(profileFd);
      _me = { ..._me, ...updated };
      toast('Profile updated successfully!', 'success');
      navigate('profile', _me.username);
    } catch (err) {
      setFormError('ep2', err.message);
      setButtonLoading(btn, false);
    }
  },

  async submitPay(e, productId, amount) {
    e.preventDefault();
    clearFormError('pay');
    const form = e.target;
    if (!form.checkValidity()) { form.reportValidity(); return; }
    const btn = $('pay-btn');
    setButtonLoading(btn, true, 'Sending STK push…');
    try {
      const fd = new FormData(form);
      const r = await API.stkPush({
        product_id: productId,
        phone: fd.get('phone'),
        amount: String(amount),
        name: fd.get('name'),
        email: fd.get('email'),
      });
      navigate('waiting', r.transaction_id);
    } catch (err) {
      setFormError('pay', err.message);
      setButtonLoading(btn, false);
    }
  },

  async pollPayment(txnId) {
    try {
      const r = await API.txnStatus(txnId);
      const el = $('wait-status');
      if (el) el.textContent = r.message;
      if (r.status === 'Success') {
        clearInterval(_waitTimer);
        toast('Payment successful!', 'success');
        navigate('payments');
      } else if (r.status === 'Failed' || r.status === 'Cancelled') {
        clearInterval(_waitTimer);
        toast(`Payment ${r.status.toLowerCase()}`, 'error');
        navigate('market');
      }
    } catch { }
  },

  async searchPayments(q) {
    if (!window._payState) return;
    window._payState.q = q;
    window._payState.page = 1;
    await App.loadPage(1);
  },

  async loadPage(p) {
    if (!window._payState) return;
    window._payState.page = p;
    try {
      const data = await API.payments(window._payState.q, p);
      const tbody = $('pay-tbody');
      const pages = $('pay-pages');
      if (tbody) tbody.innerHTML = views.payRows(data.payments || []);
      if (pages) pages.innerHTML = Array.from({ length: data.total_pages || 1 }, (_, i) =>
        `<button class="btn btn-sm ${p === i + 1 ? 'btn-primary' : 'btn-outline'}" type="button"
           aria-current="${p === i + 1 ? 'page' : 'false'}" onclick="App.loadPage(${i + 1})">${i + 1}</button>`).join('');
    } catch (e) { toast(e.message, 'error'); }
  },
};

// Keyboard Shortcuts
document.addEventListener('keydown', e => {
  const tag = e.target.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target.isContentEditable) return;
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === 'Escape') App.closeConfirmDialog(false);
  if (e.key === 'h') navigate('feed');
  if (e.key === 'm') navigate('market');
  if (e.key === 'p') navigate('payments');
});

// Network Connectivity Banner Listeners
window.addEventListener('online', () => {
  const banner = $('offline-banner');
  if (banner) banner.style.display = 'none';
  toast('Connection restored', 'success');
});

window.addEventListener('offline', () => {
  const banner = $('offline-banner');
  if (banner) banner.style.display = 'block';
  toast('You are offline. Check connection.', 'error');
});

window.App = App;
window.navigate = navigate;
window.toast = toast;

// Boot
App.initTheme();
navigate('feed');