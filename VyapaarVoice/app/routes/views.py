from flask import Blueprint, render_template

views_bp = Blueprint('views', __name__)

@views_bp.route('/')
def index():
    """Serves the main Voice Assistant & Business Dashboard."""
    return render_template('index.html')

@views_bp.route('/customers')
def customers():
    """Serves the Customer & Udhari (Khata) Management page."""
    return render_template('customers.html')

@views_bp.route('/inventory')
def inventory():
    """Serves the Inventory & Stock Management page."""
    return render_template('inventory.html')

@views_bp.route('/settings')
def settings():
    """Serves the Settings, Shop Profile & Data Export page."""
    return render_template('settings.html')
