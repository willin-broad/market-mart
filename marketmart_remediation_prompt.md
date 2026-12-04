# MarketMart — Remediation & Site-Completion Prompt

Paste this into your IDE's AI assistant (Claude Code, Cursor, etc.) as the task brief.
It has three parts: (1) fix every known vulnerability with real, tested solutions,
(2) bring the codebase to a consistent, professional Python standard, (3) add the
missing pages and SEO/UX infrastructure.

Work through this in order. Do not skip to Part 3 with Part 1 unresolved — several
of the new pages (thank-you, FAQ) depend on the payment/identity fixes being in
place first.

---

## Part 1 — Vulnerability Remediation

For **each** item below, do not just patch the symptom. Provide:

1. **Root cause** — why the bug exists (one or two sentences).
2. **Fix design** — the approach, and why it's correct for this codebase specifically
   (not just "the standard way to do X").
3. **Implementation** — the actual code change, including any schema/migration change.
4. **Test coverage** — a new or updated test in `tests/` that fails before the fix
   and passes after.
5. **Blast radius check** — list every other file/route that touches the same model
   or assumption, so nothing else silently breaks.

Do not mark an item done until all five are satisfied. If two items conflict
(e.g. fixing #2 changes the shape used by #4), say so explicitly and resolve the
order yourself.

### Critical blockers

1. **Payment amount is client-controlled.** `amount` is currently taken from the
   buyer's request body and forwarded to M-Pesa. Enforce the amount server-side from
   the product's stored price at the moment of STK Push initiation; reject the
   request if the client sends a mismatched amount rather than silently overriding it.
2. **`Transaction` has no `buyer_id`.** Add the column, backfill it correctly for any
   existing rows if possible, and update every code path that currently infers or
   omits the buyer (order history, refund destination, review validation, buyer
   analytics, buyer-side authorization).
3. **Refunds don't credit the buyer.** Remove the `# TODO` stub in the admin refund
   path and implement an actual wallet credit to the buyer, guarded so a transaction
   cannot be refunded twice (idempotent).
4. **`GET /api/payments/{transaction_id}/status` has no ownership check.** Restrict
   it to the transaction's buyer, seller, or an admin. Return 403/404 (your choice,
   but be consistent) for anyone else.
5. **Frontend/API contract mismatch.** The backend now returns paginated envelopes
   (`{"products": [...], "total": ..., "page": ..., "total_pages": ...}`) for product
   and user lists; `staticfiles/app.js` / `views.js` still treat the response as a
   raw array, and `tests/test_marketplace.py` / `tests/test_users.py` assert the old
   shape. Fix the **consumers** to match the backend contract — do not revert the
   API — and update the tests to assert on the envelope.
6. **Uploads accept unsafe filenames with no validation.** Generate server-side
   filenames (never trust the client's), and validate MIME type, file extension, and
   size before writing to disk. Apply this uniformly to product images, post images,
   review images, and avatars — don't fix it in one router and leave the others.
7. **`.env` is tracked in git.** Remove it from tracking, add it to `.gitignore`,
   scrub it from git history, and flag that any real credentials in it must be
   rotated (you can't rotate them yourself — just flag it clearly in your output).
8. **Deployment script is hardcoded to a developer machine path.** Rewrite it to be
   environment-driven (env vars or a config file), with no absolute paths specific
   to one machine.
9. **Auth cookie uses `secure=False` unconditionally; no HTTPS enforcement.** Make
   `secure` conditional on environment (true in production), and document/enforce
   HTTPS in the production deployment path.
10. **Review ownership isn't validated.** `reviewee_id` is currently accepted from
    the client, and `transaction_id` isn't checked against the product or the
    current user's participation in it. Validate that the current user was actually
    the buyer (or seller) on that specific transaction, for that specific product,
    before allowing a review.

### Secondary but real (fix after the above)

- Password reset tokens are stored in-memory with no expiry — move to
  a persisted, expiring token store.
- No rate limiting on login, password reset, uploads, or payment initiation.
- `pending_reports` in admin stats is hard-coded to `0` — compute it for real.
- `ALLOWED_HOSTS` is configured but never enforced — wire up
  `TrustedHostMiddleware`.
- Product status/quantity isn't updated after a successful purchase, and multiple
  buyers can initiate payment for the same product — add a reservation or
  status-lock step.

---

## Part 2 — Python Coding Standard ("industrial", not AI-generated)

Apply this standard to every file you touch in this task, and use it going forward.
The bar is: a senior engineer reviewing a PR should see no tells that this was
AI-assisted.

- **Formatting**: `black` + `isort` + `ruff` clean, no exceptions. Run them, don't
  eyeball it.
- **Typing**: full type hints on every function signature (params and return type).
  No `Any` unless genuinely justified in a comment.
- **Validation boundary**: every request/response is a Pydantic schema — no raw
  dicts passed around as if they were validated data.
- **No filler docstrings.** A docstring is only added when it explains *why*, not
  what — `"""Get user by id."""` on `get_user(id)` is noise; delete it rather than
  write it.
- **No filler comments.** Delete anything like `# import necessary modules`,
  `# initialize variables`, or a comment that just restates the line below it.
- **No premature abstraction.** Don't introduce a factory, interface, or strategy
  pattern for something that has exactly one implementation and no near-term second
  one. Plain functions and simple classes are correct here.
- **Consistent error handling**: define a small set of custom exceptions
  (`NotFoundError`, `ForbiddenError`, `ConflictError`, etc.) and one FastAPI
  exception handler per type — not `raise HTTPException(...)` scattered ad hoc with
  inconsistent status codes and messages across routers.
- **Dependency injection**: DB sessions, the current user, and config all come
  through `Depends(...)`. No module-level global state, no re-importing a session
  inside a function body.
- **Naming**: no `data`, `obj`, `temp`, `res` as variable names where a real noun is
  available. Name things after what they are in this domain (`listing`, `buyer`,
  `stk_response`), not after their type.
- **Logging, not print.** Use the standard `logging` module with a module-level
  logger; no bare `print()` left in application code.
- **One place for commit/rollback logic per request lifecycle** — don't scatter
  `db.commit()` calls with inconsistent rollback handling across a route.
- **Delete dead code.** No commented-out blocks "just in case," no unused imports,
  no orphaned functions nothing calls.
- **Every schema change ships with an Alembic migration**, checked in alongside the
  code change that needs it — never a manual `ALTER TABLE` note in a comment.

---

## Part 3 — New Pages & Site Infrastructure

Build all of the following. Each one has a specific bar to hit — don't treat this
as a checklist to stub out.

### Design directive (read this before building any page)

Do not default to the visual patterns that make a page look AI-generated:
- No cream background + terracotta accent, and no near-black + single neon-accent
  default palette.
- No "SaaS card kit" — identical rounded cards with the same soft drop-shadow and a
  gradient wash as decoration.
- No tracked-out ALL-CAPS eyebrow labels above headings, no "WORD — fragment" labels
  with a spaced em dash, no arrow (→) tacked onto every link and button.
- Ground every page's visual choices in what MarketMart actually is — a peer-to-peer
  marketplace with M-Pesa payments — not a generic template.
- Pick one deliberate design moment per page (the hero on the home page, the
  illustration on the 404) and keep everything else disciplined and quiet around it.
- Real copy, not lorem ipsum or generic SaaS phrasing. Write it in MarketMart's
  actual voice, for MarketMart's actual users.
- Every page: responsive to mobile, visible keyboard focus states, single `<h1>`
  per page with a logical heading hierarchy underneath it (see below).

### The pages

1. **Custom 404 page** — in the spirit of Cloudflare's well-known friendly error
   pages (build an original design, not a literal copy): clear "page not found"
   messaging, a way back to the home page and the marketplace search, and a search
   box so a lost visitor can actually find what they wanted instead of bouncing.
2. **Thank-you page** — shown after a successful purchase or signup. Confirms what
   just happened, shows the order/transaction reference, and states what happens
   next (this depends on the payment/buyer_id fixes in Part 1 being done first, so
   the page has real data to show).
3. **Schema markup (JSON-LD)** — `Product` schema on every listing page,
   `Organization` schema on the home page, `BreadcrumbList` schema wherever
   breadcrumbs render, `FAQPage` schema on the FAQ page.
4. **Home page** — a real landing page: hero, a clear statement of what MarketMart
   is and who it's for, featured/trending listings, category entry points, and a
   path into the marketplace. Not just a redirect to the feed.
5. **Internal links** — related-listing links on product pages, category
   cross-links, and a real footer nav (About, FAQ, Privacy Policy, Contact) so
   search engines and users can traverse the site without relying only on search.
6. **Breadcrumbs** — `Home > Category > Product` on listing pages, wired to the
   `BreadcrumbList` schema above, not just decorative text.
7. **Response time promise** — a short, honest support SLA statement (e.g. "We
   reply within 24 hours") surfaced on the thank-you page, the FAQ page, and any
   contact/support page. Pick a number you can actually stand behind operationally.
8. **FAQ section** — an accordion-style FAQ page covering the real questions a
   MarketMart buyer/seller would have (payments, refunds, how escrow works, how to
   list an item), wired to `FAQPage` schema.
9. **`robots.txt`** — sensible allow/disallow rules (don't index admin routes, API
   internals, or checkout-in-progress states) and a reference to the sitemap.
10. **Unique page titles** — a per-route `<title>` template, not one static title
    reused everywhere. Product pages should include the product name; category
    pages the category name.
11. **Meta descriptions** — a unique, accurate description per page type
    (~150–160 characters), not a single site-wide description repeated everywhere.
12. **Social share image (Open Graph)** — an `og:image` (and `twitter:card`) per
    page type — a real listing photo for product pages, a branded default for
    static pages like the home page and FAQ.
13. **Alt text on images** — enforce this at the component level (the `<img>`
    wrapper should require an `alt` prop, not default to `""`), with real
    descriptive text — not `"product image"` repeated on every listing.
14. **Privacy policy page** — a real page, structured with clear sections (what
    data is collected, how M-Pesa payment data is handled, how to request deletion),
    written for the jurisdictions MarketMart actually operates in.
15. **Sitemap (`sitemap.xml`)** — generated dynamically so it includes current
    product listings, not just static pages, and kept in sync as listings are
    added/removed.
16. **Header hierarchy** — audit every page for exactly one `<h1>`, no skipped
    heading levels (`h2` straight to `h4`), and headings that reflect actual content
    structure rather than being chosen for font size.

---

## Definition of done

- Every item in Part 1 has passing tests that specifically cover the vulnerability,
  not just the happy path.
- `black`, `isort`, and `ruff` all pass clean on every file touched.
- Every new page in Part 3 has: a unique `<title>`, a unique meta description, an
  OG image, correct heading hierarchy, and no AI-slop visual patterns per the
  design directive.
- `robots.txt` and `sitemap.xml` are live and correct.
- Full test suite is green, including the previously-failing marketplace/user list
  tests.
