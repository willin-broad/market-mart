

const h = (s) => String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const avatar = (url, name, size = '34') =>
  url ? `<img src="${h(url)}" class="avatar" style="width:${size}px;height:${size}px" width="${size}" height="${size}" alt="${h(name)}'s avatar">`
    : `<div class="avatar-placeholder" style="width:${size}px;height:${size}px;font-size:${Math.max(11, Math.round(size * 0.38))}px;line-height:${size}px" role="img" aria-label="${h(name || 'User')}'s avatar">${h((name || '?')[0].toUpperCase())}</div>`;

const spinner = (label = 'Loading…') => `
<div class="spinner-wrap" role="status" aria-live="polite">
  <div class="spinner" aria-hidden="true"></div>
  <span class="text-muted text-sm">${h(label)}</span>
</div>`;

const empty = (iconName, msg) => `
<div class="empty framer-enter" role="status">
  <div class="empty-icon" aria-hidden="true"><i data-lucide="${iconName}"></i></div>
  <p>${h(msg)}</p>
</div>`;

const badge = s => {
  const m = { Success: 'badge-success', Pending: 'badge-pending', Failed: 'badge-failed', Cancelled: 'badge-cancelled' };
  return `<span class="status-badge ${m[s] || 'badge-pending'}" role="status">${h(s)}</span>`;
};

const ago = iso => {
  if (!iso) return '';
  const d = Math.floor((Date.now() - new Date(iso)) / 1000);
  if (d < 60) return 'just now';
  if (d < 3600) return Math.floor(d / 60) + 'm ago';
  if (d < 86400) return Math.floor(d / 3600) + 'h ago';
  return Math.floor(d / 86400) + 'd ago';
};

const errorSlot = (id) => `<div id="${id}" class="form-error" role="alert" aria-live="polite" style="display:none"></div>`;

const views = {

  home: () => `
<div class="public-page home-page">
  <section class="home-hero">
    <div class="home-hero-copy">
      <p class="home-kicker">Buy nearby. Sell simply.</p>
      <h1>MarketMart</h1>
      <p class="home-lede">A people-first marketplace for useful finds, trusted sellers, and M-Pesa checkout that feels familiar.</p>
      <div class="home-actions">
        <button class="btn btn-primary" type="button" onclick="navigate('market')">Browse the marketplace</button>
        <button class="btn btn-outline" type="button" onclick="navigate('register')">Start selling</button>
      </div>
    </div>
    <div class="home-hero-note" aria-label="MarketMart promise">
      <span class="home-note-mark"><i data-lucide="shopping-bag"></i></span>
      <strong>Good things change hands here.</strong>
      <span>Discover local listings and deal directly with the people behind them.</span>
    </div>
  </section>
  <section class="public-section" aria-labelledby="home-categories">
    <div class="section-heading"><div><h2 id="home-categories">Find your next favourite</h2><p>Start with a corner of the marketplace.</p></div></div>
    <div class="category-links">
      ${['Electronics', 'Fashion', 'Home & Garden', 'Books', 'Art & Crafts', 'Services'].map(category => `<button type="button" class="category-link" onclick="navigate('market')">${h(category)}<i data-lucide="arrow-up-right"></i></button>`).join('')}
    </div>
  </section>
  <section class="public-section home-trust" aria-labelledby="home-trust-heading">
    <h2 id="home-trust-heading">A marketplace with a human pace</h2>
    <div class="trust-points"><p><i data-lucide="smartphone"></i><span><strong>Pay with M-Pesa</strong><br>Checkout follows the way you already pay.</span></p><p><i data-lucide="message-circle"></i><span><strong>Ask before you buy</strong><br>Message sellers and make informed choices.</span></p><p><i data-lucide="shield-check"></i><span><strong>Support when you need it</strong><br>We reply within 24 hours.</span></p></div>
  </section>
  <footer class="public-footer"><a href="#/faq">FAQ</a><a href="#/privacy">Privacy Policy</a><a href="mailto:support@marketmart.example">Contact</a><span>© ${new Date().getFullYear()} MarketMart</span></footer>
</div>`,

  notFound: () => `
<div class="public-page not-found-page"><div class="not-found-mark" aria-hidden="true">404</div><h1>That page went missing</h1><p>It may have moved, sold, or never existed. Search the marketplace or head back to familiar ground.</p><form class="not-found-search" onsubmit="event.preventDefault(); navigate('market')"><label class="sr-only" for="lost-search">Search the marketplace</label><input id="lost-search" class="form-control" type="search" placeholder="Search listings" autofocus><button class="btn btn-primary" type="submit">Search</button></form><button class="link-inline" type="button" onclick="navigate('home')">Return to MarketMart</button></div>`,

  thankYou: (reference = '') => `
<div class="public-page narrow-public-page"><div class="success-mark"><i data-lucide="check"></i></div><h1>Thanks, your order is in motion</h1><p class="public-lede">Your payment was received and the seller has been notified.</p><div class="reference-panel"><span>Transaction reference</span><strong>${h(reference || 'Pending confirmation')}</strong></div><h2>What happens next?</h2><p>The seller will arrange the next step with you. Keep your phone nearby for updates, and contact support if anything feels unclear.</p><p class="support-promise">We reply to support questions within 24 hours.</p><button class="btn btn-primary" type="button" onclick="navigate('payments')">View payment history</button></div>`,

  faq: () => {
    const questions = [['How do I pay?', 'Choose a listing, enter your M-Pesa number, and approve the STK Push on your phone. The listing price is confirmed by MarketMart before payment begins.'], ['How do refunds work?', 'Refunds are reviewed by the MarketMart team. Once approved, the amount is credited to the buyer wallet linked to the transaction.'], ['How does escrow work?', 'Successful payments are held while the order is completed. Funds are released to the seller after delivery is confirmed.'], ['How do I list an item?', 'Create an account, choose Start selling, add clear details and a useful photo, then publish your listing for buyers to discover.']];
    return `<div class="public-page narrow-public-page"><p class="home-kicker">MarketMart help</p><h1>Questions, answered</h1><p class="public-lede">The practical details for buying and selling with confidence.</p><section class="faq-list" aria-label="Frequently asked questions">${questions.map(([question, answer], index) => `<details${index === 0 ? ' open' : ''}><summary>${h(question)}<i data-lucide="chevron-down"></i></summary><p>${h(answer)}</p></details>`).join('')}</section><p class="support-promise">Still unsure? We reply to support questions within 24 hours.</p><footer class="public-footer"><a href="#/">Home</a><a href="#/privacy">Privacy Policy</a><a href="mailto:support@marketmart.example">Contact</a></footer></div>`;
  },

  privacy: () => `
<div class="public-page narrow-public-page legal-page"><p class="home-kicker">MarketMart policy</p><h1>Privacy Policy</h1><p class="public-lede">We collect what we need to help people trade safely in Kenya and protect it carefully.</p><h2>Information we collect</h2><p>We collect account details, listing content, messages, support requests, and the activity needed to keep the marketplace reliable. We use this information to provide the service, prevent abuse, and improve the buying and selling experience.</p><h2>M-Pesa payments</h2><p>MarketMart stores transaction references, payment status, amount, and the phone number provided for checkout. Payment authorization is handled by M-Pesa. We do not receive or store your M-Pesa PIN.</p><h2>Your choices and deletion</h2><p>To request access, correction, or deletion of your account data, email <a href="mailto:privacy@marketmart.example">privacy@marketmart.example</a>. We may retain transaction records where Kenyan law, fraud prevention, or an unresolved dispute requires it.</p><h2>Contact</h2><p>We reply to privacy and support questions within 24 hours.</p><footer class="public-footer"><a href="#/">Home</a><a href="#/faq">FAQ</a><a href="mailto:support@marketmart.example">Contact</a></footer></div>`,

  product: (product) => {
    const category = product.category || 'Marketplace';
    const image = product.product_image || '/images/marketmart-share.jpg';
    const schema = JSON.stringify({'@context': 'https://schema.org', '@type': 'Product', name: product.product_name, description: product.product_description, image, offers: {'@type': 'Offer', priceCurrency: 'KES', price: product.price, availability: 'https://schema.org/InStock'}});
    return `<div class="public-page product-page"><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="#/">Home</a><span>/</span><a href="#/market">${h(category)}</a><span>/</span><span aria-current="page">${h(product.product_name)}</span></nav><article class="product-detail"><div class="product-detail-image">${product.product_image ? `<img src="${h(product.product_image)}" alt="${h(product.product_name)}">` : '<i data-lucide="shopping-bag" aria-label="No listing image"></i>'}</div><div class="product-detail-copy"><p class="home-kicker">${h(category)}</p><h1>${h(product.product_name)}</h1><p class="product-price">KES ${h(product.price)}</p><p>${h(product.product_description)}</p><p class="text-muted">Listed by ${h(product.seller_username || 'a MarketMart seller')}</p><button class="btn btn-primary" type="button" onclick="navigate('pay', '${product.id}')">Buy with M-Pesa</button></div></article><script type="application/ld+json">${schema}</script></div>`;
  },

  // SKELETON SCREENS (Shimmer Loaders)

  feedSkeleton: () => `
<div class="page container framer-enter" style="max-width:680px">
  <div class="skeleton-card mb-2" style="margin-bottom:1.25rem">
    <div class="skeleton-box skeleton-line w-full" style="height:60px"></div>
    <div style="display:flex;justify-content:space-between;margin-top:0.75rem">
      <div class="skeleton-box skeleton-line w-1-4" style="height:36px"></div>
      <div class="skeleton-box skeleton-line w-1-4" style="height:36px"></div>
    </div>
  </div>
  <div class="skeleton-wrap">
    ${[1, 2, 3].map(i => `
    <div class="skeleton-card framer-stagger-${i}">
      <div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:1rem">
        <div class="skeleton-box skeleton-avatar"></div>
        <div style="flex:1">
          <div class="skeleton-box skeleton-line w-1-4" style="height:14px"></div>
          <div class="skeleton-box skeleton-line w-1-4" style="height:10px;margin-top:4px"></div>
        </div>
      </div>
      <div class="skeleton-box skeleton-line w-full" style="height:180px;margin-bottom:1rem"></div>
      <div class="skeleton-box skeleton-line w-3-4" style="height:14px"></div>
      <div class="skeleton-box skeleton-line w-1-2" style="height:14px"></div>
    </div>`).join('')}
  </div>
</div>`,

  marketSkeleton: () => `
<div class="page container framer-enter">
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:1.5rem">
    <div class="skeleton-box skeleton-line w-1-4" style="height:28px"></div>
    <div class="skeleton-box skeleton-line w-1-4" style="height:36px"></div>
  </div>
  <div class="grid grid-2">
    ${[1, 2, 3, 4].map(i => `
    <div class="skeleton-card product-card framer-stagger-${i}" style="padding:0">
      <div class="skeleton-box" style="height:200px;width:100%"></div>
      <div style="padding:1.1rem">
        <div class="skeleton-box skeleton-line w-3-4" style="height:18px"></div>
        <div class="skeleton-box skeleton-line w-full" style="height:12px;margin-top:0.5rem"></div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:1.25rem">
          <div class="skeleton-box skeleton-line w-1-4" style="height:24px;border-radius:1rem"></div>
          <div class="skeleton-box skeleton-line w-1-4" style="height:32px"></div>
        </div>
      </div>
    </div>`).join('')}
  </div>
</div>`,

  profileSkeleton: () => `
<div class="page container framer-enter" style="max-width:700px">
  <div class="skeleton-card profile-hero">
    <div class="skeleton-box skeleton-avatar" style="width:80px;height:80px"></div>
    <div style="flex:1">
      <div class="skeleton-box skeleton-line w-1-3" style="height:22px"></div>
      <div class="skeleton-box skeleton-line w-1-2" style="height:14px;margin-top:6px"></div>
    </div>
  </div>
  ${views.feedSkeleton()}
</div>`,

  // MODAL DIALOG RENDERER

  confirmModal: (opts) => `
<div class="modal-backdrop" onclick="App.closeConfirmDialog(false)"></div>
<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="modal-title" aria-describedby="modal-desc">
  <div class="modal-header">
    <div class="modal-icon-wrap ${opts.danger ? 'danger' : ''}">
      <i data-lucide="${opts.danger ? 'alert-triangle' : 'help-circle'}" style="width:22px;height:22px"></i>
    </div>
    <h2 id="modal-title" class="modal-title">${h(opts.title || 'Confirm Action')}</h2>
  </div>
  <div id="modal-desc" class="modal-body">
    ${h(opts.message || 'Are you sure you want to proceed?')}
  </div>
  <div class="modal-actions">
    <button class="btn btn-outline" type="button" onclick="App.closeConfirmDialog(false)">${h(opts.cancelText || 'Cancel')}</button>
    <button class="btn ${opts.danger ? 'btn-danger' : 'btn-primary'}" type="button" onclick="App.closeConfirmDialog(true)">${h(opts.confirmText || 'Confirm')}</button>
  </div>
</div>`,

  // AUTH VIEWS

  login: () => `
<div class="auth-page framer-enter">
  <div class="auth-card">
    <div class="auth-brand">
      <h1>MarketMart</h1>
      <p>Social marketplace</p>
    </div>
    <div class="card">
      <form id="login-form" novalidate onsubmit="App.doLogin(event)" aria-describedby="l-error">
        <div class="form-group">
          <label class="form-label" for="l-user">Username or Email</label>
          <input id="l-user" name="username" class="form-control" placeholder="you@example.com"
                 autocomplete="username" autocapitalize="none" spellcheck="false" required
                 aria-required="true" aria-describedby="l-error">
        </div>
        <div class="form-group">
          <label class="form-label" for="l-pass">Password</label>
          <div class="input-with-action">
            <input id="l-pass" name="password" class="form-control" type="password" placeholder="••••••••"
                   autocomplete="current-password" required aria-required="true" aria-describedby="l-error">
            <button type="button" class="input-action-btn" aria-label="Show password" aria-pressed="false"
                    onclick="App.togglePassword('l-pass', this)"><i data-lucide="eye" style="width:18px;height:18px"></i></button>
          </div>
        </div>
        ${errorSlot('l-error')}
        <button id="l-btn" class="btn btn-primary w-full" type="submit">Sign In</button>
      </form>
      <p class="text-center text-sm mt-3" style="color:var(--muted)">
        No account? <button type="button" class="link-inline" onclick="navigate('register')">Create one</button>
        &nbsp;·&nbsp; <button type="button" class="link-inline" onclick="navigate('reset')">Forgot password?</button>
      </p>
    </div>
  </div>
</div>`,

  register: () => `
<div class="auth-page framer-enter">
  <div class="auth-card">
    <div class="auth-brand"><h1>MarketMart</h1><p>Join the community</p></div>
    <div class="card">
      <form id="register-form" novalidate onsubmit="App.doRegister(event)" aria-describedby="r-error">
        <div class="form-group">
          <label class="form-label" for="r-user">Username</label>
          <input id="r-user" name="username" class="form-control" placeholder="cooluser"
                 autocomplete="username" autocapitalize="none" spellcheck="false"
                 minlength="3" maxlength="30" pattern="[A-Za-z0-9_]+"
                 title="3-30 characters: letters, numbers, underscores" required aria-required="true"
                 aria-describedby="r-user-hint r-error">
          <p id="r-user-hint" class="form-hint">3-30 characters, letters/numbers/underscore only.</p>
        </div>
        <div class="form-group">
          <label class="form-label" for="r-email">Email</label>
          <input id="r-email" name="email" class="form-control" type="email" placeholder="you@example.com"
                 autocomplete="email" required aria-required="true" aria-describedby="r-error">
        </div>
        <div class="form-group">
          <label class="form-label" for="r-pass">Password</label>
          <div class="input-with-action">
            <input id="r-pass" name="password" class="form-control" type="password" placeholder="min 8 characters"
                   autocomplete="new-password" minlength="8" required aria-required="true"
                   aria-describedby="r-pass-hint r-error">
            <button type="button" class="input-action-btn" aria-label="Show password" aria-pressed="false"
                    onclick="App.togglePassword('r-pass', this)"><i data-lucide="eye" style="width:18px;height:18px"></i></button>
          </div>
          <p id="r-pass-hint" class="form-hint">At least 8 characters.</p>
        </div>
        <div class="form-group">
          <label class="form-label" for="r-pass-confirm">Confirm Password</label>
          <div class="input-with-action">
            <input id="r-pass-confirm" name="confirm_password" class="form-control" type="password" placeholder="repeat password"
                   autocomplete="new-password" minlength="8" required aria-required="true"
                   aria-describedby="r-pass-confirm-hint r-error">
            <button type="button" class="input-action-btn" aria-label="Show password" aria-pressed="false"
                    onclick="App.togglePassword('r-pass-confirm', this)"><i data-lucide="eye" style="width:18px;height:18px"></i></button>
          </div>
          <p id="r-pass-confirm-hint" class="form-hint">Re-enter password to verify.</p>
        </div>
        ${errorSlot('r-error')}
        <button id="r-btn" class="btn btn-primary w-full" type="submit">Create Account</button>
      </form>
      <p class="text-center text-sm mt-3" style="color:var(--muted)">
        Have an account? <button type="button" class="link-inline" onclick="navigate('login')">Sign in</button>
      </p>
    </div>
  </div>
</div>`,

  reset: () => `
<div class="auth-page framer-enter">
  <div class="auth-card">
    <div class="auth-brand"><h1>MarketMart</h1><p>Reset your password</p></div>
    <div class="card">
      <form id="reset-form" novalidate onsubmit="App.doReset(event)" aria-describedby="rs-error rs-status">
        <div class="form-group">
          <label class="form-label" for="rs-email">Email</label>
          <input id="rs-email" name="email" class="form-control" type="email" placeholder="you@example.com"
                 autocomplete="email" required aria-required="true" aria-describedby="rs-error">
        </div>
        ${errorSlot('rs-error')}
        <div id="rs-status" class="form-status" role="status" aria-live="polite" style="display:none"></div>
        <button id="rs-btn" class="btn btn-primary w-full" type="submit">Send Reset Link</button>
      </form>
      <p class="text-center text-sm mt-3" style="color:var(--muted)">
        <button type="button" class="link-inline" onclick="navigate('login')">&larr; Back to login</button>
      </p>
    </div>
  </div>
</div>`,

  // FEED VIEWS

  feed: (posts, me) => `
<div class="page container framer-enter" style="max-width:680px">
  <section class="card mb-2" style="margin-bottom:1.5rem" aria-label="Create a post">
    <form id="post-form" novalidate onsubmit="App.submitPost(event)" aria-describedby="pf-error">
      <div class="form-group">
        <label class="form-label sr-only" for="pf-desc">What's on your mind?</label>
        <textarea id="pf-desc" name="description" class="form-control" placeholder="What's on your mind?"
                  rows="3" maxlength="2000" required aria-required="true"></textarea>
      </div>
      <div id="pf-img-preview" class="image-preview-card" style="display:none"></div>
      <div style="display:flex;gap:.75rem;align-items:center;margin-top:0.75rem">
        <label class="form-label sr-only" for="pf-img">Attach an image</label>
        <input id="pf-img" name="image" type="file" accept="image/*" class="form-control" style="flex:1"
               aria-label="Attach an image (optional)" onchange="App.handleImagePreview(this, 'pf-img-preview')">
        <button class="btn btn-primary" type="submit" id="pf-btn">Post</button>
      </div>
      ${errorSlot('pf-error')}
    </form>
  </section>
  <section aria-label="Posts" role="feed">
    ${!posts.length ? empty('inbox', 'No posts published yet') : posts.map((p, idx) => views.postCard(p, me, idx)).join('')}
  </section>
</div>`,

  postCard: (p, me, idx = 0) => `
<article class="card post-card mb-2 framer-enter framer-stagger-${Math.min(idx + 1, 4)}" id="pc-${p.id}" style="margin-bottom:1.25rem" aria-labelledby="pc-${p.id}-author">
  <header class="post-header">
    ${avatar(p.author_avatar, p.author_username)}
    <span class="post-author" id="pc-${p.id}-author">
      <button type="button" class="link-inline" onclick="navigate('profile','${h(p.author_username)}')">${h(p.author_username)}</button>
    </span>
    <span class="post-time"><time datetime="${h(p.created_at || '')}">${ago(p.created_at)}</time></span>
    ${me && p.user_id === me.id
      ? `<button class="btn-icon text-danger btn-sm" type="button" onclick="App.deletePost(${p.id})" aria-label="Delete post"><i data-lucide="trash-2" style="width:16px;height:16px"></i></button>`
      : ''}
  </header>
  ${p.image ? `<img src="${h(p.image)}" class="post-img" alt="Image attached to ${h(p.author_username)}'s post">` : ''}
  <p style="font-size:.95rem;line-height:1.55;color:var(--text)">${h(p.description)}</p>
  <div class="post-actions" role="group" aria-label="Post actions">
    <button class="btn-icon${p.liked_by_me ? ' active' : ''}" type="button" id="like-${p.id}"
            aria-pressed="${p.liked_by_me ? 'true' : 'false'}" aria-label="Like this post"
            onclick="App.likePost(${p.id})"><i data-lucide="thumbs-up" style="width:16px;height:16px"></i></button>
    <span class="count" id="lc-${p.id}" aria-label="${p.likes_count} likes">${p.likes_count}</span>
    <button class="btn-icon${p.disliked_by_me ? ' active' : ''}" type="button"
            aria-pressed="${p.disliked_by_me ? 'true' : 'false'}" aria-label="Dislike this post"
            onclick="App.dislikePost(${p.id})"><i data-lucide="thumbs-down" style="width:16px;height:16px"></i></button>
    <span class="count" id="dc-${p.id}" aria-label="${p.dislikes_count} dislikes">${p.dislikes_count}</span>
    <button class="btn-icon" type="button" aria-expanded="false" aria-controls="cb-${p.id}"
            aria-label="Toggle comments, ${p.comments_count} so far" onclick="App.toggleComments(${p.id})">
      <i data-lucide="message-square" style="width:16px;height:16px;margin-right:4px"></i> ${p.comments_count}
    </button>
    <button class="btn btn-outline btn-sm" type="button" style="margin-left:auto" onclick="navigate('messages','${p.user_id}')"><i data-lucide="mail" style="width:14px;height:14px"></i> Message</button>
  </div>
  <div class="comment-box" id="cb-${p.id}" hidden>
    <div id="cmts-${p.id}" style="margin-bottom:.75rem" role="list" aria-label="Comments"></div>
    <form onsubmit="App.addComment(event,${p.id})" style="display:flex;gap:.5rem">
      <label class="form-label sr-only" for="cf-${p.id}">Add a comment</label>
      <input id="cf-${p.id}" name="text" class="form-control" placeholder="Add a comment…" style="flex:1"
             maxlength="500" required aria-required="true">
      <button class="btn btn-primary btn-sm" type="submit">Send</button>
    </form>
  </div>
</article>`,

  // MARKETPLACE VIEWS

  market: (products, me) => `
<div class="page container framer-enter">
  <header style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1.75rem">
    <div>
      <h1 style="font-size:1.6rem;font-weight:800;letter-spacing:-0.02em">Marketplace</h1>
      <p class="text-muted text-sm" style="margin-top:2px">Discover ideas and digital items</p>
    </div>
    <div style="display:flex;gap:.75rem">
      <button class="btn btn-outline btn-sm" type="button" onclick="navigate('myproducts')"><i data-lucide="package" style="width:14px;height:14px"></i> My Products</button>
      <button class="btn btn-primary btn-sm" type="button" onclick="navigate('addproduct')">+ New Product</button>
    </div>
  </header>
  <section aria-label="Products for sale">
    ${!products.length ? empty('shopping-bag', 'No products listed yet') : `<div class="grid grid-2" role="list">${products.map((p, i) => views.productCard(p, me, i)).join('')}</div>`}
  </section>
</div>`,

  productCard: (p, me, idx = 0) => `
<article class="card product-card framer-enter framer-stagger-${Math.min(idx + 1, 4)}" role="listitem" aria-labelledby="prod-${p.id}-name">
  ${p.product_image ? `<img src="${h(p.product_image)}" class="product-img" alt="${h(p.product_name)}">`
      : `<div class="product-img" style="background:var(--surface2);display:flex;align-items:center;justify-content:center" role="img" aria-label="No image available"><i data-lucide="shopping-bag" style="width:48px;height:48px;color:var(--muted)"></i></div>`}
  <div class="product-body">
    <button type="button" class="link-heading" onclick="navigate('product','${p.id}')" id="prod-${p.id}-name">${h(p.product_name)}</button>
    <div style="color:var(--muted);font-size:.88rem;margin-bottom:1rem;line-height:1.4">${h(p.product_description.slice(0, 95))}${p.product_description.length > 95 ? '…' : ''}</div>
    <div style="display:flex;align-items:center;justify-content:space-between;margin-top:auto">
      <span class="price-tag">KES ${h(p.price)}</span>
      ${me && p.user_id !== me.id
      ? `<button class="btn btn-primary btn-sm" type="button" onclick="navigate('pay','${p.id}')">Buy Now</button>`
      : `<div style="display:flex;gap:.5rem">
             <button class="btn btn-outline btn-sm" type="button" onclick="navigate('editproduct','${p.id}')">Edit</button>
             <button class="btn btn-danger btn-sm" type="button" onclick="App.deleteProduct(${p.id})" aria-label="Delete ${h(p.product_name)}">Delete</button>
           </div>`}
    </div>
    <div class="text-sm text-muted mt-3" style="border-top:1px solid var(--border);padding-top:0.5rem">
      by <button type="button" class="link-inline" onclick="navigate('profile','${h(p.seller_username)}')">${h(p.seller_username)}</button>
    </div>
  </div>
</article>`,

  addproduct: () => `
<div class="page container framer-enter" style="max-width:560px">
  <h1 style="font-size:1.4rem;font-weight:800;margin-bottom:1.5rem">+ New Product</h1>
  <div class="card">
    <form id="cp-form" novalidate onsubmit="App.submitProduct(event)" aria-describedby="cp-error">
      <div class="form-group">
        <label class="form-label" for="cp-name">Product Name</label>
        <input id="cp-name" name="product_name" class="form-control" maxlength="120" placeholder="e.g. Minimalist UI Design Kit" required aria-required="true" aria-describedby="cp-error">
      </div>
      <div class="form-group">
        <label class="form-label" for="cp-price">Price (KES)</label>
        <input id="cp-price" name="price" class="form-control" type="number" step="0.01" min="1" placeholder="1000" required
               aria-required="true" inputmode="decimal" aria-describedby="cp-error">
      </div>
      <div class="form-group">
        <label class="form-label" for="cp-desc">Description</label>
        <textarea id="cp-desc" name="product_description" class="form-control" placeholder="Describe what you are selling…" maxlength="1000" required aria-required="true" aria-describedby="cp-error"></textarea>
      </div>
      <div class="form-group">
        <label class="form-label" for="cp-img">Product Image</label>
        <div id="cp-img-preview" class="image-preview-card" style="display:none"></div>
        <input id="cp-img" name="product_image" type="file" accept="image/*" class="form-control" style="margin-top:0.5rem" onchange="App.handleImagePreview(this, 'cp-img-preview')">
      </div>
      ${errorSlot('cp-error')}
      <div style="display:flex;gap:.75rem">
        <button class="btn btn-primary" type="submit" id="cp-btn">Create Product</button>
        <button class="btn btn-outline" type="button" onclick="navigate('market')">Cancel</button>
      </div>
    </form>
  </div>
</div>`,

  editproduct: (p) => `
<div class="page container framer-enter" style="max-width:560px">
  <h1 style="font-size:1.4rem;font-weight:800;margin-bottom:1.5rem">Edit Product</h1>
  <div class="card">
    <form id="ep-form" novalidate onsubmit="App.updateProduct(event,${p.id})" aria-describedby="ep-error">
      <div class="form-group">
        <label class="form-label" for="ep-name">Product Name</label>
        <input id="ep-name" name="product_name" class="form-control" maxlength="120" value="${h(p.product_name)}" required aria-required="true" aria-describedby="ep-error">
      </div>
      <div class="form-group">
        <label class="form-label" for="ep-desc">Description</label>
        <textarea id="ep-desc" name="product_description" class="form-control" maxlength="1000" required aria-required="true" aria-describedby="ep-error">${h(p.product_description)}</textarea>
      </div>
      <div class="form-group">
        <label class="form-label" for="ep-img">New Image (optional)</label>
        ${p.product_image ? `<div class="image-preview-card" style="margin-bottom:0.5rem"><img src="${h(p.product_image)}" alt="Current product image"></div>` : ''}
        <div id="ep-img-preview" class="image-preview-card" style="display:none"></div>
        <input id="ep-img" name="product_image" type="file" accept="image/*" class="form-control" onchange="App.handleImagePreview(this, 'ep-img-preview')">
      </div>
      ${errorSlot('ep-error')}
      <div style="display:flex;gap:.75rem">
        <button class="btn btn-primary" type="submit" id="ep-btn">Save Changes</button>
        <button class="btn btn-outline" type="button" onclick="navigate('myproducts')">Cancel</button>
      </div>
    </form>
  </div>
</div>`,

  myproducts: (products) => `
<div class="page container framer-enter">
  <header style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1.5rem">
    <h1 style="font-size:1.5rem;font-weight:800">My Products</h1>
    <button class="btn btn-primary btn-sm" type="button" onclick="navigate('addproduct')">+ New Product</button>
  </header>
  <section aria-label="Your products">
    ${!products.length ? empty('package', 'You have not listed any products yet.') : `<div class="grid grid-2" role="list">${products.map((p, i) => views.productCard(p, { id: p.user_id }, i)).join('')}</div>`}
  </section>
</div>`,

  // PROFILE VIEWS

  profile: (u, isMe, me) => `
<div class="page container framer-enter" style="max-width:700px">
  <header class="profile-hero">
    ${avatar(u.profile_picture, u.username, '80')}
    <div style="flex:1">
      <h1 style="font-size:1.3rem;font-weight:700">${h(u.username)}</h1>
      <div class="text-muted text-sm">${h(u.email || '')}</div>
      <div style="display:flex;gap:1.5rem;margin-top:.75rem" role="group" aria-label="Profile stats">
        <div class="stat"><div class="stat-value">${u.followers_count || 0}</div><div class="stat-label">Followers</div></div>
        <div class="stat"><div class="stat-value">${u.following_count || 0}</div><div class="stat-label">Following</div></div>
      </div>
    </div>
    ${isMe
      ? `<button class="btn btn-outline btn-sm" type="button" onclick="navigate('editprofile')">Edit Profile</button>`
      : `<button class="btn ${u.is_following ? 'btn-outline' : 'btn-primary'} btn-sm" type="button" id="follow-btn"
                 aria-pressed="${u.is_following ? 'true' : 'false'}" onclick="App.toggleFollow('${h(u.username)}')">
           ${u.is_following ? 'Unfollow' : 'Follow'}
         </button>`}
  </header>
  <section id="profile-posts" aria-label="${h(u.username)}'s posts" aria-live="polite">${views.feedSkeleton()}</section>
</div>`,

  editprofile: (me) => `
<div class="page container framer-enter" style="max-width:520px">
  <h1 style="font-size:1.4rem;font-weight:800;margin-bottom:1.5rem">Edit Profile</h1>
  <div class="card">
    <form id="ep2-form" novalidate onsubmit="App.updateProfile(event)" aria-describedby="ep2-error">
      <div class="form-group">
        <label class="form-label" for="ep2-name">Display Name</label>
        <input id="ep2-name" name="name" class="form-control" maxlength="80" autocomplete="name" value="${h(me.first_name || me.username)}">
      </div>
      <div class="form-group">
        <label class="form-label" for="ep2-email">Email</label>
        <input id="ep2-email" name="email" class="form-control" type="email" autocomplete="email" value="${h(me.email || '')}">
      </div>
      <div class="form-group">
        <label class="form-label" for="avatar-input">Profile Picture</label>
        <div id="avatar-preview" class="image-preview-card" style="display:none"></div>
        <input id="avatar-input" name="avatar" type="file" accept="image/*" class="form-control" style="margin-top:0.5rem" onchange="App.handleImagePreview(this, 'avatar-preview')">
      </div>
      ${errorSlot('ep2-error')}
      <div style="display:flex;gap:.75rem">
        <button id="ep2-btn" class="btn btn-primary" type="submit">Save Changes</button>
        <button class="btn btn-outline" type="button" onclick="navigate('profile','${h(me.username)}')">Cancel</button>
      </div>
    </form>
  </div>
</div>`,

  // PEOPLE & SEARCH

  users: (list, me) => `
<div class="page container framer-enter" style="max-width:700px">
  <h1 style="font-size:1.5rem;font-weight:800;margin-bottom:1.25rem">People</h1>
  <div style="display:flex;gap:.75rem;margin-bottom:1.5rem">
    <label class="form-label sr-only" for="user-search">Search users</label>
    <input id="user-search" class="form-control" type="search" placeholder="Search members by username…"
           aria-label="Search users" oninput="App.searchUsers(this.value)">
  </div>
  <div id="user-list" aria-live="polite">${views.userList(list, me)}</div>
</div>`,

  userList: (list, me) => !list.length ? empty('search', 'No members found matching search') :
    `<div class="grid grid-2" role="list">${list.map((u, i) => `
    <div class="card framer-enter framer-stagger-${Math.min(i + 1, 4)}" style="display:flex;align-items:center;gap:1rem" role="listitem">
      ${avatar(u.profile_picture, u.username, '48')}
      <div style="flex:1">
        <div style="font-weight:700"><button type="button" class="link-inline" onclick="navigate('profile','${h(u.username)}')">${h(u.username)}</button></div>
        <div class="text-sm text-muted">${u.followers_count} followers</div>
      </div>
      ${me && u.id !== me.id
        ? `<button class="btn ${u.is_following ? 'btn-outline' : 'btn-primary'} btn-sm" type="button"
                   aria-pressed="${u.is_following ? 'true' : 'false'}" onclick="App.toggleFollowId('${h(u.username)}',this)">
             ${u.is_following ? 'Unfollow' : 'Follow'}
           </button>` : ''}
    </div>`).join('')}</div>`,

  // MESSAGING VIEWS

  messages: (users, convo, me) => `
<div class="page container framer-enter">
  <h1 style="font-size:1.5rem;font-weight:800;margin-bottom:1.25rem">Messages</h1>
  <div class="msg-layout">
    <nav class="msg-sidebar" aria-label="Conversations">
      <div style="padding:.85rem 1rem;border-bottom:1px solid var(--border)">
        <label class="form-label sr-only" for="dm-search">Search conversations</label>
        <input id="dm-search" class="form-control" type="search" placeholder="Search conversations…"
               aria-label="Search conversations" oninput="App.searchDmUsers(this.value)">
      </div>
      <div id="dm-user-list" role="list">
        ${users.map(u => `<button type="button" class="user-item${convo && convo.other_user && convo.other_user.id === u.id ? ' active' : ''}"
              role="listitem" aria-current="${convo && convo.other_user && convo.other_user.id === u.id ? 'true' : 'false'}"
              onclick="App.openDm(${u.id}, event)">
          <span style="display:flex;align-items:center;gap:.65rem">
            ${avatar(u.profile_picture, u.username, '34')}
            <span style="font-weight:600;font-size:.92rem">${h(u.username)}</span>
          </span>
        </button>`).join('') || '<p class="user-item text-muted text-sm">No active conversations</p>'}
      </div>
    </nav>
    <section class="msg-thread" id="msg-thread" aria-live="polite" aria-label="Conversation">
      ${convo ? views.dmThread(convo, me) : empty('message-square', 'Select a contact to begin messaging')}
    </section>
  </div>
</div>`,

  dmThread: (convo, me) => `
  <header style="padding:0.85rem 1.25rem;border-bottom:1px solid var(--border);font-weight:700;display:flex;align-items:center;gap:0.75rem">
    ${avatar(convo.other_user.profile_picture, convo.other_user.username, '32')}
    <span>${h(convo.other_user.username)}</span>
  </header>
  <div class="msg-thread-body" id="msg-body" role="log" aria-label="Message history" aria-live="polite">
    ${convo.messages.map(m => `<div class="bubble ${m.sender_id === me.id ? 'mine' : 'theirs'}">${h(m.content)}</div>`).join('')}
  </div>
  <form class="msg-form" onsubmit="App.sendDm(event,${convo.other_user.id})">
    <label class="form-label sr-only" for="dm-input">Message ${h(convo.other_user.username)}</label>
    <input id="dm-input" name="content" class="form-control" placeholder="Type a message…" autocomplete="off" required aria-required="true">
    <button class="btn btn-primary" type="submit">Send</button>
  </form>`,

  // PAYMENTS & TRANSACTIONS

  payments: (data, seller) => `
<div class="page container framer-enter">
  <h1 style="font-size:1.5rem;font-weight:800;margin-bottom:1.5rem">Payments</h1>
  ${seller ? `
  <div class="grid grid-2" style="margin-bottom:1.5rem;grid-template-columns:repeat(auto-fill,minmax(220px,1fr))" role="group" aria-label="Account balance">
    <div class="stat-card balance-card">
      <div style="font-size:.85rem;opacity:.85;font-weight:500">M-Pesa Account Balance</div>
      <div style="font-size:2rem;font-weight:800;margin-top:0.2rem">KES ${h(seller.balance)}</div>
    </div>
  </div>` : ''}
  <div class="card">
    <div style="display:flex;gap:.75rem;margin-bottom:1.25rem">
      <label class="form-label sr-only" for="pay-search">Search transactions</label>
      <input id="pay-search" class="form-control" type="search" placeholder="Search by phone, receipt or name…"
             aria-label="Search transactions" oninput="App.searchPayments(this.value)">
    </div>
    <div class="table-wrap">
      <table>
        <caption class="sr-only">Transaction history</caption>
        <thead><tr>
          <th scope="col">Date</th><th scope="col">Receipt</th><th scope="col">Phone</th>
          <th scope="col">Name</th><th scope="col">Amount</th><th scope="col">Status</th>
        </tr></thead>
        <tbody id="pay-tbody">${views.payRows(data.payments || [])}</tbody>
      </table>
    </div>
    <nav style="display:flex;gap:.5rem;justify-content:center;margin-top:1.25rem" id="pay-pages" aria-label="Transaction pages">
      ${Array.from({ length: data.total_pages || 1 }, (_, i) => `<button class="btn btn-sm ${(data.current_page || 1) === i + 1 ? 'btn-primary' : 'btn-outline'}"
          type="button" aria-current="${(data.current_page || 1) === i + 1 ? 'page' : 'false'}"
          onclick="App.loadPage(${i + 1})">${i + 1}</button>`).join('')}
    </nav>
  </div>
</div>`,

  payRows: rows => !rows.length
    ? `<tr><td colspan="6" class="text-center text-muted" style="padding:2.5rem 1rem">No transactions recorded</td></tr>`
    : rows.map(t => `<tr>
      <td>${t.transaction_date || t.date_created?.slice(0, 10) || '—'}</td>
      <td><code style="font-size:.82rem;background:rgba(255,255,255,0.06);padding:0.15rem 0.4rem;border-radius:0.25rem">${h(t.mpesa_receipt_number || '—')}</code></td>
      <td>${h(t.phone_number)}</td><td>${h(t.name || '—')}</td>
      <td style="font-weight:700;color:var(--yellow)">KES ${h(t.amount)}</td><td>${badge(t.status)}</td>
    </tr>`).join(''),

  pay: (d) => `
<div class="page container framer-enter" style="max-width:480px">
  <div class="card" style="padding:0;overflow:hidden">
    <div style="background:var(--primary-g);padding:1.75rem 1.5rem 1.25rem;color:#090705">
      <div style="opacity:0.85;font-size:0.85rem;font-weight:600">M-Pesa Express Checkout</div>
      <div style="font-size:1.3rem;font-weight:800;margin-top:0.2rem">${h(d.product.name)}</div>
      <div style="font-size:1.75rem;font-weight:800;margin-top:0.3rem">KES ${h(d.product.price)}</div>
    </div>
    <div style="padding:1.5rem">
      ${!d.has_seller_account ? `<div class="form-error" role="alert">Seller has not linked an M-Pesa account yet.</div>` : `
      <form id="pay-form" novalidate onsubmit="App.submitPay(event,${d.product.id},${d.product.price})" aria-describedby="pay-error">
        <div class="form-group">
          <label class="form-label" for="pay-phone">M-Pesa Phone Number</label>
          <input id="pay-phone" name="phone" class="form-control" type="tel" inputmode="numeric"
                 placeholder="254712345678" pattern="254[0-9]{9}" title="Format: 254712345678"
                 autocomplete="tel" required aria-required="true" aria-describedby="pay-error">
          <p class="form-hint">Format: 254XXXXXXXXX</p>
        </div>
        <div class="form-group">
          <label class="form-label" for="pay-name">Your Name</label>
          <input id="pay-name" name="name" class="form-control" autocomplete="name" value="${h(d.prefill.name)}" required aria-required="true" aria-describedby="pay-error">
        </div>
        <div class="form-group">
          <label class="form-label" for="pay-email">Your Email</label>
          <input id="pay-email" name="email" class="form-control" type="email" autocomplete="email" value="${h(d.prefill.email)}" required aria-required="true" aria-describedby="pay-error">
        </div>
        ${errorSlot('pay-error')}
        <button class="btn btn-primary w-full" id="pay-btn" type="submit">Pay KES ${h(d.product.price)}</button>
      </form>`}
    </div>
  </div>
</div>`,

  waiting: (txnId) => `
<div class="waiting-page framer-enter" role="status" aria-live="polite">
  <div class="waiting-ring" aria-hidden="true"></div>
  <div style="font-size:1.3rem;font-weight:800">Waiting for M-Pesa Authorization…</div>
  <div style="color:var(--muted);max-width:320px;line-height:1.5">A prompt has been sent to your phone. Enter your M-Pesa PIN to complete the transaction.</div>
  <div id="wait-status" class="form-status" style="margin-top:1rem">Processing transaction request…</div>
</div>`,

};

window.views = views;
window.h = h;
window.spinner = spinner;
window.empty = empty;
window.ago = ago;