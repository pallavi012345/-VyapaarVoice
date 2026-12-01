/**
 * VyapaarVoice - Inventory & Stock Management Module (Phase 6)
 *
 * Handles catalog management, stock in/out adjustments, negative stock protection,
 * search and filtering, and stock movement logs for Shree Lakshmi Provision Store.
 */

document.addEventListener('DOMContentLoaded', () => {
    // -------------------------------------------------------------
    // 1. DOM Elements
    // -------------------------------------------------------------
    const valTotalProducts = document.getElementById('valTotalProducts');
    const valLowStockCount = document.getElementById('valLowStockCount');
    const badgeLowStock = document.getElementById('badgeLowStock');
    const valStockValuation = document.getElementById('valStockValuation');
    const valCostValuation = document.getElementById('valCostValuation');

    const searchInput = document.getElementById('inventorySearchInput');
    const categoryFilter = document.getElementById('categoryFilter');
    const btnFilterLowStock = document.getElementById('btnFilterLowStock');
    const inventoryTableBody = document.getElementById('inventoryTableBody');
    const tableRecordCount = document.getElementById('tableRecordCount');

    // Add / Edit Modal
    const productModalOverlay = document.getElementById('productModalOverlay');
    const productModalTitle = document.getElementById('productModalTitle');
    const closeProductModal = document.getElementById('closeProductModal');
    const cancelProductBtn = document.getElementById('cancelProductBtn');
    const saveProductBtn = document.getElementById('saveProductBtn');
    const btnOpenAddProduct = document.getElementById('btnOpenAddProduct');
    const rowInitialStock = document.getElementById('rowInitialStock');

    const editProductId = document.getElementById('editProductId');
    const prodName = document.getElementById('prodName');
    const prodKannadaName = document.getElementById('prodKannadaName');
    const prodCategory = document.getElementById('prodCategory');
    const prodUnit = document.getElementById('prodUnit');
    const prodPurchasePrice = document.getElementById('prodPurchasePrice');
    const prodSellingPrice = document.getElementById('prodSellingPrice');
    const prodStockQty = document.getElementById('prodStockQty');
    const prodMinAlert = document.getElementById('prodMinAlert');
    const prodAliases = document.getElementById('prodAliases');

    // Stock In Modal
    const stockInModalOverlay = document.getElementById('stockInModalOverlay');
    const closeStockInModal = document.getElementById('closeStockInModal');
    const cancelStockInBtn = document.getElementById('cancelStockInBtn');
    const confirmStockInBtn = document.getElementById('confirmStockInBtn');
    const stockInItemId = document.getElementById('stockInItemId');
    const stockInItemName = document.getElementById('stockInItemName');
    const stockInCurrentQty = document.getElementById('stockInCurrentQty');
    const stockInQty = document.getElementById('stockInQty');
    const stockInCost = document.getElementById('stockInCost');
    const stockInNotes = document.getElementById('stockInNotes');

    // Stock Out Modal
    const stockOutModalOverlay = document.getElementById('stockOutModalOverlay');
    const closeStockOutModal = document.getElementById('closeStockOutModal');
    const cancelStockOutBtn = document.getElementById('cancelStockOutBtn');
    const confirmStockOutBtn = document.getElementById('confirmStockOutBtn');
    const stockOutItemId = document.getElementById('stockOutItemId');
    const stockOutItemName = document.getElementById('stockOutItemName');
    const stockOutCurrentQty = document.getElementById('stockOutCurrentQty');
    const stockOutQty = document.getElementById('stockOutQty');
    const stockOutReason = document.getElementById('stockOutReason');
    const stockOutNotes = document.getElementById('stockOutNotes');

    // Movements Modal
    const movementModalOverlay = document.getElementById('movementModalOverlay');
    const closeMovementModal = document.getElementById('closeMovementModal');
    const dismissMovementBtn = document.getElementById('dismissMovementBtn');
    const movementModalTitle = document.getElementById('movementModalTitle');
    const movementTableBody = document.getElementById('movementTableBody');

    // Delete Modal
    const deleteProductModalOverlay = document.getElementById('deleteProductModalOverlay');
    const closeDeleteProductModal = document.getElementById('closeDeleteProductModal');
    const cancelDeleteProductBtn = document.getElementById('cancelDeleteProductBtn');
    const confirmDeleteProductBtn = document.getElementById('confirmDeleteProductBtn');
    const deleteProductId = document.getElementById('deleteProductId');
    const deleteProductName = document.getElementById('deleteProductName');

    // State
    let allInventory = [];
    let filterLowStock = false;
    let searchDebounceTimer = null;

    // -------------------------------------------------------------
    // 2. Fetch and Render Inventory Data
    // -------------------------------------------------------------
    async function loadInventory() {
        try {
            const query = searchInput ? searchInput.value.trim() : '';
            const cat = categoryFilter ? categoryFilter.value : 'ALL';
            let url = `/api/inventory?q=${encodeURIComponent(query)}&category=${encodeURIComponent(cat)}`;
            if (filterLowStock) {
                url += '&low_stock=true';
            }

            const response = await fetch(url);
            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to fetch inventory', true);
                return;
            }

            allInventory = data.inventory || [];
            updateKPIs(data.stats);
            updateCategoryDropdown(data.stats.categories, cat);
            renderTable(allInventory);

        } catch (err) {
            console.error('Error fetching inventory:', err);
            showToast('Network error loading inventory records.', true);
        }
    }

    function updateKPIs(stats) {
        if (!stats) return;
        valTotalProducts.innerText = stats.total_products || 0;
        valLowStockCount.innerText = stats.low_stock_count || 0;
        badgeLowStock.innerText = `${stats.low_stock_count || 0} Alerts`;

        const stockVal = stats.total_stock_value || 0;
        const costVal = stats.total_cost_value || 0;
        valStockValuation.innerText = `₹${stockVal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
        valCostValuation.innerText = `₹${costVal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    }

    function updateCategoryDropdown(categories, currentSelected) {
        if (!categoryFilter || !categories) return;
        const currentVal = categoryFilter.value;
        let html = '<option value="ALL">All Categories</option>';
        categories.forEach(c => {
            html += `<option value="${c}">${c}</option>`;
        });
        categoryFilter.innerHTML = html;
        if (currentSelected && currentSelected !== 'ALL') {
            categoryFilter.value = currentSelected;
        } else if (currentVal) {
            categoryFilter.value = currentVal;
        }
    }

    function renderTable(items) {
        if (!items || items.length === 0) {
            inventoryTableBody.innerHTML = `<tr><td colspan="8" class="empty-cell">No products match the selected criteria.</td></tr>`;
            tableRecordCount.innerText = '0 items found';
            return;
        }

        tableRecordCount.innerText = `Showing ${items.length} product${items.length === 1 ? '' : 's'}`;

        inventoryTableBody.innerHTML = items.map((item, idx) => {
            const isLow = item.is_low_stock || (item.stock_qty <= item.min_stock_alert);
            const stockBadge = isLow
                ? `<span class="stock-pill low">⚠️ ${item.stock_qty} ${item.unit} (Low)</span>`
                : `<span class="stock-pill ok">✓ ${item.stock_qty} ${item.unit}</span>`;

            const kannadaBadge = item.kannada_name ? `<span style="font-size:0.8rem; color:var(--text-muted); display:block;">${item.kannada_name}</span>` : '';

            return `
                <tr>
                    <td class="tx-id">#${item.id}</td>
                    <td>
                        <strong style="color:var(--text-white); font-size:0.95rem;">${item.name}</strong>
                        ${kannadaBadge}
                    </td>
                    <td><span class="category-chip" style="background:rgba(255,255,255,0.06); padding:3px 8px; border-radius:4px; font-size:0.8rem; color:var(--text-secondary);">${item.category || 'General'}</span></td>
                    <td>${stockBadge}</td>
                    <td style="color:var(--text-secondary);">₹${parseFloat(item.purchase_price).toFixed(2)}</td>
                    <td style="color:var(--primary-teal); font-weight:700;">₹${parseFloat(item.selling_price).toFixed(2)}</td>
                    <td style="color:var(--text-muted); font-size:0.85rem;">${item.min_stock_alert} ${item.unit}</td>
                    <td style="text-align: right;">
                        <div style="display: inline-flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end;">
                            <button type="button" class="btn-table-action btn-stock-in" data-id="${item.id}" title="Stock In">➕ In</button>
                            <button type="button" class="btn-table-action btn-stock-out" data-id="${item.id}" title="Stock Out">➖ Out</button>
                            <button type="button" class="btn-table-action btn-edit-prod" data-id="${item.id}" title="Edit Product">✏️</button>
                            <button type="button" class="btn-table-action btn-hist-prod" data-id="${item.id}" title="Movement History">📜</button>
                            <button type="button" class="btn-table-action btn-del-prod" data-id="${item.id}" title="Delete Product" style="color:#fb7185;">🗑️</button>
                        </div>
                    </td>
                </tr>
            `;
        }).join('');

        attachActionListeners();
    }

    // -------------------------------------------------------------
    // 3. Action Listeners on Table Rows
    // -------------------------------------------------------------
    function attachActionListeners() {
        document.querySelectorAll('.btn-stock-in').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = parseInt(e.currentTarget.getAttribute('data-id'));
                openStockInModal(id);
            });
        });

        document.querySelectorAll('.btn-stock-out').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = parseInt(e.currentTarget.getAttribute('data-id'));
                openStockOutModal(id);
            });
        });

        document.querySelectorAll('.btn-edit-prod').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = parseInt(e.currentTarget.getAttribute('data-id'));
                openEditProductModal(id);
            });
        });

        document.querySelectorAll('.btn-hist-prod').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = parseInt(e.currentTarget.getAttribute('data-id'));
                openMovementHistoryModal(id);
            });
        });

        document.querySelectorAll('.btn-del-prod').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const id = parseInt(e.currentTarget.getAttribute('data-id'));
                openDeleteProductModal(id);
            });
        });
    }

    // -------------------------------------------------------------
    // 4. Add & Edit Product Modal Handling
    // -------------------------------------------------------------
    function openAddProductModal() {
        editProductId.value = '';
        productModalTitle.innerText = 'Add New Product';
        prodName.value = '';
        prodKannadaName.value = '';
        prodCategory.value = 'General';
        prodUnit.value = 'kg';
        prodPurchasePrice.value = '0.00';
        prodSellingPrice.value = '';
        prodStockQty.value = '0';
        prodMinAlert.value = '5';
        prodAliases.value = '';
        rowInitialStock.style.display = 'flex';
        productModalOverlay.classList.add('active');
        prodName.focus();
    }

    function openEditProductModal(id) {
        const item = allInventory.find(i => i.id === id);
        if (!item) return;

        editProductId.value = item.id;
        productModalTitle.innerText = `Edit: ${item.name}`;
        prodName.value = item.name;
        prodKannadaName.value = item.kannada_name || '';
        prodCategory.value = item.category || 'General';
        prodUnit.value = item.unit || 'kg';
        prodPurchasePrice.value = item.purchase_price || '0.00';
        prodSellingPrice.value = item.selling_price || '';
        prodMinAlert.value = item.min_stock_alert || '5';
        prodAliases.value = item.aliases || '';
        rowInitialStock.style.display = 'none'; // Stock adjustments happen via Stock-In / Stock-Out
        productModalOverlay.classList.add('active');
        prodName.focus();
    }

    async function handleSaveProduct() {
        const name = prodName.value.trim();
        const sellingPrice = parseFloat(prodSellingPrice.value);
        const purchasePrice = parseFloat(prodPurchasePrice.value) || 0.0;
        const category = prodCategory.value.trim() || 'General';
        const unit = prodUnit.value;
        const minAlert = parseFloat(prodMinAlert.value) || 5.0;
        const kannada = prodKannadaName.value.trim();
        const aliases = prodAliases.value.trim();
        const id = editProductId.value;

        if (!name) {
            showToast('Please enter product name.', true);
            prodName.focus();
            return;
        }

        if (isNaN(sellingPrice) || sellingPrice <= 0) {
            showToast('Selling price must be greater than 0.', true);
            prodSellingPrice.focus();
            return;
        }

        const payload = {
            name,
            kannada_name: kannada,
            category,
            unit,
            purchase_price: purchasePrice,
            selling_price: sellingPrice,
            min_stock_alert: minAlert,
            aliases
        };

        if (!id) {
            payload.stock_qty = parseFloat(prodStockQty.value) || 0.0;
        }

        saveProductBtn.disabled = true;
        saveProductBtn.innerText = 'Saving...';

        try {
            const url = id ? `/api/inventory/${id}` : '/api/inventory';
            const method = id ? 'PUT' : 'POST';

            const response = await fetch(url, {
                method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to save product.', true);
                saveProductBtn.disabled = false;
                saveProductBtn.innerText = 'Save Product';
                return;
            }

            showToast(data.message || 'Product saved successfully!');
            productModalOverlay.classList.remove('active');
            loadInventory();

        } catch (err) {
            console.error('Save product error:', err);
            showToast('Network error while saving product.', true);
        } finally {
            saveProductBtn.disabled = false;
            saveProductBtn.innerText = 'Save Product';
        }
    }

    // -------------------------------------------------------------
    // 5. Stock In Handling
    // -------------------------------------------------------------
    function openStockInModal(id) {
        const item = allInventory.find(i => i.id === id);
        if (!item) return;

        stockInItemId.value = item.id;
        stockInItemName.innerText = `${item.name} (${item.category})`;
        stockInCurrentQty.innerText = `${item.stock_qty} ${item.unit}`;
        stockInQty.value = '';
        stockInCost.value = item.purchase_price || '';
        stockInNotes.value = '';

        stockInModalOverlay.classList.add('active');
        stockInQty.focus();
    }

    async function handleConfirmStockIn() {
        const id = stockInItemId.value;
        const qty = parseFloat(stockInQty.value);
        const cost = parseFloat(stockInCost.value) || 0.0;
        const notes = stockInNotes.value.trim();

        if (isNaN(qty) || qty <= 0) {
            showToast('Please enter a valid quantity greater than zero.', true);
            stockInQty.focus();
            return;
        }

        confirmStockInBtn.disabled = true;
        confirmStockInBtn.innerText = 'Updating...';

        try {
            const response = await fetch(`/api/inventory/${id}/stock-in`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ quantity: qty, unit_cost: cost, notes })
            });

            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to add stock.', true);
                confirmStockInBtn.disabled = false;
                confirmStockInBtn.innerText = 'Confirm Stock In';
                return;
            }

            showToast(data.message || 'Stock added successfully!');
            stockInModalOverlay.classList.remove('active');
            loadInventory();

        } catch (err) {
            console.error('Stock In error:', err);
            showToast('Network error recording stock-in.', true);
        } finally {
            confirmStockInBtn.disabled = false;
            confirmStockInBtn.innerText = 'Confirm Stock In';
        }
    }

    // -------------------------------------------------------------
    // 6. Stock Out Handling (Negative Stock Prevented)
    // -------------------------------------------------------------
    function openStockOutModal(id) {
        const item = allInventory.find(i => i.id === id);
        if (!item) return;

        stockOutItemId.value = item.id;
        stockOutItemName.innerText = `${item.name} (${item.category})`;
        stockOutCurrentQty.innerText = `${item.stock_qty} ${item.unit}`;
        stockOutQty.value = '';
        stockOutNotes.value = '';

        stockOutModalOverlay.classList.add('active');
        stockOutQty.focus();
    }

    async function handleConfirmStockOut() {
        const id = stockOutItemId.value;
        const qty = parseFloat(stockOutQty.value);
        const reason = stockOutReason.value;
        const notes = stockOutNotes.value.trim();

        const item = allInventory.find(i => i.id == id);
        if (item && qty > item.stock_qty) {
            showToast(`Cannot deduct ${qty} ${item.unit}. Available stock is only ${item.stock_qty} ${item.unit}.`, true);
            stockOutQty.focus();
            return;
        }

        if (isNaN(qty) || qty <= 0) {
            showToast('Please enter a valid deduction quantity greater than zero.', true);
            stockOutQty.focus();
            return;
        }

        confirmStockOutBtn.disabled = true;
        confirmStockOutBtn.innerText = 'Deducting...';

        try {
            const response = await fetch(`/api/inventory/${id}/stock-out`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ quantity: qty, reason, notes })
            });

            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to deduct stock.', true);
                confirmStockOutBtn.disabled = false;
                confirmStockOutBtn.innerText = 'Deduct Stock';
                return;
            }

            showToast(data.message || 'Stock deducted successfully!');
            stockOutModalOverlay.classList.remove('active');
            loadInventory();

        } catch (err) {
            console.error('Stock Out error:', err);
            showToast('Network error deducting stock.', true);
        } finally {
            confirmStockOutBtn.disabled = false;
            confirmStockOutBtn.innerText = 'Deduct Stock';
        }
    }

    // -------------------------------------------------------------
    // 7. Stock Movement History
    // -------------------------------------------------------------
    async function openMovementHistoryModal(id) {
        const item = allInventory.find(i => i.id === id);
        if (!item) return;

        movementModalTitle.innerText = `Movement History: ${item.name}`;
        movementTableBody.innerHTML = `<tr><td colspan="6" class="empty-cell">Fetching history log...</td></tr>`;
        movementModalOverlay.classList.add('active');

        try {
            const response = await fetch(`/api/inventory/${id}/movements`);
            const data = await response.json();

            if (!data.success || !data.movements || data.movements.length === 0) {
                movementTableBody.innerHTML = `<tr><td colspan="6" class="empty-cell">No stock movements recorded yet.</td></tr>`;
                return;
            }

            movementTableBody.innerHTML = data.movements.map(m => {
                const typePill = m.movement_type === 'IN'
                    ? `<span class="type-pill" style="background:rgba(16,185,129,0.15); color:#34d399;">STOCK IN</span>`
                    : `<span class="type-pill type-expense">STOCK OUT</span>`;
                const dateStr = m.created_at ? m.created_at.substring(0, 16) : '-';

                return `
                    <tr>
                        <td style="font-size:0.8rem; color:var(--text-muted);">${dateStr}</td>
                        <td>${typePill}</td>
                        <td style="font-weight:700; color:var(--text-white);">${m.quantity} ${item.unit}</td>
                        <td style="color:var(--text-secondary);">${m.previous_stock}</td>
                        <td style="color:var(--primary-teal); font-weight:700;">${m.new_stock}</td>
                        <td style="font-size:0.85rem; color:var(--text-muted);">${m.notes || '-'}</td>
                    </tr>
                `;
            }).join('');

        } catch (err) {
            console.error('History fetch error:', err);
            movementTableBody.innerHTML = `<tr><td colspan="6" class="empty-cell">Failed to load movement history.</td></tr>`;
        }
    }

    // -------------------------------------------------------------
    // 8. Delete Product Handling
    // -------------------------------------------------------------
    function openDeleteProductModal(id) {
        const item = allInventory.find(i => i.id === id);
        if (!item) return;

        deleteProductId.value = item.id;
        deleteProductName.innerText = `"${item.name}"`;
        deleteProductModalOverlay.classList.add('active');
    }

    async function handleConfirmDeleteProduct() {
        const id = deleteProductId.value;
        if (!id) return;

        confirmDeleteProductBtn.disabled = true;
        confirmDeleteProductBtn.innerText = 'Deleting...';

        try {
            const response = await fetch(`/api/inventory/${id}`, {
                method: 'DELETE'
            });
            const data = await response.json();

            if (!data.success) {
                showToast(data.error || 'Failed to delete product.', true);
                confirmDeleteProductBtn.disabled = false;
                confirmDeleteProductBtn.innerText = 'Delete Product';
                return;
            }

            showToast(data.message || 'Product deleted successfully!');
            deleteProductModalOverlay.classList.remove('active');
            loadInventory();

        } catch (err) {
            console.error('Delete product error:', err);
            showToast('Network error deleting product.', true);
        } finally {
            confirmDeleteProductBtn.disabled = false;
            confirmDeleteProductBtn.innerText = 'Delete Product';
        }
    }

    // -------------------------------------------------------------
    // 9. Toast Notification Helper
    // -------------------------------------------------------------
    function showToast(message, isError = false) {
        const container = document.getElementById('toastContainer');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `toast ${isError ? 'toast-error' : 'toast-success'}`;
        toast.innerText = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3500);
    }

    // -------------------------------------------------------------
    // 10. Event Listeners & Search/Filter Wiring
    // -------------------------------------------------------------
    if (searchInput) {
        searchInput.addEventListener('input', () => {
            clearTimeout(searchDebounceTimer);
            searchDebounceTimer = setTimeout(loadInventory, 250);
        });
    }

    if (categoryFilter) {
        categoryFilter.addEventListener('change', loadInventory);
    }

    if (btnFilterLowStock) {
        btnFilterLowStock.addEventListener('click', () => {
            filterLowStock = !filterLowStock;
            btnFilterLowStock.classList.toggle('active', filterLowStock);
            loadInventory();
        });
    }

    if (btnOpenAddProduct) btnOpenAddProduct.addEventListener('click', openAddProductModal);
    if (closeProductModal) closeProductModal.addEventListener('click', () => productModalOverlay.classList.remove('active'));
    if (cancelProductBtn) cancelProductBtn.addEventListener('click', () => productModalOverlay.classList.remove('active'));
    if (saveProductBtn) saveProductBtn.addEventListener('click', handleSaveProduct);

    if (closeStockInModal) closeStockInModal.addEventListener('click', () => stockInModalOverlay.classList.remove('active'));
    if (cancelStockInBtn) cancelStockInBtn.addEventListener('click', () => stockInModalOverlay.classList.remove('active'));
    if (confirmStockInBtn) confirmStockInBtn.addEventListener('click', handleConfirmStockIn);

    if (closeStockOutModal) closeStockOutModal.addEventListener('click', () => stockOutModalOverlay.classList.remove('active'));
    if (cancelStockOutBtn) cancelStockOutBtn.addEventListener('click', () => stockOutModalOverlay.classList.remove('active'));
    if (confirmStockOutBtn) confirmStockOutBtn.addEventListener('click', handleConfirmStockOut);

    if (closeMovementModal) closeMovementModal.addEventListener('click', () => movementModalOverlay.classList.remove('active'));
    if (dismissMovementBtn) dismissMovementBtn.addEventListener('click', () => movementModalOverlay.classList.remove('active'));

    if (closeDeleteProductModal) closeDeleteProductModal.addEventListener('click', () => deleteProductModalOverlay.classList.remove('active'));
    if (cancelDeleteProductBtn) cancelDeleteProductBtn.addEventListener('click', () => deleteProductModalOverlay.classList.remove('active'));
    if (confirmDeleteProductBtn) confirmDeleteProductBtn.addEventListener('click', handleConfirmDeleteProduct);

    // Initial Load
    loadInventory();
});
