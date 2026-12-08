"""
Synthetic Data Generator for Financial Fraud Investigation System.

Generates three CSV files with realistic, interconnected fraud investigation data:
  - alerts.csv      : 5 fraud alerts (one per case)
  - customers.csv   : 50 customers with varied risk profiles
  - transactions.csv : 350+ transactions with embedded fraud patterns

Cases:
  CASE-001: Structuring (cash deposits below $10,000 reporting threshold)
  CASE-002: Money Mule Activity (rapid receive-and-forward pattern)
  CASE-003: Rapid Movement of Funds (quick in-out with layering)
  CASE-004: Suspicious International Transfers (high-risk jurisdictions)
  CASE-005: Synthetic Identity Fraud (new identity, credit buildup, bust-out)

Design decisions:
  - Each case has a primary suspect customer and 2-5 related customers.
  - Transactions include both suspicious and legitimate activity for realism.
  - Timestamps span Oct-Nov 2026 to create plausible investigation windows.
  - Amounts, frequencies, and patterns match real-world typologies.
  - No real PII is used; all names, accounts, and addresses are fictional.
"""

import csv
import os
import random
from datetime import datetime, timedelta

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))

random.seed(42)  # Reproducible data


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def rand_dt(start: datetime, end: datetime) -> datetime:
    """Random datetime between start and end."""
    delta = end - start
    random_seconds = random.randint(0, int(delta.total_seconds()))
    return start + timedelta(seconds=random_seconds)


def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def rand_amount(low: float, high: float) -> float:
    return round(random.uniform(low, high), 2)


# ============================================================================
# CUSTOMERS - 50 total across 5 cases
# ============================================================================

customers = [
    # --- CASE-001: Structuring (CUST-001 primary suspect) ---
    {"customer_id": "CUST-001", "name": "Marcus J. Whitfield", "risk_rating": "HIGH",
     "account_open_date": "2024-03-15", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Self-Employed Contractor",
     "annual_income": 65000, "account_number": "ACC-10001", "branch": "Downtown Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-002", "name": "Linda R. Whitfield", "risk_rating": "MEDIUM",
     "account_open_date": "2024-03-15", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Homemaker",
     "annual_income": 0, "account_number": "ACC-10002", "branch": "Downtown Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-003", "name": "Derek T. Whitfield", "risk_rating": "LOW",
     "account_open_date": "2025-01-10", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "College Student",
     "annual_income": 12000, "account_number": "ACC-10003", "branch": "Eastside Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-004", "name": "Patricia M. Gonzalez", "risk_rating": "LOW",
     "account_open_date": "2022-07-20", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Retail Manager",
     "annual_income": 52000, "account_number": "ACC-10004", "branch": "Westend Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-005", "name": "Whitfield Home Repairs LLC", "risk_rating": "MEDIUM",
     "account_open_date": "2024-06-01", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Home Improvement Services",
     "annual_income": 180000, "account_number": "ACC-10005", "branch": "Downtown Branch",
     "cases": ["CASE-001"]},

    # --- CASE-002: Money Mule Activity (CUST-006 primary suspect) ---
    {"customer_id": "CUST-006", "name": "Alexei Petrov", "risk_rating": "HIGH",
     "account_open_date": "2026-06-20", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Unemployed",
     "annual_income": 0, "account_number": "ACC-20001", "branch": "Northgate Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-007", "name": "Yuki Tanaka", "risk_rating": "HIGH",
     "account_open_date": "2026-07-05", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Part-Time Tutor",
     "annual_income": 15000, "account_number": "ACC-20002", "branch": "Southside Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-008", "name": "Maria Santos", "risk_rating": "MEDIUM",
     "account_open_date": "2026-07-15", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Freelance Translator",
     "annual_income": 22000, "account_number": "ACC-20003", "branch": "Midtown Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-009", "name": "James K. Oduya", "risk_rating": "HIGH",
     "account_open_date": "2026-08-01", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Delivery Driver",
     "annual_income": 28000, "account_number": "ACC-20004", "branch": "Eastside Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-010", "name": "Elena Voss", "risk_rating": "MEDIUM",
     "account_open_date": "2026-06-25", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Cashier",
     "annual_income": 24000, "account_number": "ACC-20005", "branch": "Northgate Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-011", "name": "David Chen", "risk_rating": "LOW",
     "account_open_date": "2023-02-10", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Software Developer",
     "annual_income": 95000, "account_number": "ACC-20006", "branch": "Midtown Branch",
     "cases": ["CASE-002"]},

    # --- CASE-003: Rapid Movement of Funds (CUST-012 primary suspect) ---
    {"customer_id": "CUST-012", "name": "Global Trade Dynamics Inc.", "risk_rating": "HIGH",
     "account_open_date": "2026-04-01", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Import/Export Consulting",
     "annual_income": 500000, "account_number": "ACC-30001", "branch": "Financial District",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-013", "name": "Raymond A. Fischer", "risk_rating": "HIGH",
     "account_open_date": "2026-04-01", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Company Director",
     "annual_income": 120000, "account_number": "ACC-30002", "branch": "Financial District",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-014", "name": "Sapphire Logistics LLC", "risk_rating": "MEDIUM",
     "account_open_date": "2026-05-15", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Freight and Logistics",
     "annual_income": 350000, "account_number": "ACC-30003", "branch": "Westend Branch",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-015", "name": "Nadia K. Volkov", "risk_rating": "MEDIUM",
     "account_open_date": "2025-11-20", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Accountant",
     "annual_income": 72000, "account_number": "ACC-30004", "branch": "Southside Branch",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-016", "name": "Crescent Bay Ventures", "risk_rating": "HIGH",
     "account_open_date": "2026-06-10", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Investment Consulting",
     "annual_income": 0, "account_number": "ACC-30005", "branch": "Financial District",
     "cases": ["CASE-003"]},

    # --- CASE-004: Suspicious International Transfers (CUST-017 primary suspect) ---
    {"customer_id": "CUST-017", "name": "Hassan Al-Farsi", "risk_rating": "HIGH",
     "account_open_date": "2025-09-10", "country": "US", "customer_type": "Individual",
     "pep_status": 1, "sanctions_flag": 0, "occupation": "Import Business Owner",
     "annual_income": 85000, "account_number": "ACC-40001", "branch": "Downtown Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-018", "name": "Farsi Trading Company", "risk_rating": "HIGH",
     "account_open_date": "2025-09-15", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Textile Import/Export",
     "annual_income": 420000, "account_number": "ACC-40002", "branch": "Downtown Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-019", "name": "Priya Sharma", "risk_rating": "MEDIUM",
     "account_open_date": "2024-01-20", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Jewelry Designer",
     "annual_income": 55000, "account_number": "ACC-40003", "branch": "Midtown Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-020", "name": "Viktor Lebedev", "risk_rating": "HIGH",
     "account_open_date": "2026-02-05", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 1, "occupation": "Commodities Broker",
     "annual_income": 150000, "account_number": "ACC-40004", "branch": "Financial District",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-021", "name": "Oceanic Exports Ltd.", "risk_rating": "MEDIUM",
     "account_open_date": "2025-06-01", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Seafood Export",
     "annual_income": 600000, "account_number": "ACC-40005", "branch": "Eastside Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-022", "name": "Fatima Zahra", "risk_rating": "LOW",
     "account_open_date": "2023-08-15", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "University Professor",
     "annual_income": 78000, "account_number": "ACC-40006", "branch": "Northgate Branch",
     "cases": ["CASE-004"]},

    # --- CASE-005: Synthetic Identity Fraud (CUST-023 primary suspect) ---
    {"customer_id": "CUST-023", "name": "Jordan M. Calloway", "risk_rating": "HIGH",
     "account_open_date": "2026-01-12", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Freelance Consultant",
     "annual_income": 45000, "account_number": "ACC-50001", "branch": "Southside Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-024", "name": "Taylor R. Calloway", "risk_rating": "HIGH",
     "account_open_date": "2026-03-05", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Online Reseller",
     "annual_income": 30000, "account_number": "ACC-50002", "branch": "Westend Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-025", "name": "Calloway Digital Services", "risk_rating": "MEDIUM",
     "account_open_date": "2026-04-20", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "IT Consulting",
     "annual_income": 0, "account_number": "ACC-50003", "branch": "Southside Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-026", "name": "Morgan S. Davis", "risk_rating": "HIGH",
     "account_open_date": "2026-05-10", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Gig Worker",
     "annual_income": 18000, "account_number": "ACC-50004", "branch": "Eastside Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-027", "name": "Apex Credit Solutions LLC", "risk_rating": "MEDIUM",
     "account_open_date": "2025-10-01", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Credit Repair Services",
     "annual_income": 200000, "account_number": "ACC-50005", "branch": "Midtown Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-028", "name": "Robin A. Prescott", "risk_rating": "LOW",
     "account_open_date": "2021-05-30", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Registered Nurse",
     "annual_income": 68000, "account_number": "ACC-50006", "branch": "Northgate Branch",
     "cases": ["CASE-005"]},

    # --- Additional background customers for realism (CUST-029 to CUST-050) ---
    {"customer_id": "CUST-029", "name": "Samuel T. Brooks", "risk_rating": "LOW",
     "account_open_date": "2020-04-12", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "High School Teacher",
     "annual_income": 55000, "account_number": "ACC-60001", "branch": "Westend Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-030", "name": "Angela M. Rivera", "risk_rating": "LOW",
     "account_open_date": "2019-11-05", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Dental Hygienist",
     "annual_income": 62000, "account_number": "ACC-60002", "branch": "Eastside Branch",
     "cases": ["CASE-004"]},

    # CASE-001 background population
    {"customer_id": "CUST-031", "name": "Ruth E. Whitfield", "risk_rating": "LOW",
     "account_open_date": "2021-08-17", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Retired Teacher",
     "annual_income": 41000, "account_number": "ACC-70001", "branch": "Downtown Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-032", "name": "Corner Stop Convenience", "risk_rating": "MEDIUM",
     "account_open_date": "2022-02-14", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Convenience Retail",
     "annual_income": 240000, "account_number": "ACC-70002", "branch": "Westend Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-033", "name": "Nathaniel R. Cole", "risk_rating": "LOW",
     "account_open_date": "2023-06-30", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Electrician",
     "annual_income": 58000, "account_number": "ACC-70003", "branch": "Eastside Branch",
     "cases": ["CASE-001"]},
    {"customer_id": "CUST-034", "name": "Bright Leaf Landscaping", "risk_rating": "MEDIUM",
     "account_open_date": "2021-03-22", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Landscaping Services",
     "annual_income": 140000, "account_number": "ACC-70004", "branch": "Northgate Branch",
     "cases": ["CASE-001"]},

    # CASE-002 background population
    {"customer_id": "CUST-035", "name": "Grace O. Bennett", "risk_rating": "LOW",
     "account_open_date": "2020-09-08", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Pharmacy Technician",
     "annual_income": 44000, "account_number": "ACC-70005", "branch": "Midtown Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-036", "name": "Metro courier Services LLC", "risk_rating": "MEDIUM",
     "account_open_date": "2023-01-19", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Same-Day Courier",
     "annual_income": 190000, "account_number": "ACC-70006", "branch": "Southside Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-037", "name": "Ibrahim H. Nassar", "risk_rating": "LOW",
     "account_open_date": "2022-11-02", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Taxi Driver",
     "annual_income": 39000, "account_number": "ACC-70007", "branch": "Northgate Branch",
     "cases": ["CASE-002"]},
    {"customer_id": "CUST-038", "name": "Lena M. Fischer", "risk_rating": "LOW",
     "account_open_date": "2021-07-11", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Bookkeeper",
     "annual_income": 51000, "account_number": "ACC-70008", "branch": "Financial District",
     "cases": ["CASE-002"]},

    # CASE-003 background population
    {"customer_id": "CUST-039", "name": "Harbor Point Freight LLC", "risk_rating": "MEDIUM",
     "account_open_date": "2022-05-26", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Freight Brokerage",
     "annual_income": 320000, "account_number": "ACC-70009", "branch": "Financial District",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-040", "name": "Samuel K. Adler", "risk_rating": "LOW",
     "account_open_date": "2020-02-28", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Marine Insurance Broker",
     "annual_income": 96000, "account_number": "ACC-70010", "branch": "Financial District",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-041", "name": "Silverline Manufacturing Co.", "risk_rating": "LOW",
     "account_open_date": "2019-10-14", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Industrial Parts Manufacturing",
     "annual_income": 780000, "account_number": "ACC-70011", "branch": "Westend Branch",
     "cases": ["CASE-003"]},
    {"customer_id": "CUST-042", "name": "Diane P. Okafor", "risk_rating": "LOW",
     "account_open_date": "2023-03-07", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Logistics Coordinator",
     "annual_income": 62000, "account_number": "ACC-70012", "branch": "Midtown Branch",
     "cases": ["CASE-003"]},

    # CASE-004 background population
    {"customer_id": "CUST-043", "name": "Rahul R. Mehta", "risk_rating": "LOW",
     "account_open_date": "2021-12-03", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Software Engineer",
     "annual_income": 105000, "account_number": "ACC-70013", "branch": "Midtown Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-044", "name": "Golden Arc Textiles Inc.", "risk_rating": "MEDIUM",
     "account_open_date": "2022-08-21", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Textile Wholesale",
     "annual_income": 410000, "account_number": "ACC-70014", "branch": "Downtown Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-045", "name": "Yusuf A. Demir", "risk_rating": "LOW",
     "account_open_date": "2020-06-15", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Restaurant Owner",
     "annual_income": 72000, "account_number": "ACC-70015", "branch": "Eastside Branch",
     "cases": ["CASE-004"]},
    {"customer_id": "CUST-046", "name": "Miriam L. Cohen", "risk_rating": "LOW",
     "account_open_date": "2018-04-09", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Architect",
     "annual_income": 88000, "account_number": "ACC-70016", "branch": "Northgate Branch",
     "cases": ["CASE-004"]},

    # CASE-005 background population
    {"customer_id": "CUST-047", "name": "Tyler J. Brooks", "risk_rating": "LOW",
     "account_open_date": "2022-10-25", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Graphic Designer",
     "annual_income": 48000, "account_number": "ACC-70017", "branch": "Southside Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-048", "name": "Northstar Office Supply", "risk_rating": "MEDIUM",
     "account_open_date": "2021-01-30", "country": "US", "customer_type": "Corporate",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Office Equipment Retail",
     "annual_income": 260000, "account_number": "ACC-70018", "branch": "Westend Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-049", "name": "Priscilla A. Moore", "risk_rating": "LOW",
     "account_open_date": "2019-07-19", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Medical Assistant",
     "annual_income": 43000, "account_number": "ACC-70019", "branch": "Midtown Branch",
     "cases": ["CASE-005"]},
    {"customer_id": "CUST-050", "name": "Owen P. Fitzgerald", "risk_rating": "LOW",
     "account_open_date": "2023-09-12", "country": "US", "customer_type": "Individual",
     "pep_status": 0, "sanctions_flag": 0, "occupation": "Warehouse Associate",
     "annual_income": 37000, "account_number": "ACC-70020", "branch": "Eastside Branch",
     "cases": ["CASE-005"]},
]


# ============================================================================
# ALERTS - 5 alerts, one per case
# ============================================================================

alerts = [
    {
        "alert_id": "ALT-2026-001",
        "case_id": "CASE-001",
        "alert_type": "Structuring",
        "severity": "HIGH",
        "trigger_reason": (
            "Transaction monitoring system detected 14 cash deposits by customer CUST-001 "
            "(Marcus J. Whitfield) totaling ${structuring_total:,.0f} over a 21-day period, with individual "
            "amounts ranging from $7,200 to $9,800 - all below the $10,000 Currency Transaction "
            "Report threshold. Deposits were made across four different branches. Related account "
            "holders (CUST-002, CUST-003) also made sub-threshold cash deposits during the same period."
        ),
        "source_system": "Transaction Monitoring System",
        "alert_timestamp": "2026-10-28 09:15:00",
        "customer_ids": ["CUST-001", "CUST-002", "CUST-003", "CUST-004", "CUST-005"],
    },
    {
        "alert_id": "ALT-2026-002",
        "case_id": "CASE-002",
        "alert_type": "Money Mule Activity",
        "severity": "HIGH",
        "trigger_reason": (
            "Behavioral analytics flagged customer CUST-006 (Alexei Petrov) for a pattern consistent "
            "with money mule activity. The recently opened account received 8 inbound wire transfers "
            "totaling ${mule_in_total:,.0f} from multiple unrelated senders over 15 days, followed by rapid outbound "
            "wire transfers to overseas accounts within 24-48 hours of each receipt. Similar patterns "
            "detected for CUST-007 (Yuki Tanaka) and CUST-009 (James K. Oduya). All accounts opened "
            "within a 6-week window."
        ),
        "source_system": "Behavioral Analytics Engine",
        "alert_timestamp": "2026-11-02 14:30:00",
        "customer_ids": ["CUST-006", "CUST-007", "CUST-008", "CUST-009", "CUST-010", "CUST-011"],
    },
    {
        "alert_id": "ALT-2026-003",
        "case_id": "CASE-003",
        "alert_type": "Rapid Movement of Funds",
        "severity": "CRITICAL",
        "trigger_reason": (
            "Velocity alert triggered for corporate account CUST-012 (Global Trade Dynamics Inc.). "
            "Account received ${rapid_in_total:,.0f} in incoming wires over 10 days from three shell-like entities, "
            "with 92% of funds transferred out within 48 hours to accounts at other domestic and offshore "
            "banks. Director Raymond Fischer (CUST-013) also received personal transfers from the corporate "
            "account. No legitimate trade documentation on file."
        ),
        "source_system": "Wire Transfer Monitoring System",
        "alert_timestamp": "2026-11-05 11:00:00",
        "customer_ids": ["CUST-012", "CUST-013", "CUST-014", "CUST-015", "CUST-016"],
    },
    {
        "alert_id": "ALT-2026-004",
        "case_id": "CASE-004",
        "alert_type": "Suspicious International Transfers",
        "severity": "HIGH",
        "trigger_reason": (
            "OFAC and geographic risk screening flagged customer CUST-017 (Hassan Al-Farsi), a PEP-linked "
            "individual, for 11 international wire transfers totaling ${intl_out_total:,.0f} to high-risk jurisdictions "
            "including sanctioned-adjacent regions. Transfers routed through intermediary accounts at "
            "Farsi Trading Company (CUST-018) with vague invoice descriptions. Counter-party CUST-020 "
            "(Viktor Lebedev) has an active sanctions advisory flag."
        ),
        "source_system": "Sanctions and PEP Screening System",
        "alert_timestamp": "2026-11-08 08:45:00",
        "customer_ids": ["CUST-017", "CUST-018", "CUST-019", "CUST-020", "CUST-021", "CUST-022"],
    },
    {
        "alert_id": "ALT-2026-005",
        "case_id": "CASE-005",
        "alert_type": "Synthetic Identity Fraud",
        "severity": "HIGH",
        "trigger_reason": (
            "Identity verification and credit behavior analytics flagged customer CUST-023 (Jordan M. "
            "Calloway) for synthetic identity indicators. The customer's credit file shows a thin history "
            "with rapid credit line increases, an SSN issued in 2025 with no prior credit activity, and "
            "address links to multiple recently opened accounts (CUST-024, CUST-026). Authorized user "
            "piggybacking detected on established account CUST-028. Business entity CUST-025 (Calloway "
            "Digital Services) incorporated 2 months after personal account opening with no revenue history."
        ),
        "source_system": "Identity Verification and Credit Analytics",
        "alert_timestamp": "2026-11-10 10:20:00",
        "customer_ids": ["CUST-023", "CUST-024", "CUST-025", "CUST-026", "CUST-027", "CUST-028"],
    },
]


# ============================================================================
# TRANSACTIONS GENERATOR
# ============================================================================

transactions = []
txn_counter = 0


def add_txn(case_id, customer_id, dt, amount, txn_type, channel, counterparty,
            counterparty_country, description, is_suspicious=0):
    global txn_counter
    txn_counter += 1
    transactions.append({
        "transaction_id": f"TXN-{txn_counter:05d}",
        "case_id": case_id,
        "customer_id": customer_id,
        "transaction_date": fmt_dt(dt),
        "amount": round(amount, 2),
        "currency": "USD",
        "transaction_type": txn_type,
        "channel": channel,
        "counterparty": counterparty,
        "counterparty_country": counterparty_country,
        "description": description,
        "is_suspicious": is_suspicious,
    })


# ---------------------------------------------------------------------------
# CASE-001: Structuring - Sub-$10K cash deposits
# ---------------------------------------------------------------------------

base_date = datetime(2026, 10, 5)

# Marcus Whitfield (CUST-001): 14 cash deposits below $10K across branches
structuring_amounts = [
    9800, 9500, 8700, 9200, 7800, 9600, 8400, 9100, 7500, 9700, 8900, 9300, 7200, 9400
]
branches = ["Downtown Branch", "Eastside Branch", "Westend Branch", "Northgate Branch"]
for i, amt in enumerate(structuring_amounts):
    dt = base_date + timedelta(days=i * 1.5, hours=random.randint(9, 16))
    branch = random.choice(branches)
    add_txn("CASE-001", "CUST-001", dt, amt, "Cash Deposit", branch,
            "Self", "US",
            f"Cash deposit at {branch}", is_suspicious=1)

# Marcus - legitimate transactions mixed in
for i in range(8):
    dt = base_date + timedelta(days=random.randint(0, 25), hours=random.randint(8, 20))
    add_txn("CASE-001", "CUST-001", dt, rand_amount(50, 350), "Debit Card",
            "POS", random.choice(["Walmart", "Home Depot", "Shell Gas", "Kroger", "Target"]),
            "US", "Retail purchase", is_suspicious=0)

# Linda Whitfield (CUST-002): 4 sub-threshold deposits (family member helping)
for i in range(4):
    dt = base_date + timedelta(days=random.randint(3, 20), hours=random.randint(10, 15))
    amt = rand_amount(5000, 8500)
    add_txn("CASE-001", "CUST-002", dt, amt, "Cash Deposit",
            random.choice(["Downtown Branch", "Eastside Branch"]),
            "Self", "US", "Cash deposit", is_suspicious=1)

# Linda - normal spending
for i in range(5):
    dt = base_date + timedelta(days=random.randint(0, 25), hours=random.randint(8, 20))
    add_txn("CASE-001", "CUST-002", dt, rand_amount(20, 200), "Debit Card",
            "POS", random.choice(["Publix", "CVS", "Starbucks"]), "US",
            "Daily purchase", is_suspicious=0)

# Derek Whitfield (CUST-003): 3 sub-threshold deposits (son)
for i in range(3):
    dt = base_date + timedelta(days=random.randint(5, 22), hours=random.randint(11, 17))
    amt = rand_amount(4000, 7000)
    add_txn("CASE-001", "CUST-003", dt, amt, "Cash Deposit",
            "Eastside Branch", "Self", "US",
            "Cash deposit", is_suspicious=1)

# CUST-004 Patricia: legitimate customer, receives a transfer from Marcus
add_txn("CASE-001", "CUST-004", base_date + timedelta(days=12), 2500, "ACH Transfer",
        "Online", "Marcus J. Whitfield", "US", "Payment for services", is_suspicious=0)

# CUST-005 Business account: receives structured cash and pays out
for i in range(5):
    dt = base_date + timedelta(days=random.randint(2, 20), hours=random.randint(9, 16))
    amt = rand_amount(6000, 9500)
    add_txn("CASE-001", "CUST-005", dt, amt, "Cash Deposit",
            "Downtown Branch", "Marcus J. Whitfield", "US",
            "Business revenue deposit", is_suspicious=1)

for i in range(4):
    dt = base_date + timedelta(days=random.randint(5, 25), hours=random.randint(9, 16))
    add_txn("CASE-001", "CUST-005", dt, rand_amount(1500, 4500), "Check",
            "Branch", random.choice(["Supplier A", "Vendor B", "Materials Co"]), "US",
            "Business expense", is_suspicious=0)


# ---------------------------------------------------------------------------
# CASE-002: Money Mule - Receive and rapidly forward
# ---------------------------------------------------------------------------

base_date_2 = datetime(2026, 10, 15)

# CUST-006 Alexei Petrov (primary mule): inbound wires then rapid outbound
mule_senders = ["Unknown Sender Alpha", "Digital Pay Corp", "FastCash Online",
                "RewardsPay Ltd", "QuickFund Services"]
mule_destinations = ["Beneficiary Oleg K., Cyprus", "Beneficiary Sun Wei, Hong Kong",
                     "Beneficiary Anna M., Latvia"]
for i in range(8):
    recv_dt = base_date_2 + timedelta(days=i * 2, hours=random.randint(8, 14))
    amt = rand_amount(8000, 15000)
    add_txn("CASE-002", "CUST-006", recv_dt, amt, "Wire Transfer In",
            "Online", random.choice(mule_senders), "US",
            "Inbound wire transfer from unknown sender", is_suspicious=1)
    # Forward within 24-48 hours
    fwd_dt = recv_dt + timedelta(hours=random.randint(18, 42))
    fwd_amt = amt * random.uniform(0.88, 0.95)  # keeps a small commission
    dest = random.choice(mule_destinations)
    country = dest.split(", ")[-1]
    add_txn("CASE-002", "CUST-006", fwd_dt, fwd_amt, "Wire Transfer Out",
            "Online", dest, country,
            "Outbound wire to overseas beneficiary", is_suspicious=1)

# Small ATM withdrawals (commission/personal use)
for i in range(4):
    dt = base_date_2 + timedelta(days=random.randint(1, 18), hours=random.randint(10, 22))
    add_txn("CASE-002", "CUST-006", dt, rand_amount(200, 500), "ATM Withdrawal",
            "ATM", "Self", "US", "ATM cash withdrawal", is_suspicious=0)

# CUST-007 Yuki Tanaka (second mule)
for i in range(6):
    recv_dt = base_date_2 + timedelta(days=i * 2 + 1, hours=random.randint(9, 15))
    amt = rand_amount(6000, 12000)
    add_txn("CASE-002", "CUST-007", recv_dt, amt, "Wire Transfer In",
            "Online", random.choice(mule_senders), "US",
            "Inbound wire from unrelated sender", is_suspicious=1)
    fwd_dt = recv_dt + timedelta(hours=random.randint(20, 46))
    fwd_amt = amt * random.uniform(0.87, 0.94)
    add_txn("CASE-002", "CUST-007", fwd_dt, fwd_amt, "Wire Transfer Out",
            "Online", random.choice(mule_destinations),
            random.choice(["Cyprus", "Hong Kong", "Latvia"]),
            "Outbound wire forwarded", is_suspicious=1)

# CUST-008 Maria Santos: some inbound, less obvious pattern
for i in range(3):
    recv_dt = base_date_2 + timedelta(days=random.randint(3, 15), hours=random.randint(10, 16))
    amt = rand_amount(4000, 8000)
    add_txn("CASE-002", "CUST-008", recv_dt, amt, "Wire Transfer In",
            "Online", random.choice(mule_senders), "US",
            "Inbound wire", is_suspicious=1)
    fwd_dt = recv_dt + timedelta(hours=random.randint(24, 72))
    add_txn("CASE-002", "CUST-008", fwd_dt, amt * 0.9, "Wire Transfer Out",
            "Online", "Beneficiary M. Petrov, Cyprus", "Cyprus",
            "Wire forwarded", is_suspicious=1)

# CUST-009 James Oduya (third mule)
for i in range(5):
    recv_dt = base_date_2 + timedelta(days=i * 3, hours=random.randint(8, 15))
    amt = rand_amount(7000, 14000)
    add_txn("CASE-002", "CUST-009", recv_dt, amt, "Wire Transfer In",
            "Online", random.choice(mule_senders), "US",
            "Inbound wire from unfamiliar source", is_suspicious=1)
    fwd_dt = recv_dt + timedelta(hours=random.randint(16, 40))
    add_txn("CASE-002", "CUST-009", fwd_dt, amt * 0.91, "Wire Transfer Out",
            "Online", random.choice(mule_destinations),
            random.choice(["Cyprus", "Hong Kong"]),
            "Rapid outbound wire", is_suspicious=1)

# CUST-010 Elena Voss: minimal activity
for i in range(3):
    dt = base_date_2 + timedelta(days=random.randint(2, 16), hours=random.randint(9, 17))
    add_txn("CASE-002", "CUST-010", dt, rand_amount(3000, 6000), "Wire Transfer In",
            "Online", "Digital Pay Corp", "US", "Inbound wire", is_suspicious=1)

# CUST-011 David Chen: legitimate customer, coincidental wire sender
for i in range(5):
    dt = base_date_2 + timedelta(days=random.randint(0, 20), hours=random.randint(8, 20))
    add_txn("CASE-002", "CUST-011", dt, rand_amount(80, 300), "Debit Card",
            "POS", random.choice(["Amazon", "Costco", "Best Buy"]), "US",
            "Normal purchase", is_suspicious=0)
add_txn("CASE-002", "CUST-011", base_date_2 + timedelta(days=5), 2000, "Wire Transfer Out",
        "Online", "Yuki Tanaka", "US", "Personal loan repayment", is_suspicious=0)


# ---------------------------------------------------------------------------
# CASE-003: Rapid Movement of Funds - Layering
# ---------------------------------------------------------------------------

base_date_3 = datetime(2026, 10, 20)

# CUST-012 Global Trade Dynamics: massive inflows and rapid outflows
shell_entities = ["Pacific Rim Holdings Ltd", "Emerald Star Enterprises", "Crescent Bay Ventures"]
outbound_banks = ["First National Bank, Cayman Islands", "Zurich Handelsbank, Switzerland",
                  "Metro Commercial Bank, New York", "Island Trust Bank, BVI"]
for i in range(7):
    dt = base_date_3 + timedelta(days=i * 1.5, hours=random.randint(8, 14))
    amt = rand_amount(120000, 250000)
    add_txn("CASE-003", "CUST-012", dt, amt, "Wire Transfer In",
            "Online", random.choice(shell_entities), random.choice(["Cayman Islands", "BVI", "Panama"]),
            "Inbound wire from shell entity", is_suspicious=1)
    # Rapid outflow within 48 hours
    out_dt = dt + timedelta(hours=random.randint(8, 44))
    add_txn("CASE-003", "CUST-012", out_dt, amt * random.uniform(0.92, 0.98),
            "Wire Transfer Out", "Online", random.choice(outbound_banks),
            random.choice(["Cayman Islands", "Switzerland", "BVI"]),
            "Outbound wire to correspondent bank", is_suspicious=1)

# Personal transfers to director CUST-013
for i in range(4):
    dt = base_date_3 + timedelta(days=random.randint(2, 12), hours=random.randint(10, 16))
    add_txn("CASE-003", "CUST-012", dt, rand_amount(15000, 35000), "Internal Transfer",
            "Online", "Raymond A. Fischer", "US",
            "Transfer to company director personal account", is_suspicious=1)

# CUST-013 Raymond Fischer: receives corporate funds, luxury spending
for i in range(6):
    dt = base_date_3 + timedelta(days=random.randint(3, 15), hours=random.randint(10, 20))
    add_txn("CASE-003", "CUST-013", dt, rand_amount(2000, 12000), "Debit Card",
            "POS", random.choice(["Rolex Boutique", "Louis Vuitton", "Mercedes Dealer",
                                  "Four Seasons Hotel", "Tiffany & Co"]), "US",
            "Luxury purchase", is_suspicious=1)

# CUST-014 Sapphire Logistics: receives some pass-through funds
for i in range(4):
    dt = base_date_3 + timedelta(days=random.randint(1, 12), hours=random.randint(9, 16))
    amt = rand_amount(40000, 80000)
    add_txn("CASE-003", "CUST-014", dt, amt, "Wire Transfer In",
            "Online", "Global Trade Dynamics Inc.", "US",
            "Payment for logistics services", is_suspicious=1)
    out_dt = dt + timedelta(hours=random.randint(12, 36))
    add_txn("CASE-003", "CUST-014", out_dt, amt * 0.95, "Wire Transfer Out",
            "Online", random.choice(outbound_banks),
            random.choice(["Cayman Islands", "Switzerland"]),
            "Forwarded to offshore account", is_suspicious=1)

# CUST-015 Nadia Volkov: accountant, processes payments
for i in range(3):
    dt = base_date_3 + timedelta(days=random.randint(2, 14), hours=random.randint(9, 17))
    add_txn("CASE-003", "CUST-015", dt, rand_amount(5000, 15000), "ACH Transfer",
            "Online", "Global Trade Dynamics Inc.", "US",
            "Consulting fee payment", is_suspicious=0)

# CUST-016 Crescent Bay Ventures: shell company, source of funds
for i in range(3):
    dt = base_date_3 + timedelta(days=random.randint(0, 8), hours=random.randint(8, 14))
    add_txn("CASE-003", "CUST-016", dt, rand_amount(150000, 300000), "Wire Transfer Out",
            "Online", "Global Trade Dynamics Inc.", "US",
            "Investment capital transfer", is_suspicious=1)


# ---------------------------------------------------------------------------
# CASE-004: Suspicious International Transfers
# ---------------------------------------------------------------------------

base_date_4 = datetime(2026, 10, 10)
high_risk_countries = ["Iran", "Syria", "North Korea", "Myanmar", "Yemen"]
medium_risk_countries = ["Turkey", "UAE", "Pakistan", "Afghanistan"]

# CUST-017 Hassan Al-Farsi: international wires to high-risk jurisdictions
for i in range(11):
    dt = base_date_4 + timedelta(days=i * 2.5, hours=random.randint(8, 16))
    dest_country = random.choice(high_risk_countries + medium_risk_countries)
    amt = rand_amount(20000, 55000)
    add_txn("CASE-004", "CUST-017", dt, amt, "Wire Transfer Out",
            "Online", f"Beneficiary in {dest_country}", dest_country,
            f"International wire - invoice #{random.randint(1000,9999)}", is_suspicious=1)

# CUST-017 - also receives from trading company
for i in range(4):
    dt = base_date_4 + timedelta(days=random.randint(1, 25), hours=random.randint(9, 15))
    add_txn("CASE-004", "CUST-017", dt, rand_amount(10000, 30000), "Internal Transfer",
            "Online", "Farsi Trading Company", "US",
            "Transfer from business account", is_suspicious=1)

# Normal personal spending
for i in range(6):
    dt = base_date_4 + timedelta(days=random.randint(0, 28), hours=random.randint(8, 22))
    add_txn("CASE-004", "CUST-017", dt, rand_amount(30, 400), "Debit Card",
            "POS", random.choice(["Whole Foods", "Shell Gas", "AT&T", "Netflix"]), "US",
            "Personal expense", is_suspicious=0)

# CUST-018 Farsi Trading Company: receives and forwards
for i in range(6):
    dt = base_date_4 + timedelta(days=random.randint(0, 25), hours=random.randint(8, 16))
    amt = rand_amount(30000, 70000)
    add_txn("CASE-004", "CUST-018", dt, amt, "Wire Transfer In",
            "Online", random.choice(["Dubai Textile Imports", "Karachi Fabrics Ltd",
                                     "Istanbul Commerce Group"]),
            random.choice(["UAE", "Pakistan", "Turkey"]),
            "Inbound payment for goods", is_suspicious=1)
    out_dt = dt + timedelta(hours=random.randint(24, 72))
    add_txn("CASE-004", "CUST-018", out_dt, amt * 0.85, "Wire Transfer Out",
            "Online", f"Beneficiary in {random.choice(high_risk_countries)}",
            random.choice(high_risk_countries),
            "Payment to supplier - no matching purchase order", is_suspicious=1)

# CUST-019 Priya Sharma: legitimate customer, small international transfers
for i in range(3):
    dt = base_date_4 + timedelta(days=random.randint(5, 25), hours=random.randint(10, 18))
    add_txn("CASE-004", "CUST-019", dt, rand_amount(1000, 5000), "Wire Transfer Out",
            "Online", "Family member, India", "India",
            "Family remittance", is_suspicious=0)
for i in range(5):
    dt = base_date_4 + timedelta(days=random.randint(0, 28), hours=random.randint(8, 20))
    add_txn("CASE-004", "CUST-019", dt, rand_amount(50, 300), "Debit Card",
            "POS", random.choice(["Target", "Trader Joe's", "Zara"]), "US",
            "Normal purchase", is_suspicious=0)

# CUST-020 Viktor Lebedev (sanctions flag): receives from Farsi Trading
for i in range(4):
    dt = base_date_4 + timedelta(days=random.randint(3, 22), hours=random.randint(9, 16))
    add_txn("CASE-004", "CUST-020", dt, rand_amount(25000, 60000), "Wire Transfer In",
            "Online", "Farsi Trading Company", "US",
            "Commission payment", is_suspicious=1)
    out_dt = dt + timedelta(hours=random.randint(12, 48))
    add_txn("CASE-004", "CUST-020", out_dt, rand_amount(20000, 55000), "Wire Transfer Out",
            "Online", "Beneficiary in Russia", "Russia",
            "Transfer to Russian bank account", is_suspicious=1)

# CUST-021 Oceanic Exports: some legitimate, some suspicious
for i in range(4):
    dt = base_date_4 + timedelta(days=random.randint(0, 25), hours=random.randint(9, 17))
    add_txn("CASE-004", "CUST-021", dt, rand_amount(15000, 45000), "Wire Transfer Out",
            "Online", random.choice(["Seafood Supplier, Vietnam", "Fish Market, Thailand"]),
            random.choice(["Vietnam", "Thailand"]),
            "Legitimate trade payment", is_suspicious=0)

# CUST-022 Fatima Zahra: completely legitimate
for i in range(5):
    dt = base_date_4 + timedelta(days=random.randint(0, 28), hours=random.randint(8, 20))
    add_txn("CASE-004", "CUST-022", dt, rand_amount(30, 250), "Debit Card",
            "POS", random.choice(["Barnes & Noble", "Starbucks", "Amazon", "University Bookstore"]),
            "US", "Normal purchase", is_suspicious=0)
add_txn("CASE-004", "CUST-022", base_date_4 + timedelta(days=15), 3000, "Wire Transfer Out",
        "Online", "Family member, Morocco", "Morocco", "Family support", is_suspicious=0)


# ---------------------------------------------------------------------------
# CASE-005: Synthetic Identity Fraud
# ---------------------------------------------------------------------------

base_date_5 = datetime(2026, 2, 1)

# CUST-023 Jordan Calloway (synthetic identity): credit buildup then bust-out
# Phase 1: Small legitimate-looking transactions to build credit history
for month_offset in range(8):
    for i in range(3):
        dt = base_date_5 + timedelta(days=month_offset * 30 + random.randint(1, 25),
                                     hours=random.randint(8, 20))
        add_txn("CASE-005", "CUST-023", dt, rand_amount(50, 400), "Credit Card",
                "POS", random.choice(["Walmart", "Target", "Amazon", "Best Buy", "Home Depot"]),
                "US", "Regular purchase - building credit history", is_suspicious=0)
    # Monthly payment - builds good payment history
    dt = base_date_5 + timedelta(days=month_offset * 30 + 28, hours=10)
    add_txn("CASE-005", "CUST-023", dt, rand_amount(200, 800), "ACH Transfer",
            "Online", "Credit Card Payment", "US",
            "On-time credit card payment", is_suspicious=0)

# Phase 2: Bust-out - max out credit lines
bust_date = datetime(2026, 10, 15)
for i in range(10):
    dt = bust_date + timedelta(days=i, hours=random.randint(8, 22))
    add_txn("CASE-005", "CUST-023", dt, rand_amount(2000, 8000), "Credit Card",
            random.choice(["POS", "Online"]),
            random.choice(["Electronics Store", "Gift Card Kiosk", "Jewelry Store",
                          "Luxury Goods Online", "Crypto Exchange"]), "US",
            "High-value purchase - bust-out phase", is_suspicious=1)

# Cash advances
for i in range(4):
    dt = bust_date + timedelta(days=random.randint(5, 12), hours=random.randint(10, 20))
    add_txn("CASE-005", "CUST-023", dt, rand_amount(3000, 5000), "Cash Advance",
            "ATM", "Self", "US", "Cash advance at max limit", is_suspicious=1)

# CUST-024 Taylor Calloway (linked synthetic identity)
for i in range(5):
    dt = datetime(2026, 4, 1) + timedelta(days=random.randint(0, 180), hours=random.randint(8, 20))
    add_txn("CASE-005", "CUST-024", dt, rand_amount(100, 500), "Credit Card",
            "POS", random.choice(["Amazon", "Costco", "Nike"]), "US",
            "Normal purchase - building history", is_suspicious=0)
# Bust-out
for i in range(6):
    dt = bust_date + timedelta(days=random.randint(2, 14), hours=random.randint(8, 22))
    add_txn("CASE-005", "CUST-024", dt, rand_amount(3000, 7000), "Credit Card",
            "Online", random.choice(["Gift Cards", "Electronics", "Crypto Exchange"]), "US",
            "Bust-out spending", is_suspicious=1)

# CUST-025 Calloway Digital Services: receives funds, pays out
for i in range(4):
    dt = bust_date + timedelta(days=random.randint(0, 10), hours=random.randint(9, 17))
    add_txn("CASE-005", "CUST-025", dt, rand_amount(5000, 15000), "ACH Transfer",
            "Online", "Jordan M. Calloway", "US",
            "Personal to business transfer", is_suspicious=1)
for i in range(3):
    dt = bust_date + timedelta(days=random.randint(3, 14), hours=random.randint(9, 17))
    add_txn("CASE-005", "CUST-025", dt, rand_amount(4000, 12000), "Wire Transfer Out",
            "Online", random.choice(["Unknown Vendor LLC", "Quick Cash Services"]), "US",
            "Business payment to unknown entity", is_suspicious=1)

# CUST-026 Morgan Davis (linked synthetic identity)
for i in range(4):
    dt = datetime(2026, 6, 1) + timedelta(days=random.randint(0, 120), hours=random.randint(8, 20))
    add_txn("CASE-005", "CUST-026", dt, rand_amount(80, 350), "Debit Card",
            "POS", random.choice(["Gas Station", "McDonald's", "Dollar General"]), "US",
            "Small purchase", is_suspicious=0)
for i in range(3):
    dt = bust_date + timedelta(days=random.randint(5, 15), hours=random.randint(8, 20))
    add_txn("CASE-005", "CUST-026", dt, rand_amount(2000, 5000), "Credit Card",
            "Online", "Gift Cards", "US", "Bust-out purchase", is_suspicious=1)

# CUST-027 Apex Credit Solutions: authorized user piggybacking facilitator
for i in range(3):
    dt = datetime(2026, 1, 15) + timedelta(days=random.randint(0, 60), hours=random.randint(9, 17))
    add_txn("CASE-005", "CUST-027", dt, rand_amount(500, 2000), "ACH Transfer",
            "Online", "Jordan M. Calloway", "US",
            "Credit repair service fee", is_suspicious=1)

# CUST-028 Robin Prescott (victim of AU piggybacking - legitimate customer)
for i in range(8):
    dt = base_date_5 + timedelta(days=random.randint(0, 240), hours=random.randint(8, 20))
    add_txn("CASE-005", "CUST-028", dt, rand_amount(30, 300), "Debit Card",
            "POS", random.choice(["Publix", "Walgreens", "Target", "Costco"]), "US",
            "Normal purchase", is_suspicious=0)


# ---------------------------------------------------------------------------
# ADDITIONAL BACKGROUND TRANSACTIONS to exceed 300 total
# ---------------------------------------------------------------------------

# More legitimate activity for CUST-004 Patricia Gonzalez (CASE-001 background)
for i in range(6):
    dt = base_date + timedelta(days=random.randint(0, 28), hours=random.randint(8, 20))
    add_txn("CASE-001", "CUST-004", dt, rand_amount(25, 250), "Debit Card",
            "POS", random.choice(["Publix", "Walgreens", "Dollar Tree", "Shell Gas"]),
            "US", "Normal purchase", is_suspicious=0)

# More normal activity for CUST-010 Elena Voss (CASE-002)
for i in range(5):
    dt = base_date_2 + timedelta(days=random.randint(0, 20), hours=random.randint(8, 20))
    add_txn("CASE-002", "CUST-010", dt, rand_amount(20, 180), "Debit Card",
            "POS", random.choice(["Subway", "Dollar General", "CVS"]),
            "US", "Normal expense", is_suspicious=0)

# More transactions for CUST-015 Nadia Volkov (CASE-003)
for i in range(5):
    dt = base_date_3 + timedelta(days=random.randint(0, 20), hours=random.randint(8, 20))
    add_txn("CASE-003", "CUST-015", dt, rand_amount(40, 350), "Debit Card",
            "POS", random.choice(["Trader Joe's", "Starbucks", "Amazon", "Target"]),
            "US", "Personal spending", is_suspicious=0)

# More transactions for CUST-021 Oceanic Exports (CASE-004)
for i in range(4):
    dt = base_date_4 + timedelta(days=random.randint(0, 28), hours=random.randint(9, 17))
    add_txn("CASE-004", "CUST-021", dt, rand_amount(1000, 8000), "ACH Transfer",
            "Online", random.choice(["Port Authority Fees", "Customs Broker Inc",
                                     "Cold Storage LLC"]),
            "US", "Normal business expense", is_suspicious=0)

# CUST-029 and CUST-030: background customers with normal activity
for i in range(6):
    dt = base_date + timedelta(days=random.randint(0, 30), hours=random.randint(8, 20))
    add_txn("CASE-001", "CUST-029", dt, rand_amount(30, 300), "Debit Card",
            "POS", random.choice(["Kroger", "BP Gas", "Netflix", "Gym Membership"]),
            "US", "Normal household expense", is_suspicious=0)

for i in range(6):
    dt = base_date_4 + timedelta(days=random.randint(0, 28), hours=random.randint(8, 20))
    add_txn("CASE-004", "CUST-030", dt, rand_amount(25, 250), "Debit Card",
            "POS", random.choice(["Walgreens", "Chick-fil-A", "Amazon", "Spotify"]),
            "US", "Normal purchase", is_suspicious=0)

# Additional background population (CUST-031 to CUST-050): routine, non-alerted
# activity that gives the analyst realistic negative examples in every case.
extra_background_activity = [
    ("CASE-001", "CUST-031", base_date, 5, "Debit Card", "POS",
     ["Publix", "CVS", "AARP", "Local Library"], 20, 180),
    ("CASE-001", "CUST-032", base_date, 5, "ACH Transfer", "Online",
     ["Regional Wholesaler", "Utility Payment", "Payroll Services"], 800, 4500),
    ("CASE-001", "CUST-033", base_date, 4, "Debit Card", "POS",
     ["Home Depot", "Shell Gas", "Lowe's"], 40, 320),
    ("CASE-001", "CUST-034", base_date, 5, "ACH Transfer", "Online",
     ["Fuel Supplier", "Equipment Rental", "Payroll Services"], 1000, 6000),
    ("CASE-002", "CUST-035", base_date_2, 5, "Debit Card", "POS",
     ["CVS", "Publix", "Dollar General"], 25, 190),
    ("CASE-002", "CUST-036", base_date_2, 5, "ACH Transfer", "Online",
     ["Fuel Card Provider", "Vehicle Maintenance", "Payroll Services"], 700, 4000),
    ("CASE-002", "CUST-037", base_date_2, 4, "Debit Card", "POS",
     ["Shell Gas", "Subway", "ATM Fee Reimbursement"], 20, 150),
    ("CASE-002", "CUST-038", base_date_2, 5, "ACH Transfer", "Online",
     ["Software Subscription", "Office Supply Co", "Utilities"], 300, 2200),
    ("CASE-003", "CUST-039", base_date_3, 5, "ACH Transfer", "Online",
     ["Terminal Handling Fees", "Trucking Partners", "Payroll Services"], 2000, 12000),
    ("CASE-003", "CUST-040", base_date_3, 4, "Debit Card", "POS",
     ["Delta Air Lines", "Marriott", "Office Depot"], 150, 1400),
    ("CASE-003", "CUST-041", base_date_3, 5, "ACH Transfer", "Online",
     ["Raw Material Supplier", "Utilities", "Equipment Vendor"], 5000, 25000),
    ("CASE-003", "CUST-042", base_date_3, 4, "Debit Card", "POS",
     ["Starbucks", "Uber", "Target"], 30, 260),
    ("CASE-004", "CUST-043", base_date_4, 5, "Debit Card", "POS",
     ["Best Buy", "Whole Foods", "Netflix"], 40, 350),
    ("CASE-004", "CUST-044", base_date_4, 5, "ACH Transfer", "Online",
     ["Cotton Supplier", "Dye Works Inc", "Payroll Services"], 2000, 14000),
    ("CASE-004", "CUST-045", base_date_4, 4, "Debit Card", "POS",
     ["Sysco Foods", "Shell Gas", "Restaurant Supply"], 60, 600),
    ("CASE-004", "CUST-046", base_date_4, 5, "ACH Transfer", "Online",
     ["Design Software", "Blueprint Services", "Utilities"], 400, 3200),
    ("CASE-005", "CUST-047", base_date_5, 5, "Debit Card", "POS",
     ["Adobe", "Staples", "Coffee Shop"], 25, 280),
    ("CASE-005", "CUST-048", base_date_5, 5, "ACH Transfer", "Online",
     ["Printer Supply Co", "Office Furniture", "Utilities"], 600, 4800),
    ("CASE-005", "CUST-049", base_date_5, 4, "Debit Card", "POS",
     ["Walgreens", "Publix", "Gas Station"], 20, 200),
    ("CASE-005", "CUST-050", base_date_5, 5, "Debit Card", "POS",
     ["Walmart", "Dollar General", "Shell Gas"], 30, 240),
]

for case_id, cust_id, start, count, txn_type, channel, merchants, low, high in extra_background_activity:
    for _ in range(count):
        dt = start + timedelta(days=random.randint(0, 28), hours=random.randint(8, 20))
        add_txn(case_id, cust_id, dt, rand_amount(low, high), txn_type, channel,
                random.choice(merchants), "US",
                "Routine customer activity - no alert", is_suspicious=0)


# ============================================================================
# ALERT NARRATIVE TOTALS - derived from generated transactions
# ============================================================================

def finalize_alerts():
    """Fill alert narrative totals from the transactions actually generated."""
    totals = {
        "structuring_total": sum(
            t["amount"] for t in transactions
            if t["case_id"] == "CASE-001" and t["customer_id"] == "CUST-001"
            and t["transaction_type"] == "Cash Deposit"
        ),
        "mule_in_total": sum(
            t["amount"] for t in transactions
            if t["case_id"] == "CASE-002" and t["customer_id"] == "CUST-006"
            and t["transaction_type"] == "Wire Transfer In"
        ),
        "rapid_in_total": sum(
            t["amount"] for t in transactions
            if t["case_id"] == "CASE-003" and t["customer_id"] == "CUST-012"
            and t["transaction_type"] == "Wire Transfer In"
        ),
        "intl_out_total": sum(
            t["amount"] for t in transactions
            if t["case_id"] == "CASE-004" and t["customer_id"] == "CUST-017"
            and t["transaction_type"] == "Wire Transfer Out"
        ),
    }
    for alert in alerts:
        alert["trigger_reason"] = alert["trigger_reason"].format(**totals)


# ============================================================================
# WRITE CSV FILES
# ============================================================================

def write_alerts():
    path = os.path.join(OUTPUT_DIR, "alerts.csv")
    fieldnames = [
        "alert_id", "case_id", "alert_type", "severity", "trigger_reason",
        "source_system", "alert_timestamp", "customer_ids",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for a in alerts:
            row = dict(a)
            row["customer_ids"] = ";".join(row["customer_ids"])
            writer.writerow(row)
    print(f"[OK] alerts.csv - {len(alerts)} alerts written to {path}")


def write_customers():
    path = os.path.join(OUTPUT_DIR, "customers.csv")
    fieldnames = [
        "customer_id", "name", "risk_rating", "account_open_date", "country",
        "customer_type", "pep_status", "sanctions_flag", "occupation",
        "annual_income", "account_number", "branch", "cases",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for c in customers:
            row = dict(c)
            row["cases"] = ";".join(row["cases"])
            writer.writerow(row)
    print(f"[OK] customers.csv - {len(customers)} customers written to {path}")


def write_transactions():
    path = os.path.join(OUTPUT_DIR, "transactions.csv")
    fieldnames = [
        "transaction_id", "case_id", "customer_id", "transaction_date",
        "amount", "currency", "transaction_type", "channel",
        "counterparty", "counterparty_country", "description", "is_suspicious",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for t in transactions:
            writer.writerow(t)
    print(f"[OK] transactions.csv - {len(transactions)} transactions written to {path}")


if __name__ == "__main__":
    finalize_alerts()
    write_alerts()
    write_customers()
    write_transactions()
    print(f"\nSummary:")
    print(f"  Alerts:       {len(alerts)}")
    print(f"  Customers:    {len(customers)}")
    print(f"  Transactions: {len(transactions)}")

    # Breakdown by case
    for case_id in ["CASE-001", "CASE-002", "CASE-003", "CASE-004", "CASE-005"]:
        case_txns = [t for t in transactions if t["case_id"] == case_id]
        suspicious = sum(1 for t in case_txns if t["is_suspicious"] == 1)
        total_amt = sum(t["amount"] for t in case_txns)
        print(f"  {case_id}: {len(case_txns)} txns ({suspicious} suspicious), total ${total_amt:,.2f}")
