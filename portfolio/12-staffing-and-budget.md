# 12. Staffing and budget

An estimate of what it would cost to deliver the system planned in the [product backlog](10-product-backlog.md) over the four sprints of the [sprint plan](11-sprint-plan.md). Hours per sprint are the sprint plan's. Developer and tester rates are $100 an hour, as the brief sets.

## Staffing and labor by sprint

A sprint is three weeks, so one full-time person supplies about 120 hours. Labor cost = number of people × hours each × $100.

| Sprint | Developers | Hours each | Development hours | Testers | Hours each | Testing hours | Labor cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 Foundation | 2 | 115 | 230 | 1 | 60 | 60 | $29,000 |
| 2 Core development | 4 | 110 | 440 | 1 | 120 | 120 | $56,000 |
| 3 Integration | 5 | 108 | 540 | 2 | 90 | 180 | $72,000 |
| 4 Verification and delivery | 2 | 120 | 240 | 3 | about 93 | 280 | $52,000 |
| **Total** | | | **1,450** | | | **640** | **$209,000** |

The team peaks at seven people in sprint 3. Testing grows from one part-time tester to three as the work moves from building to verification.

- Development: 1,450 hours × \$100 = **\$145,000**
- Testing: 640 hours × \$100 = **\$64,000**
- Management and overhead: 30% × \$209,000 = **\$62,700**

## Tools, services and hardware

Planning allowances for the twelve weeks, not vendor quotes.

| Item | Basis | Cost |
|---|---|---:|
| AI development tools | Coding-assistant seats for up to 5 developers and 3 testers (8 seats), $30 a seat a month, 3 months | $720 |
| Design tools | Wireframing tool, 2 editor seats, $15 a seat a month, 3 months | $90 |
| Software licenses | Python, PostgreSQL, Kubernetes, pytest and editors are open source; source control, CI and issue tracking on free or educational plans | $0 |
| Database and cloud services | Development and test environments: managed PostgreSQL, container hosting, event broker and cache, $600 a month, 3 months | $1,800 |
| Testing tools and services | Load-test runs, SMS / e-mail / push sandbox credits and an accessibility checker, $400 a month, 3 months | $1,200 |
| Vendor test environments | Sabre, Amadeus, ACARS and MRO sandboxes, assumed to be provided under the airline's existing agreements | $0 |
| Hardware | 2 test tablets for gate and crew offline checks at $500 each; the team's existing laptops otherwise | $1,000 |

## Budget summary

| Cost Category | Estimated Cost |
|---|---:|
| Development | $145,000 |
| Testing | $64,000 |
| 30% Management/Overhead | $62,700 |
| Software/AI Tools | $810 |
| Cloud/Test Services | $3,000 |
| Hardware | $1,000 |
| **Total Estimated Budget** | **$276,510** |

Labor and its overhead are 98% of the total, so the estimate is only as good as the hours in the backlog. This is an approximate planning figure for the Miami pilot. It leaves out production hosting after go-live, vendor integration fees and the airline's own staff time for reviews and acceptance. The prototype in this repository was built with tools the team already had, at no additional cost.
