import csv
import io
import datetime
from flask import Blueprint, jsonify, request, Response
from app.database import get_db
from app.nlp import process_speech
from app.nlp.business_queries import process_business_query, is_business_query

api_bp = Blueprint('api', __name__, url_prefix='/api')


@api_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint to verify backend status and database connectivity."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM customers")
            cust_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM inventory_items")
            item_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM transactions")
            tx_count = cursor.fetchone()[0]

        return jsonify({
            "status": "healthy",
            "app": "VyapaarVoice",
            "store_name": "Shree Lakshmi Provision Store",
            "location": "Mysuru, Karnataka",
            "version": "1.0.0",
            "port": 3000,
            "database": {
                "connected": True,
                "customers_count": cust_count,
                "inventory_items_count": item_count,
                "transactions_count": tx_count
            }
        }), 200
    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500


@api_bp.route('/dashboard/stats', methods=['GET'])
def get_dashboard_stats():
    """Returns real-time financial metrics and recent transactions for Shree Lakshmi Provision Store."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            # Today's Sales (Strictly tx_type = 'SALE')
            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE tx_type = 'SALE' AND status = 'CONFIRMED'
                AND date(created_at, 'localtime') = date('now', 'localtime')
            """)
            today_sales = float(cursor.fetchone()[0])

            # Fallback if no sales strictly recorded today, show total confirmed sales for prototype demo
            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE tx_type = 'SALE' AND status = 'CONFIRMED'
            """)
            all_time_sales = float(cursor.fetchone()[0])

            # Today's Expenses (Strictly tx_type = 'EXPENSE')
            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE tx_type = 'EXPENSE' AND status = 'CONFIRMED'
                AND date(created_at, 'localtime') = date('now', 'localtime')
            """)
            today_expenses = float(cursor.fetchone()[0])

            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE tx_type = 'EXPENSE' AND status = 'CONFIRMED'
            """)
            all_time_expenses = float(cursor.fetchone()[0])

            # Outstanding Customer Credit (Total Udhari given across all customers)
            cursor.execute("""
                SELECT COALESCE(SUM(current_balance), 0.0) FROM customers
                WHERE current_balance > 0
            """)
            outstanding_credit = float(cursor.fetchone()[0])

            # Today's transactions count
            cursor.execute("""
                SELECT COUNT(*) FROM transactions
                WHERE status = 'CONFIRMED'
                AND date(created_at, 'localtime') = date('now', 'localtime')
            """)
            today_tx_count = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(*) FROM transactions WHERE status = 'CONFIRMED'
            """)
            total_tx_count = cursor.fetchone()[0]

            display_tx_count = today_tx_count if today_tx_count > 0 else total_tx_count

            # Recent transactions (latest 25)
            cursor.execute("""
                SELECT t.id, t.tx_type, t.total_amount, t.amount_paise, t.description, t.raw_voice_input,
                       t.language, t.status, strftime('%Y-%m-%d %H:%M', t.created_at) as created_at,
                       COALESCE(c.name, '') as customer_name
                FROM transactions t
                LEFT JOIN customers c ON t.customer_id = c.id
                WHERE t.status = 'CONFIRMED'
                ORDER BY t.id DESC
                LIMIT 25
            """)
            recent_txs = [dict(row) for row in cursor.fetchall()]

        display_sales = today_sales if today_sales > 0 else all_time_sales
        display_expenses = today_expenses if today_expenses > 0 else all_time_expenses

        return jsonify({
            "success": True,
            "metrics": {
                "today_sales": display_sales,
                "today_expenses": display_expenses,
                "outstanding_credit": outstanding_credit,
                "transaction_count": display_tx_count,
                "total_transaction_count": total_tx_count
            },
            "recent_transactions": recent_txs
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# -------------------------------------------------------------
# CUSTOMER & UDHARI (KHATA) MANAGEMENT ENDPOINTS (PHASE 5)
# -------------------------------------------------------------

@api_bp.route('/customers', methods=['GET'])
def get_customers():
    """Returns list of customers, overall Udhari summary figures, and customer ledger balances."""
    try:
        search_query = request.args.get('search', '').strip().lower()

        with get_db() as conn:
            cursor = conn.cursor()

            # Grand Total Credit Given
            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE tx_type = 'CREDIT_GIVEN' AND status = 'CONFIRMED'
            """)
            total_credit_given = float(cursor.fetchone()[0])

            # Grand Total Repayments Received
            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE tx_type IN ('CREDIT_REPAID', 'REPAYMENT') AND status = 'CONFIRMED'
            """)
            total_repaid = float(cursor.fetchone()[0])

            # Total Customers Count
            cursor.execute("SELECT COUNT(*) FROM customers")
            total_customers = cursor.fetchone()[0]

            # Customers with pending balance (> 0)
            cursor.execute("SELECT COUNT(*) FROM customers WHERE current_balance > 0")
            pending_customers = cursor.fetchone()[0]

            # Net Outstanding Balance across customers
            cursor.execute("SELECT COALESCE(SUM(current_balance), 0.0) FROM customers WHERE current_balance > 0")
            total_outstanding = float(cursor.fetchone()[0])

            # Fetch customer list with aggregated credit and payment figures
            sql = """
                SELECT 
                    c.id, c.name, c.kannada_name, c.phone, c.address, c.current_balance,
                    strftime('%Y-%m-%d %H:%M', c.created_at) as created_at,
                    COALESCE((
                        SELECT SUM(total_amount) FROM transactions 
                        WHERE customer_id = c.id AND tx_type = 'CREDIT_GIVEN' AND status = 'CONFIRMED'
                    ), 0.0) as total_credit,
                    COALESCE((
                        SELECT SUM(total_amount) FROM transactions 
                        WHERE customer_id = c.id AND tx_type IN ('CREDIT_REPAID', 'REPAYMENT') AND status = 'CONFIRMED'
                    ), 0.0) as total_paid
                FROM customers c
            """
            params = []
            if search_query:
                sql += " WHERE LOWER(c.name) LIKE ? OR LOWER(COALESCE(c.kannada_name, '')) LIKE ? OR c.phone LIKE ?"
                wildcard = f"%{search_query}%"
                params.extend([wildcard, wildcard, wildcard])

            sql += " ORDER BY c.current_balance DESC, c.name ASC"

            cursor.execute(sql, params)
            customers = [dict(row) for row in cursor.fetchall()]

        return jsonify({
            "success": True,
            "udhari_summary": {
                "total_credit_given": total_credit_given,
                "total_repaid": total_repaid,
                "total_outstanding": total_outstanding,
                "total_customers": total_customers,
                "pending_customers": pending_customers
            },
            "customers": customers
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/customers', methods=['POST'])
def add_customer():
    """Adds a new customer to the Khata registry."""
    try:
        data = request.get_json(silent=True) or {}
        name = (data.get('name') or '').strip()
        phone = (data.get('phone') or '').strip()
        address = (data.get('address') or '').strip()
        kannada_name = (data.get('kannada_name') or '').strip()

        if not name:
            return jsonify({
                "success": False,
                "error": "Customer name is mandatory."
            }), 400

        with get_db() as conn:
            cursor = conn.cursor()

            # Prevent duplicate customer names
            cursor.execute("SELECT id FROM customers WHERE LOWER(name) = LOWER(?)", (name,))
            if cursor.fetchone():
                return jsonify({
                    "success": False,
                    "error": f"A customer named '{name}' already exists."
                }), 400

            cursor.execute("""
                INSERT INTO customers (name, kannada_name, phone, address, current_balance)
                VALUES (?, ?, ?, ?, 0.0)
            """, (name, kannada_name or None, phone or None, address or None))
            new_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('CREATE_CUSTOMER', ?)
            """, (f"Customer created: ID {new_id}, Name: {name}",))

            conn.commit()

        return jsonify({
            "success": True,
            "customer_id": new_id,
            "message": f"Customer '{name}' added successfully to Khata."
        }), 201
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/customers/<int:customer_id>', methods=['PUT'])
def edit_customer(customer_id):
    """Edits customer profile information."""
    try:
        data = request.get_json(silent=True) or {}
        name = (data.get('name') or '').strip()
        phone = (data.get('phone') or '').strip()
        address = (data.get('address') or '').strip()
        kannada_name = (data.get('kannada_name') or '').strip()

        if not name:
            return jsonify({
                "success": False,
                "error": "Customer name cannot be empty."
            }), 400

        with get_db() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT id FROM customers WHERE id = ?", (customer_id,))
            if not cursor.fetchone():
                return jsonify({"success": False, "error": "Customer not found."}), 404

            # Check if name collides with another customer
            cursor.execute("SELECT id FROM customers WHERE LOWER(name) = LOWER(?) AND id != ?", (name, customer_id))
            if cursor.fetchone():
                return jsonify({
                    "success": False,
                    "error": f"Another customer named '{name}' already exists."
                }), 400

            cursor.execute("""
                UPDATE customers
                SET name = ?, kannada_name = ?, phone = ?, address = ?
                WHERE id = ?
            """, (name, kannada_name or None, phone or None, address or None, customer_id))

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('UPDATE_CUSTOMER', ?)
            """, (f"Customer updated: ID {customer_id}, New Name: {name}",))

            conn.commit()

        return jsonify({
            "success": True,
            "message": f"Customer '{name}' updated successfully."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/customers/<int:customer_id>', methods=['DELETE'])
def delete_customer(customer_id):
    """Deletes a customer from registry with confirmation and preserves transaction history."""
    try:
        force = request.args.get('force', 'false').lower() == 'true'

        with get_db() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT name, current_balance FROM customers WHERE id = ?", (customer_id,))
            cust = cursor.fetchone()
            if not cust:
                return jsonify({"success": False, "error": "Customer not found."}), 404

            name = cust['name']
            balance = float(cust['current_balance'])

            # Safety check: if customer has outstanding debt, require explicit confirmation
            if balance > 0 and not force:
                return jsonify({
                    "success": False,
                    "requires_confirmation": True,
                    "error": f"Customer '{name}' has an outstanding Khata balance of ₹{balance:,.2f}. Please clear the balance or confirm deletion."
                }), 400

            # Delete customer record (foreign key ON DELETE SET NULL preserves transactions)
            cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('DELETE_CUSTOMER', ?)
            """, (f"Customer deleted: ID {customer_id}, Name: {name}, Balance at deletion: ₹{balance:,.2f}",))

            conn.commit()

        return jsonify({
            "success": True,
            "message": f"Customer '{name}' removed. Past transaction history is preserved."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/customers/<int:customer_id>/transactions', methods=['GET'])
def get_customer_transactions(customer_id):
    """Returns the dedicated transaction ledger (passbook) for a specific customer."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                SELECT id, name, kannada_name, phone, address, current_balance,
                       strftime('%Y-%m-%d %H:%M', created_at) as created_at
                FROM customers WHERE id = ?
            """, (customer_id,))
            cust = cursor.fetchone()

            if not cust:
                return jsonify({"success": False, "error": "Customer not found."}), 404

            # Customer transactions ledger
            cursor.execute("""
                SELECT id, tx_type, total_amount, amount_paise, description, raw_voice_input,
                       language, status, strftime('%Y-%m-%d %H:%M', created_at) as created_at
                FROM transactions
                WHERE customer_id = ? AND status = 'CONFIRMED'
                ORDER BY id DESC
            """, (customer_id,))
            txs = [dict(row) for row in cursor.fetchall()]

            # Calculate customer totals
            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE customer_id = ? AND tx_type = 'CREDIT_GIVEN' AND status = 'CONFIRMED'
            """, (customer_id,))
            cust_total_credit = float(cursor.fetchone()[0])

            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0.0) FROM transactions
                WHERE customer_id = ? AND tx_type IN ('CREDIT_REPAID', 'REPAYMENT') AND status = 'CONFIRMED'
            """, (customer_id,))
            cust_total_repaid = float(cursor.fetchone()[0])

        return jsonify({
            "success": True,
            "customer": dict(cust),
            "summary": {
                "total_credit": cust_total_credit,
                "total_repaid": cust_total_repaid,
                "outstanding_balance": cust['current_balance']
            },
            "transactions": txs
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/customers/<int:customer_id>/repay', methods=['POST'])
def record_customer_repayment(customer_id):
    """Directly records a customer repayment from the customer passbook or table."""
    try:
        data = request.get_json(silent=True) or {}
        amount = data.get('amount')
        description = (data.get('description') or '').strip()

        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Repayment amount must be a valid number."}), 400

        if amount <= 0:
            return jsonify({"success": False, "error": "Repayment amount must be greater than zero."}), 400

        with get_db() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT id, name, current_balance FROM customers WHERE id = ?", (customer_id,))
            cust = cursor.fetchone()
            if not cust:
                return jsonify({"success": False, "error": "Customer not found."}), 404

            name = cust['name']
            curr_balance = float(cust['current_balance'])

            # RULE: Repayment cannot exceed outstanding balance
            if curr_balance <= 0:
                return jsonify({
                    "success": False,
                    "error": f"Customer '{name}' has no outstanding credit to repay (balance: ₹{curr_balance:.2f})."
                }), 400

            if amount > curr_balance:
                return jsonify({
                    "success": False,
                    "error": f"Repayment amount (₹{amount:.2f}) cannot exceed '{name}' outstanding balance of ₹{curr_balance:.2f}."
                }), 400

            new_balance = round(curr_balance - amount, 2)
            amount_paise = int(round(amount * 100))

            # Update customer balance
            cursor.execute("UPDATE customers SET current_balance = ? WHERE id = ?", (new_balance, customer_id))

            # Record confirmed transaction (NOT a sale)
            desc_text = description or f"Repayment received from {name}"
            cursor.execute("""
                INSERT INTO transactions (tx_type, customer_id, total_amount, amount_paise, description, raw_voice_input, language, status)
                VALUES ('CREDIT_REPAID', ?, ?, ?, ?, ?, 'en-IN', 'CONFIRMED')
            """, (customer_id, amount, amount_paise, desc_text, f"{name} paid {amount}"))
            tx_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('CUSTOMER_REPAYMENT', ?)
            """, (f"Repayment: Tx #{tx_id}, Customer: {name}, Amount: ₹{amount:.2f}, New Balance: ₹{new_balance:.2f}",))

            conn.commit()

        return jsonify({
            "success": True,
            "transaction_id": tx_id,
            "customer_name": name,
            "repayment_amount": amount,
            "new_balance": new_balance,
            "message": f"Recorded repayment of ₹{amount:,.2f} for {name}. Remaining balance: ₹{new_balance:,.2f}"
        }), 201
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/customers/<int:customer_id>/credit', methods=['POST'])
def record_customer_credit(customer_id):
    """Directly records new credit (Udhari) given to a customer."""
    try:
        data = request.get_json(silent=True) or {}
        amount = data.get('amount')
        description = (data.get('description') or '').strip()

        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "Credit amount must be a valid number."}), 400

        if amount <= 0:
            return jsonify({"success": False, "error": "Credit amount must be greater than zero."}), 400

        with get_db() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT id, name, current_balance FROM customers WHERE id = ?", (customer_id,))
            cust = cursor.fetchone()
            if not cust:
                return jsonify({"success": False, "error": "Customer not found."}), 404

            name = cust['name']
            curr_balance = float(cust['current_balance'])
            new_balance = round(curr_balance + amount, 2)
            amount_paise = int(round(amount * 100))

            # Update customer balance
            cursor.execute("UPDATE customers SET current_balance = ? WHERE id = ?", (new_balance, customer_id))

            # Record confirmed transaction (NOT a sale)
            desc_text = description or f"Credit given to {name}"
            cursor.execute("""
                INSERT INTO transactions (tx_type, customer_id, total_amount, amount_paise, description, raw_voice_input, language, status)
                VALUES ('CREDIT_GIVEN', ?, ?, ?, ?, ?, 'en-IN', 'CONFIRMED')
            """, (customer_id, amount, amount_paise, desc_text, f"Credit {amount} to {name}"))
            tx_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('CUSTOMER_CREDIT_GIVEN', ?)
            """, (f"Credit given: Tx #{tx_id}, Customer: {name}, Amount: ₹{amount:.2f}, New Balance: ₹{new_balance:.2f}",))

            conn.commit()

        return jsonify({
            "success": True,
            "transaction_id": tx_id,
            "customer_name": name,
            "credit_amount": amount,
            "new_balance": new_balance,
            "message": f"Added credit of ₹{amount:,.2f} to {name}. New balance: ₹{new_balance:,.2f}"
        }), 201
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# -------------------------------------------------------------
# PHASE 6: INVENTORY MANAGEMENT ENDPOINTS
# -------------------------------------------------------------

@api_bp.route('/inventory', methods=['GET'])
def get_inventory():
    """Returns inventory items with search, category filtering, low-stock filter, and KPI stats."""
    try:
        search_query = request.args.get('q', '').strip()
        category_filter = request.args.get('category', '').strip()
        low_stock_only = request.args.get('low_stock', '').lower() == 'true'

        with get_db() as conn:
            cursor = conn.cursor()

            sql = """
                SELECT id, name, kannada_name, category, aliases, purchase_price,
                       unit_price AS selling_price, stock_qty, unit, min_stock_alert,
                       (stock_qty <= min_stock_alert) AS is_low_stock,
                       (stock_qty * unit_price) AS stock_value,
                       (stock_qty * purchase_price) AS cost_value,
                       created_at
                FROM inventory_items
                WHERE 1=1
            """
            params = []

            if search_query:
                sql += " AND (LOWER(name) LIKE ? OR LOWER(kannada_name) LIKE ? OR LOWER(aliases) LIKE ?)"
                term = f"%{search_query.lower()}%"
                params.extend([term, term, term])

            if category_filter and category_filter != 'ALL':
                sql += " AND category = ?"
                params.append(category_filter)

            if low_stock_only:
                sql += " AND stock_qty <= min_stock_alert"

            sql += " ORDER BY is_low_stock DESC, name ASC"
            cursor.execute(sql, params)
            items = [dict(row) for row in cursor.fetchall()]

            # Overall Inventory KPI Stats
            cursor.execute("SELECT COUNT(*) FROM inventory_items")
            total_products = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM inventory_items WHERE stock_qty <= min_stock_alert")
            low_stock_count = cursor.fetchone()[0]

            cursor.execute("SELECT COALESCE(SUM(stock_qty * unit_price), 0.0), COALESCE(SUM(stock_qty * purchase_price), 0.0) FROM inventory_items")
            val_row = cursor.fetchone()
            total_stock_value = float(val_row[0])
            total_cost_value = float(val_row[1])

            cursor.execute("SELECT DISTINCT category FROM inventory_items WHERE category IS NOT NULL AND category != '' ORDER BY category ASC")
            categories = [r[0] for r in cursor.fetchall()]

        return jsonify({
            "success": True,
            "inventory": items,
            "stats": {
                "total_products": total_products,
                "low_stock_count": low_stock_count,
                "total_stock_value": total_stock_value,
                "total_cost_value": total_cost_value,
                "categories": categories
            }
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory', methods=['POST'])
def add_product():
    """Adds a new inventory product with initial stock and safe validation."""
    try:
        data = request.get_json(silent=True) or {}
        name = str(data.get('name', '')).strip()
        kannada_name = str(data.get('kannada_name', '')).strip() or None
        category = str(data.get('category', 'General')).strip() or 'General'
        aliases = str(data.get('aliases', '')).strip() or None
        unit = str(data.get('unit', 'kg')).strip() or 'kg'

        if not name:
            return jsonify({"success": False, "error": "Product name is required."}), 400

        try:
            purchase_price = float(data.get('purchase_price', 0.0))
            selling_price = float(data.get('selling_price', data.get('unit_price', 0.0)))
            stock_qty = float(data.get('stock_qty', 0.0))
            min_stock_alert = float(data.get('min_stock_alert', 5.0))
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid numeric values for prices or stock quantity."}), 400

        if purchase_price < 0 or selling_price <= 0:
            return jsonify({"success": False, "error": "Selling price must be greater than 0, and purchase price cannot be negative."}), 400

        if stock_qty < 0:
            return jsonify({"success": False, "error": "Initial stock quantity cannot be negative."}), 400

        if min_stock_alert < 0:
            return jsonify({"success": False, "error": "Minimum stock alert threshold cannot be negative."}), 400

        with get_db() as conn:
            cursor = conn.cursor()

            # Check unique name
            cursor.execute("SELECT id FROM inventory_items WHERE LOWER(name) = LOWER(?)", (name,))
            if cursor.fetchone():
                return jsonify({"success": False, "error": f"A product with the name '{name}' already exists."}), 409

            cursor.execute("""
                INSERT INTO inventory_items (name, kannada_name, category, aliases, purchase_price, unit_price, stock_qty, unit, min_stock_alert)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (name, kannada_name, category, aliases, purchase_price, selling_price, stock_qty, unit, min_stock_alert))
            item_id = cursor.lastrowid

            # Log opening stock movement if stock > 0
            if stock_qty > 0:
                cursor.execute("""
                    INSERT INTO stock_movements (item_id, movement_type, quantity, previous_stock, new_stock, unit_cost, notes)
                    VALUES (?, 'IN', ?, 0.0, ?, ?, 'Initial opening stock')
                """, (item_id, stock_qty, stock_qty, purchase_price))

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('ADD_PRODUCT', ?)
            """, (f"Added product #{item_id}: {name}, Stock: {stock_qty} {unit}, Price: ₹{selling_price}",))

            conn.commit()

        return jsonify({
            "success": True,
            "product_id": item_id,
            "message": f"Product '{name}' added successfully."
        }), 201
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory/<int:item_id>', methods=['GET'])
def get_product(item_id):
    """Returns details of a specific product and its recent stock movements."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, kannada_name, category, aliases, purchase_price,
                       unit_price AS selling_price, stock_qty, unit, min_stock_alert,
                       (stock_qty <= min_stock_alert) AS is_low_stock, created_at
                FROM inventory_items WHERE id = ?
            """, (item_id,))
            item = cursor.fetchone()
            if not item:
                return jsonify({"success": False, "error": "Product not found."}), 404

            cursor.execute("""
                SELECT id, movement_type, quantity, previous_stock, new_stock, unit_cost, notes, created_at
                FROM stock_movements
                WHERE item_id = ?
                ORDER BY id DESC LIMIT 20
            """, (item_id,))
            movements = [dict(r) for r in cursor.fetchall()]

        return jsonify({
            "success": True,
            "product": dict(item),
            "movements": movements
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory/<int:item_id>', methods=['PUT'])
def update_product(item_id):
    """Updates an existing product's metadata, prices, and alert thresholds."""
    try:
        data = request.get_json(silent=True) or {}
        name = str(data.get('name', '')).strip()
        kannada_name = str(data.get('kannada_name', '')).strip() or None
        category = str(data.get('category', 'General')).strip() or 'General'
        aliases = str(data.get('aliases', '')).strip() or None
        unit = str(data.get('unit', 'kg')).strip() or 'kg'

        if not name:
            return jsonify({"success": False, "error": "Product name is required."}), 400

        try:
            purchase_price = float(data.get('purchase_price', 0.0))
            selling_price = float(data.get('selling_price', data.get('unit_price', 0.0)))
            min_stock_alert = float(data.get('min_stock_alert', 5.0))
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid numeric values for prices or alert threshold."}), 400

        if purchase_price < 0 or selling_price <= 0:
            return jsonify({"success": False, "error": "Selling price must be greater than 0, and purchase price cannot be negative."}), 400

        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM inventory_items WHERE id = ?", (item_id,))
            if not cursor.fetchone():
                return jsonify({"success": False, "error": "Product not found."}), 404

            # Duplicate name check for other products
            cursor.execute("SELECT id FROM inventory_items WHERE LOWER(name) = LOWER(?) AND id != ?", (name, item_id))
            if cursor.fetchone():
                return jsonify({"success": False, "error": f"Another product with the name '{name}' already exists."}), 409

            cursor.execute("""
                UPDATE inventory_items
                SET name = ?, kannada_name = ?, category = ?, aliases = ?,
                    purchase_price = ?, unit_price = ?, unit = ?, min_stock_alert = ?
                WHERE id = ?
            """, (name, kannada_name, category, aliases, purchase_price, selling_price, unit, min_stock_alert, item_id))

            conn.commit()

        return jsonify({
            "success": True,
            "message": f"Product '{name}' updated successfully."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory/<int:item_id>', methods=['DELETE'])
def delete_product(item_id):
    """Deletes an inventory item and logs the action."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name, stock_qty, unit FROM inventory_items WHERE id = ?", (item_id,))
            item = cursor.fetchone()
            if not item:
                return jsonify({"success": False, "error": "Product not found."}), 404

            cursor.execute("DELETE FROM inventory_items WHERE id = ?", (item_id,))
            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('DELETE_PRODUCT', ?)
            """, (f"Deleted product #{item_id}: {item['name']} (Stock was: {item['stock_qty']} {item['unit']})",))

            conn.commit()

        return jsonify({
            "success": True,
            "message": f"Product '{item['name']}' deleted successfully."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory/<int:item_id>/stock-in', methods=['POST'])
def stock_in(item_id):
    """Records new incoming stock, updates available quantity, and maintains movement log."""
    try:
        data = request.get_json(silent=True) or {}
        try:
            qty = float(data.get('quantity', 0.0))
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid quantity provided."}), 400

        if qty <= 0:
            return jsonify({"success": False, "error": "Stock-in quantity must be greater than zero."}), 400

        unit_cost = float(data.get('unit_cost', 0.0) or 0.0)
        notes = str(data.get('notes', 'Stock added')).strip()

        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, stock_qty, unit, purchase_price FROM inventory_items WHERE id = ?", (item_id,))
            item = cursor.fetchone()
            if not item:
                return jsonify({"success": False, "error": "Product not found."}), 404

            prev_stock = float(item['stock_qty'])
            new_stock = prev_stock + qty
            cost = unit_cost if unit_cost > 0 else float(item['purchase_price'])

            # Update item stock
            cursor.execute("UPDATE inventory_items SET stock_qty = ? WHERE id = ?", (new_stock, item_id))

            # Record stock movement
            cursor.execute("""
                INSERT INTO stock_movements (item_id, movement_type, quantity, previous_stock, new_stock, unit_cost, notes)
                VALUES (?, 'IN', ?, ?, ?, ?, ?)
            """, (item_id, qty, prev_stock, new_stock, cost, notes))

            conn.commit()

        return jsonify({
            "success": True,
            "product_name": item['name'],
            "previous_stock": prev_stock,
            "new_stock": new_stock,
            "unit": item['unit'],
            "message": f"Added {qty:g} {item['unit']} to '{item['name']}'. New stock: {new_stock:g} {item['unit']}."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory/<int:item_id>/stock-out', methods=['POST'])
def stock_out(item_id):
    """Records stock reduction (damaged, shrinkage, adjustment) with strict negative stock prevention."""
    try:
        data = request.get_json(silent=True) or {}
        try:
            qty = float(data.get('quantity', 0.0))
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid quantity provided."}), 400

        if qty <= 0:
            return jsonify({"success": False, "error": "Stock-out quantity must be greater than zero."}), 400

        reason = str(data.get('reason', 'Stock reduction')).strip()
        notes = str(data.get('notes', '')).strip()
        full_note = f"{reason} - {notes}" if notes else reason

        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, stock_qty, unit, purchase_price FROM inventory_items WHERE id = ?", (item_id,))
            item = cursor.fetchone()
            if not item:
                return jsonify({"success": False, "error": "Product not found."}), 404

            prev_stock = float(item['stock_qty'])

            # Strict validation: Do not allow negative stock
            if qty > prev_stock:
                return jsonify({
                    "success": False,
                    "error": f"Cannot deduct {qty:g} {item['unit']}. Current available stock is only {prev_stock:g} {item['unit']}."
                }), 400

            new_stock = prev_stock - qty

            # Update item stock
            cursor.execute("UPDATE inventory_items SET stock_qty = ? WHERE id = ?", (new_stock, item_id))

            # Record stock movement
            cursor.execute("""
                INSERT INTO stock_movements (item_id, movement_type, quantity, previous_stock, new_stock, unit_cost, notes)
                VALUES (?, 'OUT', ?, ?, ?, ?, ?)
            """, (item_id, qty, prev_stock, new_stock, float(item['purchase_price']), full_note))

            conn.commit()

        return jsonify({
            "success": True,
            "product_name": item['name'],
            "previous_stock": prev_stock,
            "new_stock": new_stock,
            "unit": item['unit'],
            "message": f"Deducted {qty:g} {item['unit']} from '{item['name']}'. Remaining stock: {new_stock:g} {item['unit']}."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/inventory/<int:item_id>/movements', methods=['GET'])
def get_product_movements(item_id):
    """Returns chronological movement history for a specific inventory product."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, movement_type, quantity, previous_stock, new_stock, unit_cost, notes, created_at
                FROM stock_movements
                WHERE item_id = ?
                ORDER BY id DESC LIMIT 50
            """, (item_id,))
            movements = [dict(r) for r in cursor.fetchall()]
        return jsonify({"success": True, "movements": movements}), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# -------------------------------------------------------------
# PHASE 7: VOICE BUSINESS INTELLIGENCE ENDPOINTS
# -------------------------------------------------------------

@api_bp.route('/voice-query', methods=['POST'])
def voice_business_query_endpoint():
    """Processes practical voice or text business inquiries against SQLite data."""
    try:
        data = request.get_json(silent=True) or {}
        query = str(data.get('query', '')).strip()
        language = str(data.get('language', 'en-IN')).strip()

        if not query:
            return jsonify({
                "success": False,
                "error": "Query text is required."
            }), 400

        with get_db() as conn:
            result = process_business_query(query, language=language, conn=conn)

        return jsonify({
            "success": True,
            "is_business_query": True,
            **result
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# -------------------------------------------------------------
# PHASE 8: SETTINGS & DATA EXPORT ENDPOINTS
# -------------------------------------------------------------

@api_bp.route('/settings', methods=['GET'])
def get_settings():
    """Returns all current shop settings and system preferences."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT key, value FROM shop_settings")
            rows = cursor.fetchall()
            settings_dict = {row['key']: row['value'] for row in rows}

        return jsonify({
            "success": True,
            "settings": settings_dict
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/settings', methods=['POST'])
def save_settings():
    """Updates shop settings and preferences."""
    try:
        data = request.get_json(silent=True) or {}
        allowed_keys = [
            'shop_name', 'owner_name', 'phone', 'address',
            'language', 'voice_enabled', 'voice_rate', 'voice_pitch'
        ]

        with get_db() as conn:
            cursor = conn.cursor()
            for key in allowed_keys:
                if key in data:
                    val = str(data[key]).strip()
                    cursor.execute("""
                        INSERT INTO shop_settings (key, value, updated_at)
                        VALUES (?, ?, CURRENT_TIMESTAMP)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
                    """, (key, val))
            conn.commit()

        return jsonify({
            "success": True,
            "message": "Settings saved successfully."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/export/transactions', methods=['GET'])
def export_transactions_csv():
    """Exports all transactions to a downloadable CSV file."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT t.id, t.created_at, t.tx_type, COALESCE(c.name, 'Cash / General') AS customer_name,
                       t.total_amount, t.description, t.raw_voice_input, t.language, t.status
                FROM transactions t
                LEFT JOIN customers c ON t.customer_id = c.id
                ORDER BY t.id DESC
            """)
            rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Transaction ID", "Date Time", "Type", "Customer",
            "Amount (INR)", "Description", "Voice Input", "Language", "Status"
        ])

        for r in rows:
            writer.writerow([
                r['id'], r['created_at'], r['tx_type'], r['customer_name'],
                f"{r['total_amount']:.2f}", r['description'] or '',
                r['raw_voice_input'] or '', r['language'] or '', r['status']
            ])

        output.seek(0)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"vyapaarvoice_transactions_{timestamp}.csv"

        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/export/customers', methods=['GET'])
def export_customers_csv():
    """Exports all customers and current Udhari balances to a downloadable CSV file."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, kannada_name, phone, address, current_balance, created_at
                FROM customers
                ORDER BY current_balance DESC, name ASC
            """)
            rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Customer ID", "Customer Name", "Kannada Name", "Phone",
            "Address", "Outstanding Balance (INR)", "Created Date"
        ])

        for r in rows:
            writer.writerow([
                r['id'], r['name'], r['kannada_name'] or '', r['phone'] or '',
                r['address'] or '', f"{r['current_balance']:.2f}", r['created_at']
            ])

        output.seek(0)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"vyapaarvoice_customers_{timestamp}.csv"

        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/export/products', methods=['GET'])
def export_products_csv():
    """Exports inventory products, stock levels, and valuations to a downloadable CSV file."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, kannada_name, category, purchase_price, unit_price,
                       stock_qty, unit, min_stock_alert, (stock_qty * unit_price) AS valuation
                FROM inventory_items
                ORDER BY category ASC, name ASC
            """)
            rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Product ID", "Product Name", "Kannada Name", "Category",
            "Purchase Price (INR)", "Selling Price (INR)", "Available Stock",
            "Unit", "Min Stock Alert", "Stock Valuation (INR)"
        ])

        for r in rows:
            writer.writerow([
                r['id'], r['name'], r['kannada_name'] or '', r['category'] or 'General',
                f"{r['purchase_price']:.2f}", f"{r['unit_price']:.2f}",
                f"{r['stock_qty']:.2f}", r['unit'], f"{r['min_stock_alert']:.2f}",
                f"{r['valuation']:.2f}"
            ])

        output.seek(0)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"vyapaarvoice_inventory_{timestamp}.csv"

        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/settings/reset-data', methods=['POST'])
def reset_account_data():
    """Resets test data back to clean prototype baseline. Requires explicit confirmation 'RESET'."""
    try:
        data = request.get_json(silent=True) or {}
        confirmation = str(data.get('confirmation', '')).strip()

        if confirmation != 'RESET':
            return jsonify({
                "success": False,
                "error": "Confirmation code 'RESET' is required to clear and reset account data."
            }), 400

        with get_db() as conn:
            cursor = conn.cursor()

            # Clean test transactions
            cursor.execute("DELETE FROM transaction_items")
            cursor.execute("DELETE FROM transactions")
            cursor.execute("DELETE FROM stock_movements")

            # Reset customer balances to 0
            cursor.execute("UPDATE customers SET current_balance = 0.0")

            # Set Ramesh Kumar baseline balance for demo
            cursor.execute("UPDATE customers SET current_balance = 300.0 WHERE name LIKE '%Ramesh%'")
            cursor.execute("UPDATE customers SET current_balance = 500.0 WHERE name LIKE '%Anand%'")
            cursor.execute("UPDATE customers SET current_balance = 120.0 WHERE name LIKE '%Manjunath%'")

            # Insert clean baseline transactions
            cursor.execute("""
                INSERT INTO transactions (tx_type, total_amount, amount_paise, description, raw_voice_input, status)
                VALUES ('SALE', 120.0, 12000, '2kg Sona Masoori Rice cash sale', '2 kg akki sale aaythu', 'CONFIRMED')
            """)
            cursor.execute("""
                INSERT INTO transactions (tx_type, total_amount, amount_paise, description, raw_voice_input, status)
                VALUES ('EXPENSE', 40.0, 4000, 'Tea and snacks for shop', 'Chaha kharchu 40 rupayi', 'CONFIRMED')
            """)

            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES ('RESET_DATA', 'Database reset to clean prototype baseline by merchant confirmation.')
            """)

            conn.commit()

        return jsonify({
            "success": True,
            "message": "Demo data successfully reset to clean baseline."
        }), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@api_bp.route('/settings/logout', methods=['POST'])
def logout_demo():
    """Demo-session exit endpoint."""
    return jsonify({
        "success": True,
        "message": "Demo session ended. State cleared."
    }), 200


# -------------------------------------------------------------
# CORE TRANSACTION & VOICE NLP PROCESSING ENDPOINTS
# -------------------------------------------------------------

@api_bp.route('/parse-speech', methods=['POST'])
def parse_speech_endpoint():
    """Speech text processing endpoint (Phase 2 & Phase 4 & Phase 7).

    Detects if input is a Business Intelligence query or financial transaction.
    If financial transaction: cleans, normalizes, extracts intents/entities, validates.
    Does NOT save to database.
    """
    try:
        data = request.get_json(silent=True) or {}
        transcript = data.get('transcript', '')
        language = data.get('language', 'en-IN')

        if not transcript or not transcript.strip():
            return jsonify({
                "success": False,
                "error": "Missing 'transcript' field in request payload."
            }), 400

        # Phase 7 Voice BI auto-detection
        if is_business_query(transcript):
            with get_db() as conn:
                bi_result = process_business_query(transcript, language=language, conn=conn)
            return jsonify({
                "success": True,
                "is_business_query": True,
                "data": bi_result
            }), 200

        result = process_speech(transcript)
        return jsonify({
            "success": True,
            "is_business_query": False,
            "data": result
        }), 200
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route('/transactions/confirm', methods=['POST'])
def confirm_transaction():
    """Confirmed Transaction commit endpoint.

    Saves the merchant-approved transaction into the SQLite database and adjusts
    customer credit (khata) balances accordingly.

    Guarantees:
    - Idempotency / duplicate save prevention within 5 seconds
    - Repayments cannot exceed customer outstanding balance
    - Credit given is strictly isolated from sales
    - Stores amount in integer paise and decimal rupees
    """
    try:
        data = request.get_json(silent=True) or {}
        intent = data.get('intent', '').strip().upper()
        amount = data.get('amount')
        customer_name = (data.get('customer_name') or '').strip()
        description = (data.get('description') or '').strip()
        raw_voice_input = (data.get('raw_voice_input') or '').strip()
        language = (data.get('language') or 'kn-IN').strip()

        # Canonicalize intent
        db_tx_type = 'CREDIT_REPAID' if intent in ('REPAYMENT', 'CREDIT_REPAID') else intent

        if intent not in ('SALE', 'EXPENSE', 'CREDIT_GIVEN', 'REPAYMENT', 'CREDIT_REPAID'):
            return jsonify({
                "success": False,
                "error": f"Invalid transaction type: '{intent}'."
            }), 400

        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return jsonify({
                "success": False,
                "error": "Transaction amount must be a valid number."
            }), 400

        if amount <= 0:
            return jsonify({
                "success": False,
                "error": "Transaction amount must be greater than zero."
            }), 400

        if intent in ('CREDIT_GIVEN', 'REPAYMENT', 'CREDIT_REPAID') and not customer_name:
            return jsonify({
                "success": False,
                "error": "Customer name is mandatory for Credit and Repayment transactions."
            }), 400

        amount_paise = int(round(amount * 100))

        with get_db() as conn:
            cursor = conn.cursor()
            customer_id = None
            new_balance = None

            # Handle customer linkage and khata balance adjustment
            if customer_name:
                cursor.execute(
                    """SELECT id, name, current_balance FROM customers
                       WHERE LOWER(name) = LOWER(?)
                          OR LOWER(kannada_name) = LOWER(?)
                          OR LOWER(name) LIKE ?
                       ORDER BY id ASC LIMIT 1""",
                    (customer_name, customer_name, f"{customer_name.lower()}%")
                )
                row = cursor.fetchone()
                if row:
                    customer_id = row['id']
                    curr_balance = float(row['current_balance'])
                    actual_cust_name = row['name']
                else:
                    # Auto-register new customer in Khata
                    cursor.execute(
                        "INSERT INTO customers (name, current_balance) VALUES (?, 0.0)",
                        (customer_name,)
                    )
                    customer_id = cursor.lastrowid
                    curr_balance = 0.0
                    actual_cust_name = customer_name

                # RULE: Repayment cannot exceed customer's outstanding balance
                if intent in ('REPAYMENT', 'CREDIT_REPAID'):
                    if curr_balance <= 0:
                        return jsonify({
                            "success": False,
                            "error": f"Customer '{actual_cust_name}' has no outstanding credit to repay (current balance: ₹{curr_balance:.2f})."
                        }), 400
                    if amount > curr_balance:
                        return jsonify({
                            "success": False,
                            "error": f"Repayment amount (₹{amount:.2f}) cannot exceed '{actual_cust_name}' outstanding balance of ₹{curr_balance:.2f}."
                        }), 400

                    new_balance = round(curr_balance - amount, 2)
                    cursor.execute(
                        "UPDATE customers SET current_balance = ? WHERE id = ?",
                        (new_balance, customer_id)
                    )

                elif intent == 'CREDIT_GIVEN':
                    new_balance = round(curr_balance + amount, 2)
                    cursor.execute(
                        "UPDATE customers SET current_balance = ? WHERE id = ?",
                        (new_balance, customer_id)
                    )

            # RULE: Duplicate save prevention (check if identical save occurred within 5 seconds)
            cursor.execute("""
                SELECT id, total_amount, description, created_at FROM transactions
                WHERE tx_type = ? AND total_amount = ? AND raw_voice_input = ?
                  AND status = 'CONFIRMED'
                  AND (customer_id = ? OR (customer_id IS NULL AND ? IS NULL))
                  AND datetime(created_at, 'localtime') >= datetime('now', 'localtime', '-5 seconds')
                ORDER BY id DESC LIMIT 1
            """, (db_tx_type, amount, raw_voice_input, customer_id, customer_id))
            duplicate_tx = cursor.fetchone()

            if duplicate_tx:
                return jsonify({
                    "success": True,
                    "transaction_id": duplicate_tx['id'],
                    "intent": intent,
                    "amount": amount,
                    "customer_name": customer_name,
                    "new_balance": new_balance,
                    "duplicate_prevented": True,
                    "message": f"Duplicate click prevented. Transaction already recorded for ₹{amount:,.2f}"
                }), 200

            # Insert confirmed transaction
            if not description:
                description = f"{intent.replace('_', ' ').title()} recorded"

            cursor.execute("""
                INSERT INTO transactions (tx_type, customer_id, total_amount, amount_paise, description, raw_voice_input, language, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMED')
            """, (db_tx_type, customer_id, amount, amount_paise, description, raw_voice_input, language))
            tx_id = cursor.lastrowid

            # Insert audit trail
            cursor.execute("""
                INSERT INTO audit_logs (action, details)
                VALUES (?, ?)
            """, (f"CONFIRMED_{intent}", f"ID: {tx_id}, Amount: {amount} (Paise: {amount_paise}), Customer: {customer_name}, Voice: {raw_voice_input}"))

            conn.commit()

        return jsonify({
            "success": True,
            "transaction_id": tx_id,
            "intent": intent,
            "amount": amount,
            "amount_paise": amount_paise,
            "customer_name": customer_name,
            "new_balance": new_balance,
            "duplicate_prevented": False,
            "message": f"Successfully saved {intent.replace('_', ' ').lower()} of ₹{amount:,.2f}"
        }), 201

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
