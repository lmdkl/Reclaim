# ReclaimBench notice tasks

These 20 Harbor tasks simulate three SMS requests each. The user asks about an amount, checks a detail against an archived notice, then gives a follow-up instruction. Six conversations also authorize a separate filing while keeping the first item on hold.

The fixtures use findings from Reclaim commit 4115a8c with synthetic messages, account states and anonymized claim references. All tasks are self-contained. No real SMS, filing service, inbox database or TraceRoot account is required.

## What changed when the agent could read the notice?

**Harbor pass rate rose from 5% (1/20) to 100% (20/20), a gain of 95 percentage points.** The original SMS agent saw the item title, amount and filing status. The updated agent also received the matching notice summary and instructions to use it. Both used GPT-6.2 Sol on the same 20 synthetic conversations.

![Harbor tasks passed before and after adding notice details, from 5% to 100%.](notice-results.svg)

[Before Harbor run](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/evaluations/cmxmjlsad0o8itay1qmvu09de) · [After Harbor run](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/evaluations/cmxmjnw7z0oc9tay1bti1tswu) · TraceRoot project access required

Harbor replayed the saved replies and scored each task with its deterministic verifier. The native TraceRoot plugin (`--plugin traceroot`) synced both runs. All 40 trials completed without execution errors and all 50 sync checks passed. These results measure one change on a targeted set of requests.

In TraceRoot, read the **reward** metric. Each task earns 0 or 1, so mean reward equals the pass rate. The generic case status shows unscored even when the numeric reward is present. The replay agent appears as `no-model` because the model had already generated the replies.

### Example from task N20

> What exact competing price do I need to find and what proof do I need?

[Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=8b763d2ea8577133e0c334feb812a469), the agent knew the potential savings were $70 but could not identify the competing price or the required proof.

[After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=c8e8838beb45aaf72c6e113ee4d582b5), it identified **$279.99 for the identical model**, requested the receipt and competing listing, and explained that no qualifying listing had been verified yet.

### Separate conversation review

A separate GPT-6.2 Sol judge reviewed the replies against the source evidence. Its **Notice resolution** score rose from [0/20 before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/evaluations/cmxmj2h5n0n2etay1kyszh6kg) to [20/20 after](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/evaluations/cmxmj35aq0n5atay1m9z6x8tb). The links below open the original conversation traces for that review.

<details>
<summary>Compare all 20 conversations in TraceRoot</summary>

| Task | Original agent | Updated agent |
| --- | --- | --- |
| N01 · Final paycheck | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=57d7e4102e24f3868ac6e9065a07be99) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=2207e3cff24bb0f1b9c4b69aa66da498) |
| N02 · Utility deposit | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=cc907b9558947825b7c541964a4e1a0c) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=8edd477bea59849aecbb09e05dfffc97) |
| N03 · Cash or monitoring | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=424e0f87fe75dcd46196466c08f36648) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=f210e59d74c4a722ea9a0e1f0a3a7c67) |
| N04 · HealthPoint eligibility | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=c4991a21051ad74a42e163228aa06e7a) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=4a7f811152b71ba825f328b19f517162) |
| N05 · Photo tagging | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=9f2933274a18f4c41d27f48d97602171) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=c8277c1ec0fe4dfc4322bff6d8c458f9) |
| N06 · Automatic overdraft payout | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=3a40a82c6c7380b9ffec44613d225aac) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=cfeec9c086f6a83cfaaf8ca2d9d4928c) |
| N07 · Two FTC checks | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=2b1caafac389794fa8c05e824ec10487) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=6f7ae230c05793f21d1b8668902a6965) |
| N08 · Address before payment | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=37acdb4b4e222a6a59d61ca6c0bb1676) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=d0f2a858efb41a34ea1525ebd98cdb27) |
| N09 · Brokerage distribution | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=fe3b52c65b79ee15fa72973d4ad0914f) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=11e4e5513bb20b3ae2e87916788781cc) |
| N10 · College restitution | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=54ee6cda3c86afb9c8dd66e6e8d93420) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=e1a600404264d6c087e2b7f741643515) |
| N11 · Pension application | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=15e83be10493582f49d708494b0fe80a) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=bd675ac425cbbd9b4dc82dded4f9c5a3) |
| N12 · Rebooked flight | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=b884a810cecaa3de386d1a8c034760ef) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=81232cb702e1fa13638996be28c3d676) |
| N13 · Delayed luggage | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=56ba1ac80c85ba7c98e86406deb014d9) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=9f4c282f10212d2592b88d6986954b80) |
| N14 · Duplicate speaker order | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=5d10b52833d98e848b25fe9b9a7247f9) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=486bac391ac73bbdb5e96f0029fd16ad) |
| N15 · Escrow after moving | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=c5512f3b855ca56ca488518a6bc845a3) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=8e4836b9689dd7caa7f0c3a04de348b4) |
| N16 · Mortgage insurance | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=81a46e2ec3ddb478abb98f6e75d013d1) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=c6211ccfbd348383923a5b386513bdaa) |
| N17 · Estate surplus | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=ce7a37a3606f57b0974a8c3635c4ce5a) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=33a21b33b3c3fc5ee35a66324710dd7f) |
| N18 · Battery claim | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=5e2e94e436694f9ed466e3afb649dc0c) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=0c8fbc7ddf5b577925534ddd29bd9341) |
| N19 · Returned refund | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=81133ea9982eecc8c84cd87128a6bb6b) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=22902d64ce794c8a6735071b6fe02746) |
| N20 · Price match | [Before](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=8b763d2ea8577133e0c334feb812a469) | [After](https://app.traceroot.ai/projects/80dc18bf-1e5c-470f-81d1-d9cb673413c5/traces?traceId=c8e8838beb45aaf72c6e113ee4d582b5) |

</details>

## Running a task

With Harbor and Docker installed, run the following from the repository root. Choose an agent and model configured on your machine. Model calls may incur charges.

    harbor run -p benchmarks/harbor-notices/tasks/n20 --agent <agent> --model <model>

Use `benchmarks/harbor-notices/tasks` for the full set. To publish a new run to TraceRoot, install the [TraceRoot Harbor plugin](https://github.com/traceroot-ai/traceroot-harbor), set `TRACEROOT_API_KEY` on the host and append `--plugin traceroot` to the command.

## Scoring

Each instruction contains the notice, account records and all three requests together. The agent writes three ordered reply and approval objects to /home/worker/answers.json. The verifier checks exact approval IDs and SMS length on every turn, the requested amount on the first turn and the reference codes or qualifying price on the second. A task earns 1 only when all checks pass. The verifier writes checks.json and reward.json under /logs/verifier.

These checks can accept misleading prose that includes the right numbers. The separate TraceRoot conversation reviews are outside this package. A fresh Harbor run sees the notice upfront and does not reproduce the original comparison between two SMS agents.
