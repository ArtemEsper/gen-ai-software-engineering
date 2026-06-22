Validate all transactions in sample-transactions.json without running the full pipeline.

## Steps

1. **Check prerequisites**
   Verify that both `sample-transactions.json` and `agents/transaction_validator.py`
   exist. If either is missing, report the error and stop.

2. **Ensure shared/input/ exists with current transactions**
   The dry-run validator reads from `shared/input/`. If that directory is empty
   or missing, run the integrator's input-setup only:
   ```bash
   python -c "
   from pathlib import Path
   import json, uuid
   from datetime import datetime, timezone

   shared = Path('shared')
   for d in ('input','output','processing','results'):
       (shared / d).mkdir(parents=True, exist_ok=True)

   txns = json.loads(Path('sample-transactions.json').read_text())
   now = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
   for txn in txns:
       env = {'message_id': str(uuid.uuid4()), 'timestamp': now,
              'source_agent': 'integrator', 'target_agent': 'transaction_validator',
              'message_type': 'transaction', 'data': txn}
       (shared / 'input' / f\"{txn['transaction_id']}.json\").write_text(json.dumps(env, indent=2))
   print(f'Loaded {len(txns)} transactions into shared/input/')
   "
   ```

3. **Run the validator in dry-run mode**
   ```bash
   python agents/transaction_validator.py --dry-run
   ```
   Capture and display the complete output.

4. **Show a summary table**
   Present results as a table with columns:
   TXN ID | Status | Currency | Amount | Rejection Reason

5. **Print the counts**
   - Total transactions: N
   - Valid: N
   - Invalid: N
   - Rejection reasons listed individually
