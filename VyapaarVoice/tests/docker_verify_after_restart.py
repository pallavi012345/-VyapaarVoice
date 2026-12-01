import urllib.request
import json

BASE_URL = 'http://localhost:3000'

def verify_after_restart():
    # 1. Health check
    req = urllib.request.urlopen(f'{BASE_URL}/api/health')
    assert req.getcode() == 200
    health = json.loads(req.read().decode('utf-8'))
    print("Post-Restart Health OK:", health['status'], "DB connected:", health['database']['connected'])

    # 2. Query customers
    req = urllib.request.urlopen(f'{BASE_URL}/api/customers')
    assert req.getcode() == 200
    customers = json.loads(req.read().decode('utf-8'))['customers']

    target = next((c for c in customers if c['name'] == 'Docker Verification Customer'), None)
    assert target is not None, "FAILED: Customer record was lost after container restart!"
    assert float(target['current_balance']) == 750.0, f"FAILED: Expected balance 750.0, got {target['current_balance']}"
    print(f"SUCCESS: Found customer #{target['id']}: '{target['name']}' with balance: Rs {target['current_balance']}")

    # 3. Query passbook for this customer
    req = urllib.request.urlopen(f'{BASE_URL}/api/customers/{target["id"]}/transactions')
    assert req.getcode() == 200
    txs = json.loads(req.read().decode('utf-8'))['transactions']
    assert len(txs) >= 1, "FAILED: Transaction history was lost after container restart!"
    print(f"SUCCESS: Passbook has {len(txs)} transaction(s). First tx amount: Rs {txs[0]['total_amount']}")

    # 4. Also perform a repayment on this customer to confirm live write operations post-restart
    repay_payload = json.dumps({
        "amount": 250.0,
        "payment_mode": "UPI"
    }).encode('utf-8')
    req = urllib.request.Request(f'{BASE_URL}/api/customers/{target["id"]}/repay', data=repay_payload, headers={'Content-Type': 'application/json'}, method='POST')
    res = urllib.request.urlopen(req)
    assert res.getcode() in (200, 201)
    repay_data = json.loads(res.read().decode('utf-8'))
    print(f"SUCCESS: Post-restart repayment recorded. New balance: Rs {repay_data['new_balance']}")
    assert float(repay_data['new_balance']) == 500.0

if __name__ == '__main__':
    verify_after_restart()
