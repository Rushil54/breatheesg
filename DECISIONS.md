# Technical and Product Decisions

Building a prototype in four days requires making decisive choices about what to include and how to interpret ambiguous requirements. This document outlines the key decisions made for each data source, the practical reasoning behind them, and the questions I would normally ask a Product Manager to refine the approach.

---

## 1. SAP Fuel & Procurement Data

### Using Flat Files Instead of Direct APIs
For enterprise clients using SAP, setting up a direct OData or IDoc API integration is a massive, multi-week undertaking that requires navigating corporate firewalls and IT approvals. In the real world, the onboarding phase almost always begins with flat file exports (like an MB51 material document list). I chose to build a robust CSV parser because it reflects how we will actually receive data during a client's first six months.

### Filtering by Consumption
The parser specifically filters for goods issues (movement types 201 and 261), which represent fuel that has actually been consumed. I deliberately ignored goods receipts (fuel arriving at the facility) and purchase orders. Including purchases alongside consumption would lead to double-counting the same fuel. 

*Questions for the PM: Does the client track fleet fuel through warehouse goods issues, or do they use specialized vehicle measurement documents? Are there direct fuel purchases via credit cards that bypass the warehouse entirely?*

---

## 2. Utility Electricity Data

### Monthly Bill Summaries Over Interval Data
While smart meters provide highly granular 15-minute interval data, facilities managers typically download monthly billing summaries from their utility portals. I designed the parser to accept these monthly summaries because they are universally available, whereas advanced data formats like Green Button Connect are often unsupported by smaller utilities.

### Handling Estimated Reads and Billing Cycles
Utility bills rarely align perfectly with calendar months (e.g., a bill might cover December 17th to January 15th). The system stores the exact start and end dates of the billing cycle so that we can accurately prorate emissions across calendar months later. Furthermore, if a utility provides an "estimated" meter read, the system ingests it but automatically flags it for the analyst. Rejecting estimated reads would create gaps in the data, but flagging them ensures the analyst knows to look out for a true-up on the next bill.

*Questions for the PM: How many meters does the client manage? If it's hundreds, manual CSV uploads will become a bottleneck, and we should explore automated integrations like ENERGY STAR Portfolio Manager.*

---

## 3. Corporate Travel Data

### Concur Exports Over Direct Integration
SAP Concur is the industry standard for corporate travel. While API integrations are valuable, they require lengthy OAuth approvals. A standard Concur expense export is something a finance team can generate on day one.

### Calculating Flight Distances and Uplift
Concur exports provide airport codes but not flight distances. To solve this, the system uses an open-source database of over 8,000 airports to look up coordinates and calculates the distance using the Haversine formula. 

Crucially, I also applied an 8% uplift to the flight distance. This is an aviation standard (recommended by ICAO and DEFRA) that accounts for real-world inefficiencies like holding patterns and non-linear routing. I also chose to use emission factors that include "Radiative Forcing," which accounts for the broader climate impact of contrails at high altitudes, ensuring our calculations are conservative and compliant with the GHG Protocol.

### Estimating Missing Ground Transport Data
Car rentals and taxis often appear on expense reports purely as financial costs without distance logs. Instead of dropping these records, the system applies a conservative daily distance estimate (e.g., 60 km per day for a rental car) and automatically flags the record. This allows the system to capture the emissions while prompting the analyst to provide better data if they have it.

*Questions for the PM: Does the client collect employee mileage reimbursement claims? Those claims contain exact odometer readings and would be far more accurate than our current estimation logic.*

---

## General Architecture Decisions

### Authentication and Database
I utilized token-based authentication because it is lightweight, stateless, and perfectly suited for a React frontend communicating with a Django API. For the database, the model is fully compatible with PostgreSQL for production, utilizing JSON fields to handle the unpredictable nature of raw client data.

### Single-Organization Focus
The database is structured to support multi-tenancy—every record is tied to an organization. However, to keep the prototype focused on the core analyst workflow, I streamlined the user experience around a single organization rather than building out a complex administrative dashboard for managing multiple tenants.
