import urllib.request
import json
import time

BASE_URL = 'http://localhost:3000'

def check_live_api():
    # 1. Health check
    req = urllib.request.urlopen(f'{BASE_URL}/api/health')
    assert req.getcode() == 200
    data = json.loads(req.read().decode('utf-8'))
    print("Health check OK:", data['status'], "DB connected:", data['database']['connected'])

    # 2. Add a customer
    cust_payload = json.dumps({
        "name": "Docker Verification Customer",
        "phone": "9845099999",
        "address": "Chamundi Hill Road, Mysuru"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/customers', data=cust_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() in (200, 201)
    cust_data = json.loads(res.read().decode('utf-8'))
    cust_id = cust_data['customer_id']
    print(f"Created customer #{cust_id}: Docker Verification Customer")

    # 3. Add credit of 750
    credit_payload = json.dumps({
        "amount": 750.0,
        "reason": "Initial docker persistence credit test"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/customers/{cust_id}/credit', data=credit_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() in (200, 201)
    print("Recorded credit of Rs 750")

    # 4. Verify balance is 750
    req = urllib.request.urlopen(f'{BASE_URL}/api/customers')
    customers = json.loads(req.read().decode('utf-8'))['customers']
    target = next((c for c in customers if c['id'] == cust_id), None)
    assert target is not None
    assert float(target['current_balance']) == 750.0
    print(f"Verified customer balance before restart: Rs {target['current_balance']}")
    return cust_id

if __name__ == '__main__':
    check_live_api()
