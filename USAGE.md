# Usage and Adoption

**Snapshot date:** 2 January 2027  
**Source:** Aggregate counts queried directly from the production database.  
**Scope:** Cumulative records present at the time of the snapshot, not live analytics.

## Adoption

| Metric | Count | Definition |
|---|---:|---|
| Registered accounts | 6 | Accounts registered in the application |
| Accounts that uploaded at least one document | 3 | Distinct accounts associated with one or more document records |

Three of the six registered accounts (50%) had uploaded at least one document by this snapshot. This is a cumulative account-level measure, not a claim about monthly active users or current activity.

## Document processing records

| Recorded status | Count |
|---|---:|
| Completed | 10 |
| Failed | 10 |
| Processing | 2 |
| **Total document records** | **22** |

The counts describe the statuses currently stored in the database. They should not be interpreted as a measured success rate for the current version of the application.

### Historical processing records

The two records still marked `processing` are historical testing artefacts associated with an earlier processing error. The project maintainer reports that the underlying error has since been fixed. The records were intentionally left unchanged to preserve their historical state; they are not being presented as currently active jobs.

The causes of the ten records marked `failed` have not been conclusively classified in this report. No assumption is made that all of them were testing failures.

## Methodology and limitations

- Figures are aggregate counts only. No account identifiers, email addresses, document names, file paths, payment references, or document contents are included.
- Registered accounts and accounts that uploaded documents are different measures.
- Document statuses are a snapshot of stored status values. The database data available for this report does not establish when each status transition occurred.
- This report does not claim a current processing success rate, monthly active users, revenue, or successful payment volume.
- The figures should be refreshed before being used as a newer usage snapshot.

This report is intended to provide transparent, privacy-conscious evidence of early product adoption and usage.
