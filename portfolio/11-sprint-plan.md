# 11a. Sprint plan

Owner: Mikey · Length: four short blocks · Depends on: section 10

Four three-week sprints use the development and testing person-hours from the product backlog. These are estimates for the planned Miami pilot. [Product backlog](10-product-backlog.md)

## Sprint 1: Foundation (weeks 1-3)

**Goal.** Establish the pilot scope, role workflows, and transactional foundation.

- **Backlog items** PB-01, PB-02, PB-03.
- **Deliverables** Reviewed requirements and acceptance gates, agreed role wireframes, service contracts, PostgreSQL migrations, seed fixtures, and transaction checks.
- **Dependencies** Operations and security input for PB-01 informs the wireframes and data contracts. Validate those contracts before core development.
- **Effort** 230 development hours + 60 testing hours = **290 hours**.

## Sprint 2: Core development (weeks 4-6)

**Goal.** Deliver the main dispatch, passenger recovery, and crew assignment workflows against test interfaces.

- **Backlog items** PB-04, PB-05, PB-06, PB-14.
- **Deliverables** Operations view and disruption APIs, accessible role views, localized recovery and rebooking, crew duty/rest checks, gap resolution, and briefing and check-in APIs.
- **Dependencies** Sprint 1’s data model and role contracts. Use test interfaces for vendor-dependent work until Sprint 3 and review crew rules with the compliance owner.
- **Effort** 440 development hours + 120 testing hours = **560 hours**.

## Sprint 3: Integration (weeks 7-9)

**Goal.** Connect production-design interfaces and verify safe behavior when integrations or connectivity fail.

- **Backlog items** PB-07, PB-08, PB-15.
- **Deliverables** Centralized identity and audited roles, tested vendor adapters, gate and offline workflows, failover, and operational and compliance reporting.
- **Dependencies** Core APIs from Sprint 2, test-environment access, and agreed identity and interface contracts. Complete authorization checks before shared-environment acceptance.
- **Effort** 540 development hours + 180 testing hours = **720 hours**.

## Sprint 4: Verification and delivery (weeks 10-12)

**Goal.** Verify the integrated pilot, resolve blocking defects, and prepare the deployment and demonstration handoff.

- **Backlog items** PB-09, PB-10, PB-11, PB-12, PB-13.
- **Deliverables** Functional and non-functional results, acceptance decisions, defect retests, deployment and rollback runbooks, training and support material, and the rehearsed demo.
- **Dependencies** Sprint 3 integration evidence. Functional and non-functional checks precede operational acceptance, and accepted results feed the handoff and demo.
- **Effort** 240 development hours + 280 testing hours = **520 hours**.

## Effort handoff for the timeline and budget

| Sprint | Development hours | Testing hours | Total hours |
|---|---:|---:|---:|
| 1 | 230 | 60 | 290 |
| 2 | 440 | 120 | 560 |
| 3 | 540 | 180 | 720 |
| 4 | 240 | 280 | 520 |
| **Total** | **1,450** | **640** | **2,090** |

Sections 11b and 12 use the sprint totals above with the final brief’s **$100/hour for both developers and testers** and **30% management/overhead on labor**. The timeline dates, staffing allocations, and complete budget, including tools and services, are in sections 11b and 12.
