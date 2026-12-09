# 11b. Project timeline

Twelve weeks, in the four three-week sprints of the [sprint plan](11-sprint-plan.md). The dates assume a start on Monday 4 January 2027; if the start moves, every date moves with it.

| Phase | Dates | Major milestone | Estimated completion |
|---|---|---|---|
| Sprint 1: Foundation | 4 Jan to 22 Jan 2027 | Requirements and acceptance gates agreed; wireframes validated; database migrations and transaction checks passing | Fri 22 Jan 2027 |
| Sprint 2: Core development | 25 Jan to 12 Feb 2027 | Dispatch, passenger recovery and crew assignment working end to end against test interfaces | Fri 12 Feb 2027 |
| Sprint 3: Integration | 15 Feb to 5 Mar 2027 | Identity and roles, Sabre / Amadeus / ACARS / MRO adapters, gate and offline workflows integrated; authorization checks complete | Fri 5 Mar 2027 |
| Sprint 4: Verification and delivery | 8 Mar to 26 Mar 2027 | Blocking defects fixed; runbooks, training and handoff material ready | Fri 26 Mar 2027 |
| Testing | In every sprint; system testing 8 Mar to 19 Mar 2027 | Functional and integration regression (PB-09) and non-functional results (PB-10) recorded | Fri 19 Mar 2027 |
| Final acceptance and demo | 22 Mar to 26 Mar 2027 | Miami pilot acceptance signed off by operations, security and compliance (PB-11) on Wed 24 Mar; final demonstration (PB-13) on Fri 26 Mar | Fri 26 Mar 2027 |

## Weeks at a glance

| | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 | W9 | W10 | W11 | W12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sprint 1: Foundation | ■ | ■ | ■ | | | | | | | | | |
| Sprint 2: Core development | | | | ■ | ■ | ■ | | | | | | |
| Sprint 3: Integration | | | | | | | ■ | ■ | ■ | | | |
| Sprint 4: Verification and delivery | | | | | | | | | | ■ | ■ | ■ |
| Testing (within each sprint) | □ | □ | □ | □ | □ | □ | □ | □ | □ | | | |
| System testing | | | | | | | | | | ■ | ■ | |
| Final acceptance and demo | | | | | | | | | | | | ■ |
| Milestone | | | M1 | | | M2 | | | M3 | | M4 | M5, M6 |

Week 1 starts 4 Jan 2027 and week 12 ends 26 Mar 2027.

## Milestones

| | Date | Milestone | Depends on |
|---|---|---|---|
| M1 | 22 Jan 2027 | Foundation accepted: scope, wireframes, data model | Operations and security reviewers available in sprint 1 |
| M2 | 12 Feb 2027 | Core workflows demonstrated on test interfaces | M1 |
| M3 | 5 Mar 2027 | Integrations and security controls complete | M2; vendor test environments and test data available by the start of sprint 3 |
| M4 | 19 Mar 2027 | Functional and non-functional test results recorded | M3 |
| M5 | 24 Mar 2027 | Pilot acceptance sign-off | M4; operations, security and compliance reviewers |
| M6 | 26 Mar 2027 | Final demonstration and handoff | M5 |

The largest schedule risk is M3: late access to the Sabre or Amadeus test environment moves integration, and everything after it, by the same number of days.
