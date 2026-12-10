const API = "/api";
let accessToken = localStorage.getItem("warehouse_access");
let refreshToken = localStorage.getItem("warehouse_refresh");
let productsCache = [];
let categoriesCache = [];
let toastTimer;

const $ = (id) => document.getElementById(id);
const money = (value) => new Intl.NumberFormat("en-IN", {style:"currency",currency:"INR",maximumFractionDigits:2}).format(Number(value || 0));
const dateTime = (value) => new Date(value).toLocaleString("en-IN", {day:"2-digit",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit"});

async function api(path, options = {}, retry = true) {
  const headers = {"Content-Type":"application/json", ...(options.headers || {})};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let response = await fetch(`${API}${path}`, {...options, headers});
  if (response.status === 401 && refreshToken && retry && !path.includes("/auth/")) {
    const refreshed = await fetch(`${API}/auth/token/refresh/`, {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({refresh:refreshToken})
    });
    if (refreshed.ok) {
      const tokens = await refreshed.json();
      accessToken = tokens.access;
      localStorage.setItem("warehouse_access", accessToken);
      return api(path, options, false);
    }
    logout();
  }
  const data = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = data.detail || Object.values(data).flat().join(" ") || `Request failed (${response.status})`;
    throw new Error(message);
  }
  return data;
}

function showToast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), 2600);
}
function setAuthenticated(value) {
  $("loginView").classList.toggle("hidden", value);
  $("appView").classList.toggle("hidden", !value);
}
function logout() {
  accessToken = refreshToken = null;
  localStorage.removeItem("warehouse_access");
  localStorage.removeItem("warehouse_refresh");
  setAuthenticated(false);
}
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
}

$("loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("loginError").textContent = "";
  try {
    const response = await fetch(`${API}/auth/token/`, {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({username:$("username").value,password:$("password").value})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Invalid username or password.");
    accessToken = data.access; refreshToken = data.refresh;
    localStorage.setItem("warehouse_access", accessToken);
    localStorage.setItem("warehouse_refresh", refreshToken);
    await startApp();
  } catch (error) { $("loginError").textContent = error.message; }
});

async function startApp() {
  try {
    setAuthenticated(true);
    $("todayDate").textContent = new Date().toLocaleDateString("en-IN",{weekday:"short",day:"numeric",month:"short",year:"numeric"});
    await Promise.all([loadDashboard(), loadProducts(), loadCategories(), loadMovements()]);
  } catch (error) {
    if (error.message.includes("401")) logout();
    else showToast(error.message);
  }
}

function navigate(page) {
  ["overview","products","movements"].forEach(name => {
    $(`${name}Page`).classList.toggle("hidden", name !== page);
    document.querySelector(`[data-page="${name}"]`).classList.toggle("active", name === page);
  });
  $("pageName").textContent = page === "overview" ? "Overview" : page === "products" ? "Products" : "Stock movements";
}
document.querySelectorAll("[data-page]").forEach(button => button.addEventListener("click", () => navigate(button.dataset.page)));
document.querySelectorAll("[data-goto]").forEach(button => button.addEventListener("click", () => navigate(button.dataset.goto)));
$("logoutBtn").addEventListener("click", logout);

async function loadDashboard() {
  const data = await api("/dashboard/");
  $("metricProducts").textContent = data.total_products;
  $("metricLow").textContent = data.low_stock;
  $("metricOut").textContent = data.out_of_stock;
  $("metricValue").textContent = money(data.inventory_value);
  $("attentionCount").textContent = data.low_stock + data.out_of_stock;
  const recent = data.recent_movements;
  $("recentMovements").innerHTML = recent.length ? recent.map(m => `
    <div class="activity-row">
      <div class="activity-icon ${m.movement_type.toLowerCase()}">${m.movement_type === "IN" ? "↓" : "↑"}</div>
      <div class="activity-info"><strong>${escapeHtml(m.product_name)}</strong><small>${escapeHtml(m.sku)} · ${dateTime(m.created_at)}</small></div>
      <span class="activity-qty ${m.movement_type.toLowerCase()}">${m.movement_type === "IN" ? "+" : "−"}${m.quantity}</span>
    </div>`).join("") : '<div class="empty">No stock activity yet.</div>';
  const attention = productsCache.filter(p => p.quantity <= p.reorder_level).slice(0,5);
  $("attentionList").innerHTML = attention.length ? attention.map(p => `
    <div class="attention-row"><div><strong>${escapeHtml(p.name)}</strong><small>${escapeHtml(p.sku)} · Reorder at ${p.reorder_level}</small></div><span class="attention-qty">${p.quantity} left</span></div>`).join("") : '<div class="empty">All products are above reorder level.</div>';
}

async function loadProducts() {
  const data = await api("/products/");
  productsCache = data.results || data;
  renderProducts();
}
function renderProducts() {
  const search = $("productSearch").value.toLowerCase();
  const stock = $("stockFilter").value;
  let list = productsCache.filter(p => {
    const matches = `${p.name} ${p.sku}`.toLowerCase().includes(search);
    const stockMatches = !stock || (stock === "low" ? p.quantity > 0 && p.quantity <= p.reorder_level : p.quantity === 0);
    return matches && stockMatches;
  });
  $("productsBody").innerHTML = list.length ? list.map(p => {
    const state = p.quantity === 0 ? "out" : p.quantity <= p.reorder_level ? "low" : "in";
    const label = state === "out" ? "Out of stock" : state === "low" ? "Low stock" : "In stock";
    return `<tr>
      <td class="product-cell">${escapeHtml(p.name)}<small>${escapeHtml(p.description || "—")}</small></td>
      <td>${escapeHtml(p.sku)}</td><td>${escapeHtml(p.category_name)}</td>
      <td>${money(p.unit_price)}</td><td><strong>${p.quantity}</strong></td>
      <td><span class="status ${state}">${label}</span></td>
      <td><div class="row-actions"><button class="mini-btn" data-stock="${p.id}">Adjust</button><button class="mini-btn" data-edit="${p.id}">Edit</button></div></td>
    </tr>`;
  }).join("") : '<tr><td colspan="7" class="empty">No products found. Add your first product.</td></tr>';
  document.querySelectorAll("[data-stock]").forEach(b => b.addEventListener("click", () => openStock(b.dataset.stock)));
  document.querySelectorAll("[data-edit]").forEach(b => b.addEventListener("click", () => openProduct(b.dataset.edit)));
}
$("productSearch").addEventListener("input", renderProducts);
$("stockFilter").addEventListener("change", renderProducts);

async function loadCategories() {
  const data = await api("/categories/");
  categoriesCache = data.results || data;
  $("productCategory").innerHTML = categoriesCache.map(c => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join("");
  if (!categoriesCache.length) $("productCategory").innerHTML = '<option value="">Create a category first</option>';
}
async function loadMovements() {
  const data = await api("/movements/");
  const movements = data.results || data;
  $("movementsBody").innerHTML = movements.length ? movements.map(m => `
    <tr><td>${escapeHtml(m.product_name)}</td><td>${escapeHtml(m.sku)}</td>
    <td><span class="status ${m.movement_type.toLowerCase()}">${m.movement_type === "IN" ? "Stock in" : "Stock out"}</span></td>
    <td><strong>${m.quantity}</strong></td><td>${escapeHtml(m.notes || "—")}</td>
    <td>${escapeHtml(m.performed_by_name || "—")}</td><td>${dateTime(m.created_at)}</td></tr>`).join("") : '<tr><td colspan="7" class="empty">No movements recorded yet.</td></tr>';
}

function openProduct(id = null) {
  $("productForm").reset(); $("productError").textContent = "";
  $("productId").value = "";
  $("productReorder").value = 5;
  if (id) {
    const p = productsCache.find(item => item.id === Number(id));
    if (!p) return;
    $("productDialogTitle").textContent = "Edit product";
    $("productId").value = p.id;
    $("productName").value = p.name; $("productSku").value = p.sku;
    $("productCategory").value = p.category; $("productPrice").value = p.unit_price;
    $("productQuantity").value = p.quantity; $("productReorder").value = p.reorder_level;
    $("productDescription").value = p.description;
  } else $("productDialogTitle").textContent = "Add product";
  $("productDialog").showModal();
}
$("addProductBtn").addEventListener("click", () => openProduct());
$("topAddBtn").addEventListener("click", () => openProduct());
$("productForm").addEventListener("submit", async event => {
  event.preventDefault(); $("productError").textContent = "";
  const id = $("productId").value;
  const payload = {
    name:$("productName").value.trim(), sku:$("productSku").value.trim(),
    category:Number($("productCategory").value), unit_price:$("productPrice").value,
    quantity:Number($("productQuantity").value), reorder_level:Number($("productReorder").value),
    description:$("productDescription").value.trim()
  };
  try {
    await api(id ? `/products/${id}/` : "/products/", {method:id ? "PATCH" : "POST",body:JSON.stringify(payload)});
    $("productDialog").close(); await refreshData(); showToast(id ? "Product updated." : "Product created.");
  } catch (error) { $("productError").textContent = error.message; }
});

function openStock(id) {
  const p = productsCache.find(item => item.id === Number(id));
  if (!p) return;
  $("stockForm").reset(); $("stockError").textContent = "";
  $("stockProductId").value = p.id;
  $("stockProductLabel").textContent = `${p.name} · ${p.quantity} currently in stock`;
  $("stockDialog").showModal();
}
$("stockForm").addEventListener("submit", async event => {
  event.preventDefault(); $("stockError").textContent = "";
  try {
    await api(`/products/${$("stockProductId").value}/stock/`, {
      method:"POST", body:JSON.stringify({
        movement_type:$("movementType").value,
        quantity:Number($("movementQuantity").value),
        notes:$("movementNotes").value.trim()
      })
    });
    $("stockDialog").close(); await refreshData(); showToast("Stock movement recorded.");
  } catch (error) { $("stockError").textContent = error.message; }
});

$("categoryForm").addEventListener("submit", async event => {
  event.preventDefault(); $("categoryError").textContent = "";
  try {
    await api("/categories/", {method:"POST",body:JSON.stringify({
      name:$("categoryName").value.trim(),description:$("categoryDescription").value.trim()
    })});
    $("categoryDialog").close(); await loadCategories(); showToast("Category created.");
  } catch (error) { $("categoryError").textContent = error.message; }
});
document.querySelectorAll("[data-close]").forEach(button => button.addEventListener("click", () => $(button.dataset.close).close()));

async function refreshData() {
  await Promise.all([loadProducts(), loadCategories(), loadMovements()]);
  await loadDashboard();
}
if (accessToken) startApp();
else setAuthenticated(false);
