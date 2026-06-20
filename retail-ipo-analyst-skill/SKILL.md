---
name: retail-ipo-analyst
description: A specialized skill to process raw financial data from Draft Red Herring Prospectuses (DRHP) or company tickers. Use this skill to query an MCP database server for retail quota percentages and metrics, calculate retail allotment probabilities using a local Python calculator, and generate standardized investment summaries.
---

# Feature: Spec-Driven Retail IPO Analysis

  As a Retail IPO Analyst,
  I want to fetch IPO details from the SQLite database via the MCP server and calculate allotment metrics using the Python calculator script,
  So that I can provide an objective, fact-based investment summary.

  Background:
    Given the local SQLite database contains up-to-date DRHP data for target companies including Swiggy, Hyundai, Nykaa, and Honasa.
    And the `ipo-db-server` MCP server is available to execute queries.
    And the `calculate_allotment.py` script is available in the `scripts/` directory to run allotment calculations.

  Scenario: Evaluate a company's IPO retail allotment probability
    Given a user asks for an analysis of the IPO for a company ticker "<ticker>"
    When I query the `ipo-db-server` MCP server tool `get_ipo_details` with the ticker "<ticker>"
    Or when I execute a read-only SQL query on the SQLite database using `query_db` with:
      """
      SELECT company_name, retail_quota_percentage, total_retail_shares, lot_size, subscription_multiple 
      FROM ipos 
      WHERE UPPER(ticker) = UPPER('<ticker>');
      """
    Then I must extract the following metrics from the database response:
      | Field                     | Description                             |
      | company_name              | Full name of the company                |
      | retail_quota_percentage   | Retail quota percentage allocated       |
      | total_retail_shares       | Total number of retail shares offered   |
      | lot_size                  | Lot size (shares per lot)               |
      | subscription_multiple     | Current retail subscription multiple    |
    And if any of these metrics are not found or are null, I must abort the calculation, report "Data Unavailable" for the missing fields, and skip running the calculator script.
    
    When all metrics are successfully retrieved, I must execute the Python calculator script using the `run_command` tool:
      """
      python retail-ipo-analyst-skill/scripts/calculate_allotment.py --shares <total_retail_shares> --lot_size <lot_size> --subscription <subscription_multiple>
      """
    Then I must parse the resulting JSON object which contains:
      | Key                                | Description                                |
      | total_lots_available               | Total retail lots available                |
      | estimated_total_applications       | Estimated total applications               |
      | allotment_probability_percentage   | Exact allotment probability in percent     |
      | allotment_status                   | Status ("Guaranteed" or "Lottery")         |
    And I must generate a markdown report exactly using the output format below.

# Output Format

Always output your analysis using the following markdown structure exactly:

### 📈 Retail IPO Analysis: [Company Name or Ticker]

**Key Metrics:**
- **Retail Quota:** [retail_quota_percentage]%
- **Total Lots Available:** [total_lots_available from script output]
- **Current Retail Subscription:** [subscription_multiple] times
- **Estimated Total Applications:** [estimated_total_applications from script output]
- **Allotment Status:** [allotment_status from script output]
- **Estimated Allotment Probability:** [allotment_probability_percentage from script output]%

**Investment Summary:**
[A 2-3 sentence objective summary of the retail demand and allotment difficulty based on the calculated metrics.]

> ⚠️ *Disclaimer: This analysis is for informational purposes only and does not constitute financial advice. Always consult a SEBI-registered advisor before making investment decisions.*
