# Data Model Architecture

## Overview

When building the data model for Breathe ESG, I focused on a core industry requirement: **data must be strictly auditable, but analysts still need the flexibility to correct ingestion errors.** 

To solve this, I designed a two-layer model. When a file is uploaded, we store the exact, unedited rows as `RawRecords`. These are immutable. Then, the system generates an editable `EmissionRecord` for each raw row. Analysts interact with the `EmissionRecord`—normalizing units, overriding emission factors, or flagging issues—while the original `RawRecord` remains intact as a source of truth for auditors.

---

## How the Tables Connect

The relationships are structured hierarchically:
- **Organizations** upload **Data Sources** (files).
- Each **Data Source** contains multiple **Raw Records** (the exact rows from the CSV).
- Each **Raw Record** maps to an **Emission Record** (the calculable, reviewable data).
- Every change to an **Emission Record** generates an **Audit Event**.

---

## Core Entities

### 1. Organization
This is the root of our multi-tenancy model. Every piece of data in the system is tied to an organization. For this prototype, row-level multi-tenancy (using foreign keys) was chosen because it easily scales to hundreds of clients and keeps the database simple to query.

### 2. DataSource
Whenever a client uploads a file (like an SAP extract or a utility bill), a `DataSource` is created. This acts as the anchor for data lineage. It tracks the original filename, who uploaded it, and exactly how many rows succeeded, failed, or were automatically flagged for review. Tracking row counts is essential—if a client uploads a 500-row file and only 320 records are generated, the analyst immediately knows there is a parsing issue.

### 3. RawRecord
The `RawRecord` stores the verbatim row from the uploaded file using a JSON structure. Because SAP data, utility bills, and Concur travel logs have entirely different columns, storing the raw row as JSON provides maximum flexibility without cluttering the database with dozens of empty columns. 

Most importantly, this table is **immutable**. If an auditor asks, "What data did the client originally provide?", this table provides the undisputed answer.

### 4. EmissionRecord
This is where the actual ESG work happens. The `EmissionRecord` takes the raw data and normalizes it into standard units (e.g., converting gallons to liters) and applies the correct emission factors (like DEFRA or eGRID) to calculate total kilograms of CO2e.

To ensure strict compliance with the GHG Protocol, this table:
- Categorizes emissions into Scope 1, 2, or 3.
- Stores both the original value and the normalized value (so analysts can trace the math).
- Records exactly which emission factor was used and its source (e.g., "DEFRA 2024").
- Separates Scope 2 emissions into *Location-based* and *Market-based* totals, as dual reporting is a mandatory requirement.

The `EmissionRecord` moves through a strict lifecycle: **Pending → Approved → Locked**. Once an analyst locks a record, it becomes a permanent part of the organization's carbon ledger.

### 5. AuditEvent
Transparency is paramount in carbon accounting. The `AuditEvent` table is an append-only log that tracks every single action taken on an `EmissionRecord`. Whether an analyst changes a fuel type, flags a record, or approves it, an audit event is generated with a timestamp, the user's name, and the exact details of the change. This guarantees that the system is fully prepared for third-party assurance.

---

## Future Considerations

While this model is robust, a production version would naturally expand on it. For example, we currently store the emission factor source (like "DEFRA 2024") as a text field. As the system scales, this could be migrated to a dedicated version-controlled table to allow for retroactive recalculations when global emission factors are updated. However, the current architecture comfortably meets the requirements for a secure, auditable prototype.
