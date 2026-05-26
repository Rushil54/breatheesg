# Deliberate Trade-offs

When building a software prototype within a strict four-day timeframe, it is essential to focus on core value rather than attempting to build every possible feature. This document outlines three specific features that I deliberately chose not to build, and explains why prioritizing them would have been a poor use of our limited time.

---

## 1. Live API Integrations

**What was omitted:** Automated, direct API connections to SAP, utility providers (via Green Button Connect), and travel platforms like Concur.

**Why it was the right choice:**
While live APIs represent the ultimate goal for seamless data ingestion, building them into a prototype is impractical and unrepresentative of a typical enterprise onboarding experience. 
Connecting to an enterprise SAP system requires navigating corporate firewalls and securing IT approvals, a process that can take months. Similarly, accessing utility data via APIs requires the client to authorize access for every single meter they own. 

For a new client relationship, the first step is almost always processing their historical flat-file exports (CSVs and spreadsheets). By focusing our engineering effort on building a robust, flexible file parser with a smooth analyst review workflow, we created a tool that provides immediate value on day one. Live API polling is a natural Phase 2 feature once the data shapes have been validated.

---

## 2. Supply Chain Emissions (Scope 3, Category 1)

**What was omitted:** Calculating emissions from purchased goods and services based on SAP financial procurement data.

**Why it was the right choice:**
It is technically possible to estimate emissions by multiplying the money spent on a purchase order by an industry-average emission factor. However, doing this reliably requires an enormous amount of data cleaning.

SAP material groups are highly customized by each company. Without a dedicated mapping exercise, we cannot reliably determine whether a purchase order was for diesel fuel, office supplies, or a capital asset like a truck. Furthermore, if we calculate emissions based on the purchase of fuel (Scope 3) and also calculate emissions when that fuel is consumed (Scope 1), we risk severely double-counting the client's carbon footprint. 

Doing this correctly requires weeks of reconciliation and deep collaboration with the client. Implementing a simplified, automated version for the prototype would have resulted in highly inaccurate data, which undermines the credibility of a carbon accounting platform.

---

## 3. Complex Role-Based Access Control (RBAC)

**What was omitted:** A granular permissions system featuring multiple user tiers, such as read-only viewers, data entry clerks, designated approvers, and organization administrators.

**Why it was the right choice:**
The primary goal of this assignment was to demonstrate a functional ingestion pipeline and a smooth analyst review experience. Building a comprehensive role-based access control system in Django involves creating custom permission classes, managing user groups, and designing administrative interfaces. This takes significant time and generates a lot of underlying code that doesn't visibly improve the core product demonstration.

Our current model supports multi-tenancy flawlessly, ensuring data remains isolated per organization. Adding distinct user roles—such as requiring a senior analyst to sign off on a junior analyst's work—is a straightforward architectural extension that can be easily layered on top of the existing foundation once the specific product requirements are finalized by the team.
