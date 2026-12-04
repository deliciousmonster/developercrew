# Deliver to a customer

Follow `<crew>/src/developercrew/config/tasks.yaml` along the deployments track: `customer_intake`,
`deployment_threat_model`, `runbook_draft`, `staging_rehearsal`, `security_review`, `change_plan`,
`customer_signoff`, `deploy_change`, `post_deploy_verify` and `handover`, with
`<crew>/knowledge/deployments.md`, `customer-engagement.md` and `security-review.md`. A target with its
own agent harness binds the crew first (`knowledge/target-harness.md`). No host is touched, and no
staging spend made, until the owner names that host or that spend; `customer_signoff` is the
owner's, and `deploy_change` waits on it. Only the customer engineer drafts words for a customer, and
the owner sends them.
