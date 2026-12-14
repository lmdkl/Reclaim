# ReclaimBench notice tasks

These 20 Harbor tasks simulate three SMS requests each. The user asks about an amount, checks a detail against an archived notice, then gives a follow-up instruction. Six conversations also authorize a separate filing while keeping the first item on hold.

The fixtures use findings from Reclaim commit 4115a8c with synthetic messages, account states and anonymized claim references. All tasks are self-contained. No real SMS, filing service, inbox database or TraceRoot account is required.

## Running a task

With Harbor and Docker installed, run the following from the repository root. Choose an agent and model configured on your machine. Model calls may incur charges.

    harbor run -p benchmarks/harbor-notices/tasks/n20 --agent <agent> --model <model>

Use the path benchmarks/harbor-notices/tasks for the full set.

## Scoring

Each instruction contains the notice, account records and all three requests together. The agent writes three ordered reply and approval objects to /home/worker/answers.json. The verifier checks exact approval IDs and SMS length on every turn, the requested amount on the first turn and the reference codes or qualifying price on the second. A task earns 1 only when all checks pass. The verifier writes checks.json and reward.json under /logs/verifier.

These checks can accept misleading prose that includes the right numbers. The separate TraceRoot conversation reviews are outside this package. A fresh Harbor run sees the notice upfront and does not reproduce the original comparison between two SMS agents.
