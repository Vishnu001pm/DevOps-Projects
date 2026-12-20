const API = "/api";
const state = { user: null, foods: [], categories: [], cart: new Map(), category: "" };
const $ = (id) => document.getElementById(id);
const money = (n) => `₹${Number(n).toFixed(2)}`;
const escapeHtml = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function getCookie(name) {
  const hit = document.cookie.split("; ").find(c => c.startsWith(name + "="));
  return hit ? decodeURIComponent(hit.slice(name.length + 1)) : "";
}
// Collect every message from DRF error bodies like {"items":[{"quantity":["..."]}]}.
const flatten = (v) => Array.isArray(v) ? v.flatMap(flatten) : (v && typeof v === "object") ? Object.values(v).flatMap(flatten) : [String(v)];
async function api(path, options={}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = {"Content-Type":"application/json", ...(options.headers || {})};
  // Django rejects session-authenticated POST/PATCH/DELETE without the CSRF token.
  if (!["GET","HEAD","OPTIONS"].includes(method)) headers["X-CSRFToken"] = getCookie("csrftoken");
  const response = await fetch(`${API}${path}`, {...options, headers, credentials: "same-origin"});
  const data = response.status === 204 ? null : await response.json().catch(()=>({detail:"Unexpected server response"}));
  if (!response.ok) throw new Error(data?.detail || flatten(data).join(" ") || "Request failed");
  return data;
}
function toast(message) { const el=$("toast"); el.textContent=message; el.classList.add("show"); setTimeout(()=>el.classList.remove("show"),2600); }
function showModal(html) { $("modal-content").innerHTML=html; $("modal-backdrop").classList.remove("hidden"); }
function closeModal() { $("modal-backdrop").classList.add("hidden"); }
function updateCartDock() {
  const count=[...state.cart.values()].reduce((a,x)=>a+x.quantity,0);
  const total=[...state.cart.values()].reduce((a,x)=>a+x.price*x.quantity,0);
  $("cart-count").textContent=count;
  $("cart-label").textContent=count ? `${count} item${count===1?"":"s"} in your basket` : "Your basket is empty";
  $("checkout-open").textContent=`View basket · ${money(total)}`;
  $("checkout-open").disabled=!count;
}
async function loadMenu() {
  try {
    [state.categories,state.foods]=await Promise.all([api("/categories/"),api("/foods/")]);
    $("categories").innerHTML='<button class="filter active" data-category="">All dishes</button>'+state.categories.map(c=>`<button class="filter" data-category="${c.id}">${escapeHtml(c.name)}</button>`).join("");
    renderFoods();
  } catch(e) { $("food-grid").innerHTML=`<p class="muted">Could not load the menu: ${escapeHtml(e.message)}. Add menu items through Django admin.</p>`; }
}
function renderFoods() {
  const foods=state.foods.filter(f=>!state.category||String(f.category)===String(state.category));
  $("food-grid").innerHTML=foods.length?foods.map(f=>`<article class="food-card">
    <img src="${escapeHtml(f.image || 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=700')}" alt="${escapeHtml(f.name)}" loading="lazy">
    <div class="food-card-body"><div class="food-top"><h3>${escapeHtml(f.name)}</h3><span class="price">${money(f.price)}</span></div>
    <p>${escapeHtml(f.description || f.category_name || "Freshly prepared in our kitchen.")}</p>
    <button class="add-button" data-add="${f.id}">＋ Add to basket</button></div></article>`).join(""):'<p class="muted">No dishes in this category yet.</p>';
}
function openAuth(mode) {
  const register=mode==="register";
  showModal(`<h2>${register?"Create your account":"Welcome back"}</h2>
    <form id="auth-form">${register?'<div class="field"><label>Email</label><input name="email" type="email" required></div>':''}
    <div class="field"><label>Username</label><input name="username" required autocomplete="username"></div>
    <div class="field"><label>Password</label><input name="password" type="password" minlength="8" required autocomplete="${register?"new-password":"current-password"}"></div>
    <button class="button">${register?"Create account":"Log in"}</button></form>`);
  $("auth-form").onsubmit=async e=>{e.preventDefault();const body=Object.fromEntries(new FormData(e.target));
    try {if(register){await api("/auth/register/",{method:"POST",body:JSON.stringify(body)});toast("Account created. Please log in.");openAuth("login");}
      else {state.user=await api("/auth/login/",{method:"POST",body:JSON.stringify(body)});closeModal();renderAccount();toast("Welcome back!");loadOrders();}}
    catch(err){toast(err.message);}
  };
}
function renderAccount() {
  $("account-area").innerHTML=state.user?`<span style="align-self:center;font-size:12px">Hi, ${escapeHtml(state.user.username)}</span><button class="button button-light" id="logout-button">Log out</button>`:'<button class="button button-light" id="login-open">Log in</button><button class="button" id="register-open">Sign up</button>';
}
function openCart() {
  if(!state.cart.size){closeModal();return;}  // basket emptied while the modal was open
  const lines=[...state.cart.values()];
  const subtotal=lines.reduce((s,x)=>s+x.price*x.quantity,0), fee=subtotal<500?40:0;
  showModal(`<h2>Your basket</h2><div id="cart-lines">${lines.map(x=>`<div class="cart-line"><div><strong>${escapeHtml(x.name)}</strong><br><small>${money(x.price)} each</small></div><div class="qty"><button data-dec="${x.id}">−</button>${x.quantity}<button data-inc="${x.id}">+</button></div></div>`).join("")}</div>
    <div class="cart-line"><span>Subtotal</span><strong>${money(subtotal)}</strong></div><div class="cart-line"><span>Delivery</span><strong>${fee?money(fee):"Free"}</strong></div><div class="total-line"><span>Total</span><span>${money(subtotal+fee)}</span></div>
    <button class="button" id="go-checkout">Continue to checkout</button>`);
}
function openCheckout() {
  if(!state.user){closeModal();openAuth("login");toast("Log in before placing an order.");return;}
  const lines=[...state.cart.values()], subtotal=lines.reduce((s,x)=>s+x.price*x.quantity,0), fee=subtotal<500?40:0;
  showModal(`<h2>Delivery details</h2><form id="checkout-form">
    <div class="field"><label>Delivery address</label><textarea name="delivery_address" required placeholder="House, street, area and PIN code"></textarea></div>
    <div class="field"><label>Phone number</label><input name="phone" required pattern="[0-9+() -]{7,25}"></div>
    <div class="field"><label>Payment method</label><select name="payment_method"><option value="COD">Cash on delivery</option><option value="DEMO">Demo payment (no real charge)</option></select></div>
    <div class="field"><label>Order notes (optional)</label><input name="notes" placeholder="Any special instructions"></div>
    <div class="total-line"><span>Order total</span><span>${money(subtotal+fee)}</span></div><button class="button">Place order</button></form>`);
  $("checkout-form").onsubmit=async e=>{e.preventDefault();const form=Object.fromEntries(new FormData(e.target));form.items=lines.map(x=>({food_item_id:x.id,quantity:x.quantity}));
    try{const order=await api("/orders/",{method:"POST",body:JSON.stringify(form)});state.cart.clear();updateCartDock();closeModal();toast(`Order #${order.id} placed successfully!`);loadOrders();}
    catch(err){toast(err.message);}
  };
}
async function loadOrders() {
  if(!state.user){$("orders-list").innerHTML='<p class="muted">Log in to see your orders.</p>';return;}
  try{const orders=await api("/orders/mine/");$("orders-list").innerHTML=orders.length?orders.map(o=>`<div class="order-row"><div><strong>Order #${o.id}</strong><span class="muted">${new Date(o.created_at).toLocaleString()} · ${o.items.length} item(s) · ${money(o.total)}</span></div><span class="status">${escapeHtml(o.status.replaceAll("_"," "))}</span></div>`).join(""):'<p class="muted">You have not placed an order yet.</p>';}
  catch(e){$("orders-list").innerHTML=`<p class="muted">${escapeHtml(e.message)}</p>`;}
}
document.addEventListener("click",e=>{
  const add=e.target.closest("[data-add]");if(add){const f=state.foods.find(x=>x.id===Number(add.dataset.add));const item=state.cart.get(f.id)||{id:f.id,name:f.name,price:Number(f.price),quantity:0};item.quantity++;state.cart.set(f.id,item);updateCartDock();toast(`${f.name} added to basket`);}
  const filter=e.target.closest("[data-category]");if(filter){state.category=filter.dataset.category;document.querySelectorAll(".filter").forEach(b=>b.classList.toggle("active",b===filter));renderFoods();}
  const inc=e.target.closest("[data-inc]");if(inc){const item=state.cart.get(Number(inc.dataset.inc));if(item){item.quantity++;}openCart();updateCartDock();}
  const dec=e.target.closest("[data-dec]");if(dec){const item=state.cart.get(Number(dec.dataset.dec));if(item){item.quantity--;if(item.quantity<=0)state.cart.delete(item.id);}openCart();updateCartDock();}
});
$("checkout-open").onclick=openCart;$("modal-close").onclick=closeModal;$("modal-backdrop").onclick=e=>{if(e.target.id==="modal-backdrop")closeModal();};
$("modal-content").addEventListener("click",e=>{if(e.target.id==="go-checkout")openCheckout();});
$("refresh-orders").onclick=loadOrders;
// renderAccount() rebuilds these buttons, so handle their clicks by delegation on the container.
$("account-area").addEventListener("click",async e=>{
  if(e.target.id==="login-open"){openAuth("login");return;}
  if(e.target.id==="register-open"){openAuth("register");return;}
  if(e.target.id==="logout-button"){
    try{await api("/auth/logout/",{method:"POST"});state.user=null;renderAccount();loadOrders();toast("Logged out.");}
    catch(err){toast(err.message);}
  }
});
(async()=>{try{const me=await api("/auth/me/");if(me.authenticated)state.user=me;}catch{}renderAccount();await loadMenu();loadOrders();updateCartDock();})();
