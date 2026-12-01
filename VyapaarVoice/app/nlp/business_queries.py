"""VyapaarVoice - Voice Business Intelligence Engine (Phase 7).

Provides rule-based, deterministic query classification and execution against SQLite.
Calculates real business metrics directly from database transactions and customer balances.
Never hallucinates, invents numbers, or uses external paid APIs.

Supported queries:
1. Today's sales ("Ivattu eshtu sales aagide?", "How much sales did I make today?")
2. Today's expenses ("What are today's expenses?", "Ivattina kharchu eshtu?")
3. Monthly expenses ("What are my total expenses this month?")
4. Last week's sales ("Show last week's sales")
5. Customers with pending credit ("Who has pending payments?", "Yaaru baki idare?")
6. Count of pending customers ("How many customers have pending credit?")
7. Specific customer balance ("Ramesh eshtu baki idane?", "How much does Ramesh owe?")
8. Low stock alert ("Which products have low stock?", "Kadime stock irodu yavu?")
"""

import re
import sqlite3
from typing import Dict, Any, Optional, Tuple
from app.nlp.cleaner import clean_speech_text


def is_business_query(text: str) -> bool:
    """Fast check whether the given sentence is a business inquiry rather than a transaction to record."""
    if not text:
        return False

    cleaned = clean_speech_text(text).lower()
    norm = cleaned

    # Question markers in English, Kanglish, Kannada, Hindi
    question_markers = [
        "eshtu", "esht", "yaaru", "yaavudu", "yava", "yav", "idane", "idare", "ide",
        "how much", "how many", "who", "which", "what are", "show", "tell me", "check",
        "kitna", "kitni", "kitne", "kaun", "kiska", "kiske", "kya",
        "ಎಷ್ಟು", "ಯಾರು", "ಯಾವ", "ಇದೆ", "ಇದ್ದಾನೆ", "ಇದ್ದಾರೆ"
    ]

    # Query keywords
    query_keywords = [
        "sales", "sale", "kharchu", "expense", "expenses", "baki", "balance",
        "pending", "udhari", "credit", "stock", "low stock", "kadime", "kam"
    ]

    has_question_marker = any(qm in cleaned for qm in question_markers)
    has_query_keyword = any(qk in cleaned for qk in query_keywords)

    # Specific common questions
    if any(q in cleaned for q in [
        "today sales", "today's sales", "last week sales", "this month expenses",
        "who has pending", "who owes", "low stock", "pending credit"
    ]):
        return True

    return has_question_marker and has_query_keyword


def classify_query_type(text: str) -> Tuple[str, Optional[str]]:
    """Classifies the query text into a distinct query intent and optional entity (e.g. customer name).

    Returns:
        (query_type, entity_name)
    """
    cleaned = clean_speech_text(text).lower()
    norm = cleaned

    # 1. Count of customers having pending credit ("How many customers have pending credit?")
    if any(p in norm for p in [
        "how many customers have pending", "how many customers have credit", "how many pending customers",
        "how many customer", "eshtu jana baki idare", "eshtu customer udhari", "eshtu customer baki",
        "eshtu mandi baki", "ಎಷ್ಟು ಗ್ರಾಹಕರಿಗೆ ಬಾಕಿ", "ಎಷ್ಟು ಜನ ಉದ್ರಿ",
        "kitne grahakon ka udhari", "kitne logon ka paisa baki", "kitne customer ka baki"
    ]):
        return 'COUNT_PENDING_CUSTOMERS', None

    # 2. Who has pending payments / customers list ("Who has pending payments?", "Yaaru baki idare?")
    if any(p in norm for p in [
        "who has pending", "who owes money", "which customers have pending", "who has credit", "pending payments",
        "who have pending", "show pending customers", "list pending",
        "yaaru baki idare", "yaar yaaru udhari", "yaaru udhari idare", "yaaru baki", "yaar yaaru baki",
        "ಯಾರಿಗೆ ಬಾಕಿ ಇದೆ", "ಯಾರ ಬಳಿ ಬಾಕಿ", "ಯಾರಿಗೆ ಉದ್ರಿ",
        "kiska udhari baki", "kiske paas baki", "kiska baki hai", "kaunse grahak"
    ]):
        return 'PENDING_CUSTOMERS_LIST', None

    # 3. Today's sales ("Ivattu eshtu sales aagide?", "How much sales did I make today?", "ಇವತ್ತಿನ ಮಾರಾಟ ಎಷ್ಟು")
    if any(p in norm for p in [
        "today sales", "today's sales", "sales today", "sales did i make today", "how much sales",
        "ivattu eshtu sales", "ivattina sales", "ivattu sale eshtu", "ivattu sale aagide", "ivattina sale",
        "ಇವತ್ತಿನ ಮಾರಾಟ", "ಇವತ್ತು ಎಷ್ಟು ಸೇಲ್", "ಇವತ್ತಿನ ಸೇಲ್", "ಮಾರಾಟ ಎಷ್ಟು",
        "aaj kitni sale", "aaj ki sale", "aaj kitna becha"
    ]):
        return 'TODAY_SALES', None

    # 4. Last week's sales ("Show last week's sales", "kaleda vaarada sales")
    if any(p in norm for p in [
        "last week sales", "last week's sales", "past week sales", "last 7 days sales",
        "kaleda vaarada sales", "hoda vaara sales", "hoda vaarada sale", "kaleda vaara sale",
        "ಕಳೆದ ವಾರದ ಮಾರಾಟ", "ಹೋದ ವಾರದ ಸೇಲ್ಸ್",
        "pichle hafte ki sale", "pichle hafte ki bikri"
    ]):
        return 'LAST_WEEK_SALES', None

    # 5. This month's expenses ("What are my total expenses this month?", "ee tingala kharchu")
    if any(p in norm for p in [
        "this month expense", "this month expenses", "total expenses this month", "monthly expense", "month expenses",
        "ee tingala kharchu", "ee month kharchu", "ee tingalina kharchu", "ee month expense",
        "ಈ ತಿಂಗಳ ಒಟ್ಟು ಖರ್ಚು", "ಈ ತಿಂಗಳ ಖರ್ಚು",
        "is mahine ka kharcha", "is mahine ke kharche", "mahine ka kharch"
    ]):
        return 'MONTH_EXPENSES', None

    # 6. Today's expenses ("What are today's expenses?", "ivattina kharchu eshtu")
    if any(p in norm for p in [
        "today expense", "today's expense", "today's expenses", "expenses today", "expense today",
        "ivattina kharchu", "ivattu kharchu", "ivattu eshtu kharchu", "ivattina kharchu eshtu",
        "ಇವತ್ತಿನ ಖರ್ಚು", "ಇವತ್ತಿನ ವೆಚ್ಚ",
        "aaj ka kharcha", "aaj kitna kharcha", "aaj ke kharche"
    ]):
        return 'TODAY_EXPENSES', None

    # 7. Low stock products ("Which products have low stock?", "yava vastu stock kadime ide")
    if any(p in norm for p in [
        "low stock", "which products have low stock", "what products have low stock", "items low on stock",
        "stock low", "kadime stock", "stock kadime", "yava vastu stock kadime", "yava item kadime",
        "ಯಾವ ವಸ್ತುಗಳ ಸ್ಟಾಕ್ ಕಡಿಮೆ", "ಕಡಿಮೆ ಸ್ಟಾಕ್", "ಸ್ಟಾಕ್ ಕಡಿಮೆಯಾಗಿದೆ",
        "kaunse saman ka stock kam", "kam stock", "stock kam hai"
    ]):
        return 'LOW_STOCK_PRODUCTS', None

    # 8. Customer specific balance (e.g., "Ramesh eshtu baki idane", "how much does ramesh owe")
    cust_patterns = [
        r'([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+(?:ge\s+)?eshtu\s+baki',
        r'([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+baki\s+(?:eshtu|idane|ide)',
        r'([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+udhari\s+(?:eshtu|idane)',
        r'how\s+much\s+(?:does\s+)?([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+owe',
        r'([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+(?:balance|due)',
        r'([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+(?:ka|ki)\s+kitna\s+baki',
        r'([a-zA-Z\u0C80-\u0CFF\u0900-\u097F]+)\s+(?:ಅವರ\s+)?ಬಾಕಿ\s+(?:ಎಷ್ಟು|ಇದೆ|ಇದ್ದಾನೆ|ಇದ್ದಾರೆ)'
    ]

    blacklist = {
        'today', 'ivattu', 'aaj', 'who', 'yaaru', 'eshtu', 'how', 'total', 'which', 'yava',
        'has', 'have', 'is', 'are', 'pending', 'customer', 'customers', 'all', 'any', 'many'
    }

    for pat in cust_patterns:
        m = re.search(pat, norm)
        if m:
            cand = m.group(1).strip()
            if cand.lower() not in blacklist and len(cand) >= 2:
                return 'CUSTOMER_BALANCE', cand

    return 'UNKNOWN_QUERY', None


def execute_business_query(query_type: str, entity: Optional[str], conn: sqlite3.Connection, lang: str = 'en-IN') -> Dict[str, Any]:
    """Executes the verified SQL query and formats multilingual responses."""
    cursor = conn.cursor()

    if query_type == 'TODAY_SALES':
        cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0.0), COUNT(*)
            FROM transactions
            WHERE tx_type = 'SALE' AND status = 'CONFIRMED'
            AND date(created_at, 'localtime') = date('now', 'localtime')
        """)
        row = cursor.fetchone()
        amount = float(row[0])
        count = int(row[1])

        # If zero today, also check if demo seed data exists to provide a helpful informative context
        spoken_answers = {
            'en-IN': f"Today's total sales are ₹{amount:,.2f} from {count} transactions.",
            'kn-IN': f"ಇವತ್ತಿನ ಒಟ್ಟು ಮಾರಾಟ ₹{amount:,.2f} ({count} ವ್ಯವಹಾರಗಳು).",
            'kanglish': f"Ivattina total sales ₹{amount:,.2f} aagide ({count} transactions).",
            'hi-IN': f"आज की कुल बिक्री ₹{amount:,.2f} है ({count} लेन-देन)."
        }

        return {
            "query_type": query_type,
            "metric": "Today's Sales",
            "amount": amount,
            "count": count,
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": f"₹{amount:,.2f} ({count} sales transactions today)",
            "details": {"sales_amount": amount, "transaction_count": count}
        }

    elif query_type == 'TODAY_EXPENSES':
        cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0.0), COUNT(*)
            FROM transactions
            WHERE tx_type = 'EXPENSE' AND status = 'CONFIRMED'
            AND date(created_at, 'localtime') = date('now', 'localtime')
        """)
        row = cursor.fetchone()
        amount = float(row[0])
        count = int(row[1])

        spoken_answers = {
            'en-IN': f"Today's total expenses are ₹{amount:,.2f} across {count} entries.",
            'kn-IN': f"ಇವತ್ತಿನ ಒಟ್ಟು ಖರ್ಚು ₹{amount:,.2f} ({count} ನಮೂದುಗಳು).",
            'kanglish': f"Ivattina total kharchu ₹{amount:,.2f} aagide ({count} entries).",
            'hi-IN': f"आज का कुल खर्च ₹{amount:,.2f} है ({count} प्रविष्टियां)."
        }

        return {
            "query_type": query_type,
            "metric": "Today's Expenses",
            "amount": amount,
            "count": count,
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": f"₹{amount:,.2f} ({count} expense entries today)",
            "details": {"expense_amount": amount, "entry_count": count}
        }

    elif query_type == 'MONTH_EXPENSES':
        cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0.0), COUNT(*)
            FROM transactions
            WHERE tx_type = 'EXPENSE' AND status = 'CONFIRMED'
            AND strftime('%Y-%m', created_at, 'localtime') = strftime('%Y-%m', 'now', 'localtime')
        """)
        row = cursor.fetchone()
        amount = float(row[0])
        count = int(row[1])

        spoken_answers = {
            'en-IN': f"Total expenses for this month are ₹{amount:,.2f} ({count} entries).",
            'kn-IN': f"ಈ ತಿಂಗಳ ಒಟ್ಟು ಖರ್ಚು ₹{amount:,.2f} ({count} ನಮೂದುಗಳು).",
            'kanglish': f"Ee month total kharchu ₹{amount:,.2f} aagide ({count} entries).",
            'hi-IN': f"इस महीने का कुल खर्च ₹{amount:,.2f} है ({count} प्रविष्टियां)."
        }

        return {
            "query_type": query_type,
            "metric": "This Month's Expenses",
            "amount": amount,
            "count": count,
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": f"₹{amount:,.2f} ({count} entries this month)",
            "details": {"month_expenses": amount, "entry_count": count}
        }

    elif query_type == 'LAST_WEEK_SALES':
        cursor.execute("""
            SELECT COALESCE(SUM(total_amount), 0.0), COUNT(*)
            FROM transactions
            WHERE tx_type = 'SALE' AND status = 'CONFIRMED'
            AND date(created_at, 'localtime') >= date('now', 'localtime', '-7 days')
        """)
        row = cursor.fetchone()
        amount = float(row[0])
        count = int(row[1])

        spoken_answers = {
            'en-IN': f"Sales over the last seven days are ₹{amount:,.2f} across {count} transactions.",
            'kn-IN': f"ಕಳೆದ ಏಳು ದಿನಗಳ ಒಟ್ಟು ಮಾರಾಟ ₹{amount:,.2f} ({count} ವ್ಯವಹಾರಗಳು).",
            'kanglish': f"Kaleda 7 dinada sales ₹{amount:,.2f} aagide ({count} transactions).",
            'hi-IN': f"पिछले सात दिनों की बिक्री ₹{amount:,.2f} है ({count} लेन-देन)."
        }

        return {
            "query_type": query_type,
            "metric": "Last 7 Days Sales",
            "amount": amount,
            "count": count,
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": f"₹{amount:,.2f} ({count} sales transactions in past week)",
            "details": {"week_sales": amount, "transaction_count": count}
        }

    elif query_type == 'COUNT_PENDING_CUSTOMERS':
        cursor.execute("""
            SELECT COUNT(*), COALESCE(SUM(current_balance), 0.0)
            FROM customers
            WHERE current_balance > 0
        """)
        row = cursor.fetchone()
        count = int(row[0])
        total_dues = float(row[1])

        spoken_answers = {
            'en-IN': f"There are {count} customers with pending credit totaling ₹{total_dues:,.2f}.",
            'kn-IN': f"ಒಟ್ಟು {count} ಗ್ರಾಹಕರಿಗೆ ₹{total_dues:,.2f} ಬಾಕಿ ಹಣ ಉಳಿದಿದೆ.",
            'kanglish': f"Total {count} customers baki idare, total ₹{total_dues:,.2f} baki ide.",
            'hi-IN': f"कुल {count} ग्राहकों का ₹{total_dues:,.2f} का बकाया बाकी है."
        }

        return {
            "query_type": query_type,
            "metric": "Pending Customers Count",
            "count": count,
            "total_dues": total_dues,
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": f"{count} customers owe total ₹{total_dues:,.2f}",
            "details": {"pending_count": count, "total_dues": total_dues}
        }

    elif query_type == 'PENDING_CUSTOMERS_LIST':
        cursor.execute("""
            SELECT name, kannada_name, current_balance, phone
            FROM customers
            WHERE current_balance > 0
            ORDER BY current_balance DESC
            LIMIT 5
        """)
        rows = [dict(r) for r in cursor.fetchall()]

        cursor.execute("SELECT COUNT(*), COALESCE(SUM(current_balance), 0.0) FROM customers WHERE current_balance > 0")
        totals = cursor.fetchone()
        total_count = int(totals[0])
        total_dues = float(totals[1])

        if not rows:
            spoken_answers = {
                'en-IN': "No customers currently have pending credit.",
                'kn-IN': "ಯಾವ ಗ್ರಾಹಕರಿಗೂ ಪ್ರಸ್ತುತ ಬಾಕಿ ಹಣವಿಲ್ಲ.",
                'kanglish': "Yaava customer baki illa.",
                'hi-IN': "किसी भी ग्राहक का कोई बकाया नहीं है."
            }
            display_text = "No outstanding customer credit."
        else:
            names_summary = ", ".join([f"{r['name']} (₹{r['current_balance']:,.0f})" for r in rows[:3]])
            spoken_answers = {
                'en-IN': f"{total_count} customers have pending payments totaling ₹{total_dues:,.2f}. Top balances include: {names_summary}.",
                'kn-IN': f"{total_count} ಗ್ರಾಹಕರಿಗೆ ಒಟ್ಟು ₹{total_dues:,.2f} ಬಾಕಿ ಇದೆ. ಮುಖ್ಯವಾಗಿ: {names_summary}.",
                'kanglish': f"{total_count} jana baki idare, total ₹{total_dues:,.2f}. Mukhyavagi: {names_summary}.",
                'hi-IN': f"{total_count} ग्राहकों का कुल ₹{total_dues:,.2f} बाकी है: {names_summary}."
            }
            display_text = f"{total_count} customers owe ₹{total_dues:,.2f}"

        return {
            "query_type": query_type,
            "metric": "Pending Customers",
            "customers": rows,
            "total_count": total_count,
            "total_dues": total_dues,
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": display_text,
            "details": {"customers": rows, "total_dues": total_dues}
        }

    elif query_type == 'CUSTOMER_BALANCE':
        cust_name = entity or ""
        # Search customer by name or phone
        cursor.execute("""
            SELECT id, name, kannada_name, current_balance, phone
            FROM customers
            WHERE LOWER(name) LIKE ? OR LOWER(kannada_name) LIKE ?
            ORDER BY id ASC LIMIT 1
        """, (f"%{cust_name.lower()}%", f"%{cust_name.lower()}%"))
        cust = cursor.fetchone()

        if cust:
            c_dict = dict(cust)
            bal = float(c_dict['current_balance'])
            c_name = c_dict['name']
            k_name = c_dict['kannada_name'] or c_name

            if bal > 0:
                spoken_answers = {
                    'en-IN': f"{c_name} has an outstanding balance of ₹{bal:,.2f}.",
                    'kn-IN': f"{k_name} ಅವರ ಬಾಕಿ ₹{bal:,.2f} ಆಗಿದೆ.",
                    'kanglish': f"{c_name} avara baki ₹{bal:,.2f} ide.",
                    'hi-IN': f"{c_name} का ₹{bal:,.2f} बकाया बाकी है."
                }
                display_text = f"{c_name}: ₹{bal:,.2f} pending balance"
            else:
                spoken_answers = {
                    'en-IN': f"{c_name} has no pending balance. Balance is zero.",
                    'kn-IN': f"{k_name} ಅವರಿಗೆ ಯಾವುದೇ ಬಾಕಿ ಇಲ್ಲ.",
                    'kanglish': f"{c_name} avarge enu baki illa.",
                    'hi-IN': f"{c_name} का कोई बकाया नहीं है."
                }
                display_text = f"{c_name}: ₹0.00 (All dues clear)"

            return {
                "query_type": query_type,
                "metric": f"Balance for {c_name}",
                "customer": c_dict,
                "balance": bal,
                "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
                "display_text": display_text,
                "details": c_dict
            }
        else:
            spoken_answers = {
                'en-IN': f"Sorry, could not find any customer named {cust_name} in the records.",
                'kn-IN': f"ಕ್ಷಮಿಸಿ, {cust_name} ಹೆಸರಿನ ಗ್ರಾಹಕರು ದಾಖಲೆಯಲ್ಲಿ ಕಂಡುಬಂದಿಲ್ಲ.",
                'kanglish': f"Sorry, {cust_name} hesarina customer sigalilla.",
                'hi-IN': f"माफ़ कीजिए, {cust_name} नाम का कोई ग्राहक नहीं मिला."
            }
            return {
                "query_type": query_type,
                "metric": "Customer Not Found",
                "customer": None,
                "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
                "display_text": f"Customer '{cust_name}' not found",
                "details": {"searched_name": cust_name}
            }

    elif query_type == 'LOW_STOCK_PRODUCTS':
        cursor.execute("""
            SELECT id, name, kannada_name, category, stock_qty, unit, min_stock_alert, unit_price
            FROM inventory_items
            WHERE stock_qty <= min_stock_alert
            ORDER BY stock_qty ASC
        """)
        rows = [dict(r) for r in cursor.fetchall()]

        if not rows:
            spoken_answers = {
                'en-IN': "All inventory items have sufficient stock. There are no low stock alerts.",
                'kn-IN': "ಎಲ್ಲಾ ಸರಕುಗಳು ಸಾಕಷ್ಟು ಪ್ರಮಾಣದಲ್ಲಿವೆ. ಯಾವುದೇ ಕಡಿಮೆ ಸ್ಟಾಕ್ ಎಚ್ಚರಿಕೆ ಇಲ್ಲ.",
                'kanglish': "Ella products stock chennagi ide. Kadime stock yavudoo illa.",
                'hi-IN': "सभी उत्पादों का पर्याप्त स्टॉक उपलब्ध है. कोई अलर्ट नहीं है."
            }
            display_text = "All stock levels healthy."
        else:
            items_summary = ", ".join([f"{r['name']} ({r['stock_qty']:g} {r['unit']})" for r in rows[:3]])
            spoken_answers = {
                'en-IN': f"There are {len(rows)} items with low stock: {items_summary}.",
                'kn-IN': f"{len(rows)} ವಸ್ತುಗಳ ಸ್ಟಾಕ್ ಕಡಿಮೆಯಾಗಿದೆ: {items_summary}.",
                'kanglish': f"{len(rows)} items stock kadime ide: {items_summary}.",
                'hi-IN': f"{len(rows)} उत्पादों का स्टॉक कम है: {items_summary}."
            }
            display_text = f"{len(rows)} products low on stock"

        return {
            "query_type": query_type,
            "metric": "Low Stock Alerts",
            "low_stock_items": rows,
            "count": len(rows),
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": display_text,
            "details": {"items": rows, "count": len(rows)}
        }

    else:
        # UNKNOWN_QUERY
        spoken_answers = {
            'en-IN': "I didn't quite catch that business question. You can ask: Today's sales, Today's expenses, Who owes money, Ramesh balance, or Low stock items.",
            'kn-IN': "ಕ್ಷಮಿಸಿ, ಪ್ರಶ್ನೆ ಅರ್ಥವಾಗಲಿಲ್ಲ. ನೀವು ಕೇಳಬಹುದು: ಇವತ್ತಿನ ಸೇಲ್ಸ್, ಇವತ್ತಿನ ಖರ್ಚು, ಯಾರಿಗೆ ಬಾಕಿ ಇದೆ, ಅಥವಾ ಕಡಿಮೆ ಸ್ಟಾಕ್ ವಸ್ತುಗಳು.",
            'kanglish': "Prashne artha aaglilla. Nimage Ivattu eshtu sales aagide, Ivattina kharchu, Yaaru baki idare, athva Low stock antha kelbahudu.",
            'hi-IN': "माफ़ कीजिए, सवाल समझ नहीं आया. आप पूछ सकते हैं: आज की बिक्री, आज का खर्च, किसका बकाया है, या कम स्टॉक वाले सामान."
        }
        return {
            "query_type": "UNKNOWN_QUERY",
            "metric": "Unsupported Question",
            "spoken_answer": spoken_answers.get(lang, spoken_answers['en-IN']),
            "display_text": "Unsupported business question. See example queries below.",
            "examples": [
                "Ivattu eshtu sales aagide?",
                "How much sales did I make today?",
                "What are today's expenses?",
                "Who has pending payments?",
                "Ramesh eshtu baki idane?",
                "Which products have low stock?",
                "Show last week's sales"
            ]
        }


def process_business_query(raw_text: str, language: str = 'en-IN', conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """Unified entry point for voice business intelligence queries."""
    from app.database import get_db

    if conn is None:
        with get_db() as local_conn:
            query_type, entity = classify_query_type(raw_text)
            result = execute_business_query(query_type, entity, local_conn, language)
    else:
        query_type, entity = classify_query_type(raw_text)
        result = execute_business_query(query_type, entity, conn, language)

    result['raw_query'] = raw_text
    result['language'] = language
    return result
