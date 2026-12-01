/**
 * VyapaarVoice — Customer & Udhari (Khata) Management Controller (Phase 5)
 * Shree Lakshmi Provision Store, Mysuru.
 */

document.addEventListener('DOMContentLoaded', () => {
    let customerList = [];
    let activeCustForAction = null;
    let searchTimeout = null;

    // DOM Elements - Metrics
    const valTotalCreditGiven = document.getElementById('valTotalCreditGiven');
    const valTotalRepaid = document.getElementById('valTotalRepaid');
    const valNetOutstanding = document.getElementById('valNetOutstanding');
    const valPendingCustomers = document.getElementById('valPendingCustomers');
    const customersTableBody = document.getElementById('customersTableBody');
    const refreshCustomersBtn = document.getElementById('refreshCustomersBtn');
    const customerSearchInput = document.getElementById('customerSearchInput');
    const clearSearchBtn = document.getElementById('clearSearchBtn');

    // Add / Edit Modal Elements
    const customerModalOverlay = document.getElementById('customerModalOverlay');
    const customerModalTitle = document.getElementById('customerModalTitle');
    const custFormId = document.getElementById('custFormId');
    const custFormName = document.getElementById('custFormName');
    const custFormKannada = document.getElementById('custFormKannada');
    const custFormPhone = document.getElementById('custFormPhone');
    const custFormAddress = document.getElementById('custFormAddress');
    const openAddCustomerBtn = document.getElementById('openAddCustomerBtn');
    const closeCustomerModalBtn = document.getElementById('closeCustomerModalBtn');
    const cancelCustomerModalBtn = document.getElementById('cancelCustomerModalBtn');
    const saveCustomerModalBtn = document.getElementById('saveCustomerModalBtn');

    // Payment / Credit Modal Elements
    const paymentModalOverlay = document.getElementById('paymentModalOverlay');
    const paymentModalTitle = document.getElementById('paymentModalTitle');
    const paymentModalIcon = document.getElementById('paymentModalIcon');
    const payCustId = document.getElementById('payCustId');
    const payActionType = document.getElementById('payActionType');
    const payCustName = document.getElementById('payCustName');
    const payCustCurrBalance = document.getElementById('payCustCurrBalance');
    const payAmountLabel = document.getElementById('payAmountLabel');
    const payAmountInput = document.getElementById('payAmountInput');
    const payDescriptionInput = document.getElementById('payDescriptionInput');
    const confirmPaymentBtnText = document.getElementById('confirmPaymentBtnText');
    const closePaymentModalBtn = document.getElementById('closePaymentModalBtn');
    const cancelPaymentModalBtn = document.getElementById('cancelPaymentModalBtn');
    const confirmPaymentModalBtn = document.getElementById('confirmPaymentModalBtn');

    // Passbook Modal Elements
    const passbookModalOverlay = document.getElementById('passbookModalOverlay');
    const passbookCustName = document.getElementById('passbookCustName');
    const passTotalCredit = document.getElementById('passTotalCredit');
    const passTotalPaid = document.getElementById('passTotalPaid');
    const passCurrentBalance = document.getElementById('passCurrentBalance');
    const passbookTableBody = document.getElementById('passbookTableBody');
    const closePassbookModalBtn = document.getElementById('closePassbookModalBtn');
    const closePassbookBtn = document.getElementById('closePassbookBtn');

    // Delete Modal Elements
    const deleteModalOverlay = document.getElementById('deleteModalOverlay');
    const deleteCustName = document.getElementById('deleteCustName');
    const deleteBalanceWarning = document.getElementById('deleteBalanceWarning');
    const deleteCustBalanceText = document.getElementById('deleteCustBalanceText');
    const closeDeleteModalBtn = document.getElementById('closeDeleteModalBtn');
    const cancelDeleteBtn = document.getElementById('cancelDeleteBtn');
    const confirmDeleteBtn = document.getElementById('confirmDeleteBtn');
    let custIdToDelete = null;

    // Toast Notification Helper
    function showToast(message, isError = false) {
        const existing = document.querySelector('.toast-msg');
        if (existing) existing.remove();

        const toast = document.createElement('div');
        toast.className = `toast-msg ${isError ? 'toast-error' : ''}`;
        toast.innerHTML = `<span>${isError ? '⚠️' : '✓'}</span><span>${message}</span>`;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 400);
        }, 4000);
    }

    // -------------------------------------------------------------
    // 1. Fetch & Render Customer Khata Registry
    // -------------------------------------------------------------
    async function loadCustomerRegistry(searchQuery = '') {
        try {
            const url = searchQuery ? `/api/customers?search=${encodeURIComponent(searchQuery)}` : '/api/customers';
            const res = await fetch(url);
            const data = await res.json();

            if (data.success) {
                // Update Udhari Summary Figures
                const s = data.udhari_summary;
                valTotalCreditGiven.innerText = `₹${s.total_credit_given.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
                valTotalRepaid.innerText = `₹${s.total_repaid.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
                valNetOutstanding.innerText = `₹${s.total_outstanding.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
                valPendingCustomers.innerText = `${s.pending_customers} / ${s.total_customers}`;

                customerList = data.customers || [];
                renderCustomerTable(customerList);
            } else {
                showToast(data.error || 'Failed to load customers', true);
            }
        } catch (err) {
            console.error('Error fetching customer registry:', err);
            showToast('Network error loading customer registry', true);
        }
    }

    function renderCustomerTable(customers) {
        if (!customers || customers.length === 0) {
            customersTableBody.innerHTML = '<tr><td colspan="6" class="empty-cell">No customers found. Click "+ Add New Customer" to register a customer!</td></tr>';
            return;
        }

        customersTableBody.innerHTML = customers.map(cust => {
            const balance = parseFloat(cust.current_balance);
            const totalCredit = parseFloat(cust.total_credit || 0);
            const totalPaid = parseFloat(cust.total_paid || 0);

            // Badge styling based on balance
            let balanceBadge = `<span class="badge-pill badge-green">₹0.00 • Clear</span>`;
            if (balance > 0) {
                balanceBadge = `<span class="badge-pill badge-amber">₹${balance.toFixed(2)} • Pending</span>`;
            } else if (balance < 0) {
                balanceBadge = `<span class="badge-pill badge-teal">₹${Math.abs(balance).toFixed(2)} • Advance</span>`;
            }

            const kannadaBadge = cust.kannada_name ? `<span class="kannada-subname">${cust.kannada_name}</span>` : '';
            const phoneStr = cust.phone ? `📞 ${cust.phone}` : '<span class="text-muted">No phone</span>';
            const addrStr = cust.address ? `<div class="cust-address">${cust.address}</div>` : '';

            return `
                <tr data-id="${cust.id}">
                    <td class="cust-name-cell">
                        <div class="cust-avatar">${cust.name.charAt(0).toUpperCase()}</div>
                        <div>
                            <div class="cust-name-title">${cust.name}</div>
                            ${kannadaBadge}
                        </div>
                    </td>
                    <td>
                        <div class="cust-contact-info">
                            <div>${phoneStr}</div>
                            ${addrStr}
                        </div>
                    </td>
                    <td class="tx-amount tx-amount-amber">₹${totalCredit.toFixed(2)}</td>
                    <td class="tx-amount tx-amount-teal">₹${totalPaid.toFixed(2)}</td>
                    <td>${balanceBadge}</td>
                    <td class="action-cell">
                        <button type="button" class="btn-action-sm btn-action-repay" onclick="window.openRepayModal(${cust.id})" title="Receive Repayment">
                            💵 Pay
                        </button>
                        <button type="button" class="btn-action-sm btn-action-credit" onclick="window.openCreditModal(${cust.id})" title="Give Credit">
                            💳 Credit
                        </button>
                        <button type="button" class="btn-action-sm btn-action-passbook" onclick="window.openPassbookModal(${cust.id})" title="View Passbook / Ledger">
                            📜 Passbook
                        </button>
                        <button type="button" class="btn-action-sm" onclick="window.openEditCustomerModal(${cust.id})" title="Edit Profile">
                            ✏️
                        </button>
                        <button type="button" class="btn-action-sm btn-action-danger" onclick="window.openDeleteCustomerModal(${cust.id})" title="Delete Customer">
                            🗑️
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    }

    // -------------------------------------------------------------
    // 2. Search Handling
    // -------------------------------------------------------------
    customerSearchInput.addEventListener('input', (e) => {
        const q = e.target.value.trim();
        clearSearchBtn.style.display = q ? 'block' : 'none';

        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            loadCustomerRegistry(q);
        }, 250);
    });

    clearSearchBtn.addEventListener('click', () => {
        customerSearchInput.value = '';
        clearSearchBtn.style.display = 'none';
        loadCustomerRegistry();
    });

    refreshCustomersBtn.addEventListener('click', () => {
        loadCustomerRegistry(customerSearchInput.value.trim());
    });

    // -------------------------------------------------------------
    // 3. Add / Edit Customer Modal
    // -------------------------------------------------------------
    openAddCustomerBtn.addEventListener('click', () => {
        customerModalTitle.innerText = 'Add New Customer';
        custFormId.value = '';
        custFormName.value = '';
        custFormKannada.value = '';
        custFormPhone.value = '';
        custFormAddress.value = '';
        customerModalOverlay.classList.add('active');
        custFormName.focus();
    });

    window.openEditCustomerModal = (id) => {
        const cust = customerList.find(c => c.id === id);
        if (!cust) return;

        customerModalTitle.innerText = `Edit Profile: ${cust.name}`;
        custFormId.value = cust.id;
        custFormName.value = cust.name;
        custFormKannada.value = cust.kannada_name || '';
        custFormPhone.value = cust.phone || '';
        custFormAddress.value = cust.address || '';
        customerModalOverlay.classList.add('active');
        custFormName.focus();
    };

    function closeCustomerModal() {
        customerModalOverlay.classList.remove('active');
    }

    closeCustomerModalBtn.addEventListener('click', closeCustomerModal);
    cancelCustomerModalBtn.addEventListener('click', closeCustomerModal);

    saveCustomerModalBtn.addEventListener('click', async () => {
        const id = custFormId.value;
        const name = custFormName.value.trim();
        const kannada = custFormKannada.value.trim();
        const phone = custFormPhone.value.trim();
        const address = custFormAddress.value.trim();

        if (!name) {
            showToast('Customer name is required.', true);
            custFormName.focus();
            return;
        }

        saveCustomerModalBtn.disabled = true;
        saveCustomerModalBtn.innerHTML = '<span>SAVING...</span>';

        try {
            const url = id ? `/api/customers/${id}` : '/api/customers';
            const method = id ? 'PUT' : 'POST';

            const res = await fetch(url, {
                method: method,
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, kannada_name: kannada, phone, address })
            });

            const data = await res.json();

            if (data.success) {
                closeCustomerModal();
                showToast(data.message || 'Customer saved successfully!', false);
                await loadCustomerRegistry(customerSearchInput.value.trim());
            } else {
                showToast(data.error || 'Failed to save customer', true);
            }
        } catch (err) {
            console.error('Error saving customer:', err);
            showToast('Network error while saving customer', true);
        } finally {
            saveCustomerModalBtn.disabled = false;
            saveCustomerModalBtn.innerHTML = '<span>SAVE CUSTOMER</span><span class="btn-arrow">✓</span>';
        }
    });

    // -------------------------------------------------------------
    // 4. Quick Repayment & Credit Modals
    // -------------------------------------------------------------
    window.openRepayModal = (id) => {
        const cust = customerList.find(c => c.id === id);
        if (!cust) return;

        activeCustForAction = cust;
        payCustId.value = cust.id;
        payActionType.value = 'REPAY';
        paymentModalIcon.innerText = '💵';
        paymentModalTitle.innerText = 'Record Customer Repayment';
        payCustName.innerText = cust.name;
        payCustCurrBalance.innerText = `₹${parseFloat(cust.current_balance).toFixed(2)}`;
        payAmountLabel.innerText = 'Repayment Amount (₹) *:';
        payAmountInput.value = '';
        payAmountInput.placeholder = `Max payable: ₹${parseFloat(cust.current_balance).toFixed(2)}`;
        payDescriptionInput.value = '';
        confirmPaymentBtnText.innerText = 'CONFIRM REPAYMENT';

        paymentModalOverlay.classList.add('active');
        payAmountInput.focus();
    };

    window.openCreditModal = (id) => {
        const cust = customerList.find(c => c.id === id);
        if (!cust) return;

        activeCustForAction = cust;
        payCustId.value = cust.id;
        payActionType.value = 'CREDIT';
        paymentModalIcon.innerText = '💳';
        paymentModalTitle.innerText = 'Give Credit (Udhari)';
        payCustName.innerText = cust.name;
        payCustCurrBalance.innerText = `₹${parseFloat(cust.current_balance).toFixed(2)}`;
        payAmountLabel.innerText = 'Credit Amount (₹) *:';
        payAmountInput.value = '';
        payAmountInput.placeholder = 'Enter credit amount in ₹...';
        payDescriptionInput.value = '';
        confirmPaymentBtnText.innerText = 'CONFIRM CREDIT';

        paymentModalOverlay.classList.add('active');
        payAmountInput.focus();
    };

    function closePaymentModal() {
        paymentModalOverlay.classList.remove('active');
        activeCustForAction = null;
    }

    closePaymentModalBtn.addEventListener('click', closePaymentModal);
    cancelPaymentModalBtn.addEventListener('click', closePaymentModal);

    confirmPaymentModalBtn.addEventListener('click', async () => {
        if (!activeCustForAction) return;

        const action = payActionType.value;
        const custId = activeCustForAction.id;
        const amount = parseFloat(payAmountInput.value);
        const description = payDescriptionInput.value.trim();

        if (isNaN(amount) || amount <= 0) {
            showToast('Please enter a valid amount greater than zero.', true);
            payAmountInput.focus();
            return;
        }

        // Strict Client-Side Rule Check: Repayment cannot exceed outstanding balance
        if (action === 'REPAY') {
            const currBal = parseFloat(activeCustForAction.current_balance);
            if (currBal <= 0) {
                showToast(`Customer ${activeCustForAction.name} has no outstanding debt to repay.`, true);
                return;
            }
            if (amount > currBal) {
                showToast(`Repayment amount (₹${amount.toFixed(2)}) cannot exceed outstanding balance of ₹${currBal.toFixed(2)}.`, true);
                return;
            }
        }

        confirmPaymentModalBtn.disabled = true;
        confirmPaymentModalBtn.innerHTML = '<span>SAVING...</span>';

        try {
            const endpoint = action === 'REPAY' ? `/api/customers/${custId}/repay` : `/api/customers/${custId}/credit`;

            const res = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ amount, description })
            });

            const data = await res.json();

            if (data.success) {
                closePaymentModal();
                showToast(data.message, false);
                await loadCustomerRegistry(customerSearchInput.value.trim());
            } else {
                showToast(data.error || 'Failed to record transaction', true);
            }
        } catch (err) {
            console.error('Error processing payment/credit:', err);
            showToast('Network error while processing transaction', true);
        } finally {
            confirmPaymentModalBtn.disabled = false;
            confirmPaymentModalBtn.innerHTML = `<span id="confirmPaymentBtnText">${action === 'REPAY' ? 'CONFIRM REPAYMENT' : 'CONFIRM CREDIT'}</span><span class="btn-arrow">✓</span>`;
        }
    });

    // -------------------------------------------------------------
    // 5. Customer Passbook / Ledger History Modal
    // -------------------------------------------------------------
    window.openPassbookModal = async (id) => {
        try {
            const res = await fetch(`/api/customers/${id}/transactions`);
            const data = await res.json();

            if (data.success) {
                const c = data.customer;
                const s = data.summary;

                passbookCustName.innerText = `Passbook: ${c.name} ${c.kannada_name ? '(' + c.kannada_name + ')' : ''}`;
                passTotalCredit.innerText = `₹${parseFloat(s.total_credit).toFixed(2)}`;
                passTotalPaid.innerText = `₹${parseFloat(s.total_repaid).toFixed(2)}`;
                passCurrentBalance.innerText = `₹${parseFloat(s.outstanding_balance).toFixed(2)}`;

                const txs = data.transactions || [];
                if (txs.length === 0) {
                    passbookTableBody.innerHTML = '<tr><td colspan="5" class="empty-cell">No transaction records found for this customer.</td></tr>';
                } else {
                    passbookTableBody.innerHTML = txs.map(tx => {
                        const amt = parseFloat(tx.total_amount);
                        let badgeClass = 'badge-amber';
                        let typeDisplay = 'Credit (ಉಧಾರಿ)';
                        let amtColor = 'tx-amount-amber';

                        if (tx.tx_type === 'CREDIT_REPAID' || tx.tx_type === 'REPAYMENT') {
                            badgeClass = 'badge-teal';
                            typeDisplay = 'Repayment (ಜಮಾ)';
                            amtColor = 'tx-amount-teal';
                        } else if (tx.tx_type === 'SALE') {
                            badgeClass = 'badge-green';
                            typeDisplay = 'Sale (ಮಾರಾಟ)';
                            amtColor = 'tx-amount-green';
                        }

                        return `
                            <tr>
                                <td class="tx-id">#${tx.id}</td>
                                <td><span class="badge-pill ${badgeClass}">${typeDisplay}</span></td>
                                <td>
                                    <div>${tx.description || '-'}</div>
                                    <small class="text-muted"><em>"${tx.raw_voice_input || '-'}"</em></small>
                                </td>
                                <td class="tx-amount ${amtColor}">₹${amt.toFixed(2)}</td>
                                <td class="tx-time">${tx.created_at}</td>
                            </tr>
                        `;
                    }).join('');
                }

                passbookModalOverlay.classList.add('active');
            } else {
                showToast(data.error || 'Failed to fetch passbook', true);
            }
        } catch (err) {
            console.error('Error loading passbook:', err);
            showToast('Network error loading customer passbook', true);
        }
    };

    function closePassbook() {
        passbookModalOverlay.classList.remove('active');
    }

    closePassbookModalBtn.addEventListener('click', closePassbook);
    closePassbookBtn.addEventListener('click', closePassbook);

    // -------------------------------------------------------------
    // 6. Delete Customer Confirmation Modal
    // -------------------------------------------------------------
    window.openDeleteCustomerModal = (id) => {
        const cust = customerList.find(c => c.id === id);
        if (!cust) return;

        custIdToDelete = cust.id;
        deleteCustName.innerText = cust.name;

        const bal = parseFloat(cust.current_balance);
        if (bal > 0) {
            deleteBalanceWarning.style.display = 'block';
            deleteCustBalanceText.innerText = `₹${bal.toFixed(2)}`;
        } else {
            deleteBalanceWarning.style.display = 'none';
        }

        deleteModalOverlay.classList.add('active');
    };

    function closeDeleteModal() {
        deleteModalOverlay.classList.remove('active');
        custIdToDelete = null;
    }

    closeDeleteModalBtn.addEventListener('click', closeDeleteModal);
    cancelDeleteBtn.addEventListener('click', closeDeleteModal);

    confirmDeleteBtn.addEventListener('click', async () => {
        if (!custIdToDelete) return;

        confirmDeleteBtn.disabled = true;
        confirmDeleteBtn.innerHTML = '<span>REMOVING...</span>';

        try {
            const res = await fetch(`/api/customers/${custIdToDelete}?force=true`, {
                method: 'DELETE'
            });

            const data = await res.json();

            if (data.success) {
                closeDeleteModal();
                showToast(data.message, false);
                await loadCustomerRegistry(customerSearchInput.value.trim());
            } else {
                showToast(data.error || 'Failed to remove customer', true);
            }
        } catch (err) {
            console.error('Error removing customer:', err);
            showToast('Network error while removing customer', true);
        } finally {
            confirmDeleteBtn.disabled = false;
            confirmDeleteBtn.innerHTML = '<span>REMOVE CUSTOMER</span><span class="btn-arrow">🗑️</span>';
        }
    });

    // Initial Load
    loadCustomerRegistry();
});
