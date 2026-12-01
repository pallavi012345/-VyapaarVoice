import sys
import urllib.request
import urllib.error
import json

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = 'http://localhost:3000'

def test_live_features():
    # 1. Test Speech Parsing & Kanglish Normalization
    parse_payload = json.dumps({
        "transcript": "Ramesh ge 500 udhari kotte",
        "language": "kanglish"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/parse-speech', data=parse_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() == 200
    parse_data = json.loads(res.read().decode('utf-8'))
    assert parse_data['success'] is True
    assert parse_data['data']['intent'] == 'CREDIT_GIVEN'
    assert parse_data['data']['amount'] == 500.0
    print("PASS: Voice NLP Parsing (Kanglish Credit) ->", parse_data['data']['intent'], parse_data['data']['amount'])

    # 2. Test Mid-Sentence Spoken Correction Parsing
    corr_payload = json.dumps({
        "transcript": "500 alla 700 rupees sale",
        "language": "kanglish"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/parse-speech', data=corr_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() == 200
    corr_data = json.loads(res.read().decode('utf-8'))
    assert corr_data['data']['amount'] == 700.0
    print("PASS: Spoken Correction '500 alla 700' -> Amount corrected to:", corr_data['data']['amount'])

    # 3. Test Confirming a Sale Transaction
    sale_payload = json.dumps({
        "intent": "SALE",
        "amount": 350.0,
        "description": "2 packets नंदिनी ಹಾಲು",
        "raw_voice_input": "2 packet milk sale",
        "language": "kn-IN"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/transactions/confirm', data=sale_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() == 201
    sale_res = json.loads(res.read().decode('utf-8'))
    print(f"PASS: Confirmed Sale #{sale_res['transaction_id']} for Rs {sale_res['amount']}")

    # 4. Test Voice Business Intelligence Query
    bi_payload = json.dumps({
        "query": "Ivattu eshtu sales aagide?",
        "language": "kanglish"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/voice-query', data=bi_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() == 200
    bi_data = json.loads(res.read().decode('utf-8'))
    assert bi_data['success'] is True
    assert bi_data['query_type'] == 'TODAY_SALES'
    print(f"PASS: Voice BI Today's Sales -> Spoken response: '{bi_data['spoken_answer']}'")

    # 5. Test Inventory Stock-In
    req = urllib.request.urlopen(f'{BASE_URL}/api/inventory')
    inv = json.loads(req.read().decode('utf-8'))['inventory']
    first_item = inv[0]
    stockin_payload = json.dumps({
        "quantity": 10.0,
        "notes": "Live container stock test"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/inventory/{first_item["id"]}/stock-in', data=stockin_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() == 200
    print(f"PASS: Inventory Stock In for '{first_item['name']}' -> New stock: {json.loads(res.read().decode('utf-8'))['new_stock']}")

    # 6. Test Inventory Negative Stock Prevention
    excess_stock_payload = json.dumps({
        "quantity": 99999.0,
        "reason": "Excess test"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/inventory/{first_item["id"]}/stock-out', data=excess_stock_payload, headers={'Content-Type': 'application/json'}, method='POST')
    try:
        res = urllib.request.urlopen(req)
        assert False, "Should have thrown HTTP 400 for negative stock!"
    except urllib.error.HTTPError as e:
        assert e.code == 400
        print("PASS: Negative stock deduction blocked with HTTP 400!")

    # 7. Test CSV Data Export
    req = urllib.request.urlopen(f'{BASE_URL}/api/export/transactions')
    assert req.getcode() == 200
    csv_bytes = req.read()
    assert b'Transaction ID' in csv_bytes
    print(f"PASS: CSV Export verified ({len(csv_bytes)} bytes downloaded)")

if __name__ == '__main__':
    test_live_features()
