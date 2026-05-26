# Research and Source Analysis

To ensure this prototype can handle the messy reality of enterprise data, I conducted targeted research into the actual export formats used by SAP, utility companies, and corporate travel platforms. This document summarizes my findings and explains how the sample data was constructed to test our system against real-world challenges.

---

## 1. SAP Fuel and Procurement Data

### Real-World Context
SAP does not have a single, universal export format. For tracking fuel consumption, analysts typically run a "Material Document List" report and export it to a flat file. Depending on the company's regional settings, these files can be highly idiosyncratic. For example, European systems often use semicolons as delimiters and format numbers with commas as decimal points (e.g., `1.234,56`). 

### How Our System Adapts
The sample data provided to the system intentionally includes these regional quirks. It features a mix of European and US number formats, various fuel types (including edge cases like natural gas measured in cubic meters), and different movement types. I also included entries for AdBlue—a diesel exhaust fluid that appears in SAP fuel reports but produces no direct carbon emissions. Our parser successfully identifies these nuances, standardizes the formatting, and applies the correct logic without requiring the client to manually clean their data first.

### Future Considerations
In a production environment, simply reading the material descriptions is not enough. We would eventually need to integrate with the client's SAP Material Master to definitively classify items. Additionally, a robust mapping of cost centers to physical locations would be required to accurately report emissions by facility.

---

## 2. Utility Electricity Data

### Real-World Context
While standardized digital formats like Green Button exist, they suffer from inconsistent support across utility providers. In practice, facilities teams download monthly billing summaries as CSVs from their utility portals. These summaries are notoriously inconsistent: billing periods rarely match calendar months, and meter reads are frequently estimated by the utility provider rather than physically verified.

### How Our System Adapts
The sample data reflects a multi-site portfolio, featuring meters in different regulatory regions (such as Texas, Pennsylvania, and the UK). Because the carbon intensity of the power grid varies drastically by location, our system references regional emission factors (like the EPA's eGRID subregions) to ensure accurate calculations. The sample data also deliberately misaligns billing dates and includes estimated meter reads, proving that our system can gracefully ingest imperfect data, flag estimates for analyst review, and maintain a reliable audit trail.

### Future Considerations
Because every utility formats their CSVs differently, a full-scale deployment would require a configurable mapping tool so implementation managers can easily link utility-specific columns to our standard database schema. We would also need to build a workflow for ingesting Renewable Energy Certificates (RECs) to accurately report market-based Scope 2 emissions.

---

## 3. Corporate Travel Data

### Real-World Context
SAP Concur processes a massive portion of global corporate travel. A standard Concur expense export provides a line-by-line breakdown of a trip—airfare, hotels, and ground transport. However, it notably lacks the specific data required for carbon accounting: it provides airport codes but no flight distances, and hotel stays but no energy usage metrics.

### How Our System Adapts
Our travel parser is designed to bridge these gaps. For flights, it takes the provided airport codes, looks up their exact geographic coordinates using a database of over 8,000 airports, and calculates the flight distance. It then applies an aviation-standard 8% uplift to account for routing inefficiencies and uses DEFRA emission factors to determine the carbon footprint. 

For ground transport like taxis and car rentals, where distance is rarely logged, the system applies a conservative daily mileage estimate and flags the record for review. The sample data encompasses a wide variety of scenarios, from domestic economy flights to long-haul business class trips, ensuring our calculation engine handles the complex variance of corporate travel.

### Future Considerations
Currently, our estimates for car rentals are conservative fallbacks. In the future, integrating with corporate mileage reimbursement systems—which capture exact odometer readings—would significantly improve the precision of our ground transport emissions data.
