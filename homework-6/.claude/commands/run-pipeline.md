Run the multi-agent banking pipeline end-to-end.

## Steps

1. **Verify input exists**
   Check that `sample-transactions.json` exists in the project root.
   If it does not exist, stop and report the error clearly.

2. **Clear shared/ directories**
   Run the pipeline integrator, which will clear and recreate all shared/
   subdirectories automatically. If you need to clear them manually first:
   ```bash
   rm -rf shared/input shared/processing shared/output shared/results
   ```

3. **Run the pipeline**
   ```bash
   python integrator.py
   ```
   Show the complete terminal output.

4. **Report results summary**
   After the pipeline completes, read `shared/results/pipeline_summary.json`
   and display:
   - Total transactions processed
   - Count settled
   - Count flagged for manual review
   - Count rejected

5. **Report rejected transactions**
   List every file in `shared/results/` where `final_status == "rejected"`.
   For each rejected transaction show:
   - transaction_id
   - rejection_reason
   - currency and amount

6. **Show the full results table**
   Print a formatted table of all 8 transactions with columns:
   TXN ID | Final Status | Risk Level | Risk Score | AML | Notes
