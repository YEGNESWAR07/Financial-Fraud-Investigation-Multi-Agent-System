"""
Generate the three approved RAG knowledge PDFs for the prototype.

All content is original educational material inspired by public AML concepts.
No proprietary text is copied. The documents are written to be chunk-friendly:
one topic per page, clear headings, short paragraphs, and explicit takeaways.

Usage:
    python knowledge_pack/generate_knowledge_pack.py
"""

import json
import os

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
PAGE_W, PAGE_H = letter
MARGIN = 54
BOTTOM_LIMIT = 62
BODY_WIDTH = PAGE_W - 2 * MARGIN


# ---------------------------------------------------------------------------
# Document 1: AML Red Flags
# ---------------------------------------------------------------------------

AML_RED_FLAGS = [
    (
        "AML Red Flags and Suspicious Activity Indicators",
        "Educational knowledge pack - Volume 1 of 3",
        [
            "P: This pack summarizes commonly taught anti-money-laundering red flags in original language for prototype training. It supports an evidence-grounded investigation workflow; it is not legal advice and it does not replace internal policy.",
            "H: How to use this document",
            "B: Treat each red flag as an observation that requires context, never as a conclusion about a person.",
            "B: Pair every indicator with transaction evidence: date, amount, channel, counterparty, and source document.",
            "B: Record what is missing. Absence of evidence must be written as Not Evidenced or Insufficient Evidence.",
            "K: A red flag starts an inquiry. It does not prove fraud and it does not authorize a disposition.",
            "P: All examples in this pack are synthetic. Names, accounts, and transactions are fictional and exist only to exercise the RAG and LangGraph pipeline.",
        ],
    ),
    (
        "Foundations of Suspicious Activity",
        "What analysts are expected to observe",
        [
            "P: Suspicious activity review compares observed behavior against a customer's profile, product expectations, and relevant policy guidance. The analyst separates facts from interpretation and documents the reasoning path.",
            "H: Three layers of observation",
            "B: Transaction facts: what happened, when, for how much, through which channel, and with whom.",
            "B: Customer context: account age, stated occupation, income, business type, and prior behavior.",
            "B: Pattern interpretation: how facts combine across time and entities to suggest a typology.",
            "H: Common reasoning errors",
            "B: Assuming intent from amount alone.",
            "B: Ignoring legitimate explanations such as seasonal business cash flow.",
            "B: Treating a policy threshold as a rule of guilt rather than a monitoring trigger.",
            "K: Write observations first, interpretations second, and conclusions only after human review.",
        ],
    ),
    (
        "Structuring and Smurfing Fundamentals",
        "Placement behavior designed to avoid reporting thresholds",
        [
            "P: Structuring describes splitting a larger amount of value into smaller transactions to avoid reporting or detection thresholds. Smurfing describes the operational version of that behavior, often using many accounts, branches, or intermediaries.",
            "H: Typical mechanics",
            "B: Repeated deposits just below a reporting threshold.",
            "B: Deposits spread across branches, ATMs, or related accounts.",
            "B: Short time window with unusually regular amounts.",
            "H: Why context matters",
            "P: A cash-intensive business may legitimately deposit similar amounts. The distinguishing question is whether the pattern fits the customer's stated activity and whether the source of funds is documented.",
            "K: Threshold proximity is a trigger for review, not proof of structuring.",
        ],
    ),
    (
        "Structuring Red Flags in Deposit Behavior",
        "Indicators visible in transaction records",
        [
            "P: Deposit-side red flags are usually detected by grouping cash deposits by customer, account, branch, and day. Analysts should compare the distribution of amounts against the customer's history.",
            "H: Indicators",
            "B: Multiple cash deposits clustered just under a reporting threshold.",
            "B: Amounts repeated with unnatural regularity, for example the same value across several days.",
            "B: Deposits made at several branches by the same customer or related customers.",
            "B: A sudden change from small routine deposits to near-threshold deposits.",
            "B: Immediate onward transfer of deposited funds to an unrelated account.",
            "H: Supporting evidence to collect",
            "P: Deposit timestamps, channel or branch identifiers, teller notes if available, related-account links, and subsequent outbound transfers.",
            "K: Report what the records show; avoid stating that the customer intended to evade a rule unless an analyst makes that determination.",
        ],
    ),
    (
        "Smurfing Across Accounts and Branches",
        "Coordinated small-value activity",
        [
            "P: Smurfing networks distribute small transactions across several people or accounts to make each piece look ordinary. The aggregate pattern is more informative than any single transaction.",
            "H: Network indicators",
            "B: Several recently opened accounts receiving similar inbound amounts.",
            "B: Shared addresses, phone numbers, devices, or counterparties across accounts.",
            "B: Deposits made in a relay pattern from one account to another before consolidation.",
            "B: Similar transaction timing across otherwise unrelated customers.",
            "H: Analyst approach",
            "P: Build a timeline, group by common attributes, then test whether each relationship has an innocuous explanation. Record the evidence for each link.",
            "K: Aggregate behavior can be suspicious even when every individual transaction looks routine.",
        ],
    ),
    (
        "Layering Fundamentals",
        "Separating funds from their origin",
        [
            "P: Layering describes a set of transfers designed to obscure the audit trail. Funds move through several accounts, entities, or jurisdictions so that the original source becomes difficult to reconstruct.",
            "H: Common layering features",
            "B: Pass-through accounts with little or no balance retained.",
            "B: Transfers between entities with vague commercial descriptions.",
            "B: Circular flows that return value to an earlier participant.",
            "B: Use of offshore intermediaries without clear trade documentation.",
            "H: Why documentation is central",
            "P: Invoices, contracts, and shipping records help test whether transfers have a business purpose. Missing documentation is an evidence gap that must be recorded.",
            "K: Layering is assessed through flow structure and supporting documents, not through amount alone.",
        ],
    ),
    (
        "Layering Red Flags in Wire Transfers",
        "Flow-based indicators",
        [
            "P: Wire data is particularly useful for layering review because it carries directionality, counterparty names, and destination geography. Analysts should follow the funds across hops rather than reviewing transfers in isolation.",
            "H: Indicators",
            "B: Inbound wires quickly followed by outbound wires of similar value.",
            "B: Only a small margin retained in the intermediary account.",
            "B: Correspondent banks in jurisdictions unrelated to the stated business.",
            "B: Repeated reference text such as invoice or services without supporting detail.",
            "H: Evidence checklist",
            "P: Capture inbound and outbound timestamps, amounts, counterparties, countries, retained balance, and any available invoice references.",
            "K: A pass-through pattern becomes stronger evidence when documentation is absent or inconsistent.",
        ],
    ),
    (
        "Money Mule Fundamentals",
        "Accounts used to move funds for others",
        [
            "P: A money mule is a person who allows their account to receive and forward funds on behalf of another party. Some mules are willing participants; others may be deceived. This distinction is important and requires careful evidence.",
            "H: Typical lifecycle",
            "B: A new or dormant account begins receiving inbound transfers from unrelated senders.",
            "B: Funds are forwarded quickly, often to overseas beneficiaries.",
            "B: The account holder keeps a small commission or makes small cash withdrawals.",
            "H: Relationship to account takeover",
            "P: Similar transaction patterns can appear after account compromise. Device, login, and contact-detail changes help differentiate, but they must be evidenced rather than assumed.",
            "K: Describe the behavior as mule-like activity until an analyst decides how to characterize it.",
        ],
    ),
    (
        "Money Mule Red Flags",
        "Behavioral and account indicators",
        [
            "P: Mule detection combines velocity, counterparty diversity, and customer profile. Recently opened accounts with little historical activity are common in training scenarios.",
            "H: Indicators",
            "B: Account opened shortly before the first large inbound transfer.",
            "B: Multiple unrelated senders within a short period.",
            "B: Outbound transfers within one to two days of receipt.",
            "B: Stated income or occupation inconsistent with observed turnover.",
            "B: Small withdrawals that resemble commissions.",
            "H: Handling uncertainty",
            "P: If device or intent evidence is unavailable, write Insufficient Evidence for any claim about coordination or knowledge.",
            "K: Rapid receive-and-forward is an indicator; participant intent is a separate question.",
        ],
    ),
    (
        "Suspicious Wire Transfer Indicators",
        "Content, routing, and geography",
        [
            "P: Wire review looks at who is sending or receiving value, where the funds travel, and what the payment claims to represent. No single field is decisive.",
            "H: Content indicators",
            "B: Vague or generic payment descriptions.",
            "B: Invoice numbers without matching records.",
            "B: Payment references that repeat across unrelated beneficiaries.",
            "H: Routing indicators",
            "B: Intermediary banks unrelated to the customer's business region.",
            "B: Split payments to several beneficiaries in the same jurisdiction.",
            "B: Last-minute changes to beneficiary details.",
            "H: Analyst note",
            "P: Route information should be cited to the transaction record. Policy expectations should be cited to the retrieved knowledge document.",
            "K: Separate the transaction fact from the policy expectation in every finding.",
        ],
    ),
    (
        "Rapid Movement of Funds and Velocity",
        "Time-based indicators",
        [
            "P: Velocity measures how quickly value enters and leaves an account. Fast turnover is normal in some businesses, so it must be compared with the customer profile and product type.",
            "H: Useful measures",
            "B: Time between inbound receipt and first outbound transfer.",
            "B: Percentage of inbound value forwarded within a defined window.",
            "B: Number of hops before funds settle.",
            "B: Average balance retained after activity.",
            "H: Red-flag combination",
            "P: Rapid turnover becomes more significant when combined with unrelated counterparties, vague descriptions, high-risk destinations, or missing trade documents.",
            "K: Velocity is strongest when paired with weak commercial explanation.",
        ],
    ),
    (
        "Customer Risk Indicators",
        "Profile-based context",
        [
            "P: Customer risk indicators help interpret transaction behavior. They include account age, occupation, income, customer type, and flags such as politically exposed person status or sanctions advisories.",
            "H: Profile indicators",
            "B: Recently opened account with high transaction turnover.",
            "B: Stated income inconsistent with observed balances or transfers.",
            "B: Business type inconsistent with counterparty industries.",
            "B: Sanctions or PEP flags recorded in the profile.",
            "H: Limitations",
            "P: A risk flag is not a finding by itself. Profile data may be stale, incomplete, or incorrectly entered.",
            "K: Use customer profile to frame questions, not to replace transaction evidence.",
        ],
    ),
    (
        "High-Risk Jurisdictions and Geographic Risk",
        "Location as context, not conclusion",
        [
            "P: Geographic risk considers where customers, counterparties, and intermediary banks are located. Some jurisdictions present higher risk because of weaker controls, conflict, or sanctions exposure.",
            "H: Indicators",
            "B: Transfers to jurisdictions unrelated to the stated purpose.",
            "B: Routing through several countries without commercial reason.",
            "B: Counterparty country differs from the beneficiary bank country without explanation.",
            "H: Evidence discipline",
            "P: Name the country exactly as recorded in the data. If the policy source does not classify a country, say Insufficient Evidence rather than inventing a classification.",
            "K: Geography adds weight only when supported by policy evidence and transaction facts.",
        ],
    ),
    (
        "Transaction Monitoring Rules: Thresholds",
        "How triggers are produced",
        [
            "P: Monitoring rules generate alerts when activity matches configured conditions. Thresholds may be fixed amounts, counts, velocities, or deviations from a customer baseline.",
            "H: Common rule forms",
            "B: Amount near a reporting threshold.",
            "B: More than a set number of transactions in a time window.",
            "B: Rapid in-and-out movement within a defined period.",
            "B: Transfer to a jurisdiction on an internal watch list.",
            "H: Important distinction",
            "P: A trigger explains why a case was opened. It is not evidence that the rule's underlying concern occurred.",
            "K: Cite the alert as the reason for review; cite transaction records as evidence of behavior.",
        ],
    ),
    (
        "Transaction Monitoring Rules: Scenarios and Tuning",
        "Reducing noise while preserving coverage",
        [
            "P: Scenario design combines thresholds with customer context. Tuning adjusts rules to reduce false positives without suppressing genuine risk indicators.",
            "H: Design considerations",
            "B: Product norms: some products naturally have high velocity.",
            "B: Customer segment: cash-intensive businesses differ from salaried individuals.",
            "B: Time window: short windows catch rapid movement; long windows catch gradual patterns.",
            "H: Review discipline",
            "P: Analysts should ask whether an alert adds information beyond what is already known about the customer.",
            "K: A well-tuned rule improves relevance; it does not remove the need for evidence review.",
        ],
    ),
    (
        "False Positives and Negative Examples",
        "Why ordinary activity can look unusual",
        [
            "P: False positives arise when a rule flags activity that has a legitimate explanation. Negative examples are valuable because they train analysts to avoid unsupported conclusions.",
            "H: Common explanations",
            "B: Seasonal business deposits near a threshold.",
            "B: Family remittances with regular amounts.",
            "B: Settlement of legitimate invoices through an intermediary.",
            "B: One-off high-value purchase consistent with documented income.",
            "H: Documentation practice",
            "P: Record the explanation, the evidence supporting it, and any residual uncertainty. Do not simply mark the alert as cleared without a reason.",
            "K: A negative example still belongs in the evidence trail.",
        ],
    ),
    (
        "Documentation and Escalation",
        "Writing reviewable findings",
        [
            "P: Investigation notes must allow another analyst to reconstruct the reasoning. Each finding should include a statement, the evidence used, the source and page of any policy reference, and the validation status.",
            "H: Minimum finding structure",
            "B: Finding type: fact, indicator, or hypothesis.",
            "B: Statement written in neutral language.",
            "B: Evidence references with transaction or policy citations.",
            "B: Verification status: verified, not evidenced, or insufficient evidence.",
            "H: Escalation triggers",
            "P: Escalate when the pattern crosses multiple entities, when a policy exception may apply, or when evidence is contradictory.",
            "K: If a claim cannot be cited, it does not belong in the finding.",
        ],
    ),
    (
        "Quick Reference Checklist",
        "Knowledge check and consolidation",
        [
            "H: Review checklist",
            "B: Have I grouped transactions by customer, time, amount, channel, and counterparty?",
            "B: Have I separated observed facts from interpretations?",
            "B: Does each interpretation cite transaction or policy evidence?",
            "B: Have I recorded missing or contradictory evidence explicitly?",
            "B: Have I avoided any conclusion about a person before analyst review?",
            "H: Knowledge check",
            "P: A customer makes twelve cash deposits of approximately nine thousand dollars over three weeks across four branches, then transfers the balance to an overseas beneficiary. Identify two facts, two indicators, and one item of missing evidence.",
            "K: Facts come from records; indicators interpret patterns; missing evidence is recorded rather than guessed.",
        ],
    ),
]


# ---------------------------------------------------------------------------
# Document 2: Investigation Procedures
# ---------------------------------------------------------------------------

INVESTIGATION_PROCEDURES = [
    (
        "Financial Fraud Investigation Procedures",
        "Educational knowledge pack - Volume 2 of 3",
        [
            "P: This pack describes a disciplined investigation procedure for a synthetic alert. It emphasizes evidence control, separation of facts and interpretations, and a mandatory human decision gate.",
            "H: Procedure principles",
            "B: Every node records what it received, what it produced, and where it routed the case.",
            "B: Material statements must be traceable to a transaction record or an approved policy chunk.",
            "B: No automated node finalizes a disposition.",
            "K: Procedure exists to make the investigation repeatable, reviewable, and safe.",
            "P: Examples are fictional and are provided only to demonstrate the workflow.",
        ],
    ),
    (
        "Investigation Lifecycle Overview",
        "The mandatory node sequence",
        [
            "P: The workflow begins with alert intake and ends with a narrative report. Between those points, the case passes through entity resolution, policy retrieval, transaction analysis, pattern analysis, verification, evidence summary, analyst review, and narrative generation.",
            "H: Mandatory sequence",
            "B: Alert Intake - validate and initialize state.",
            "B: Entity Resolution - identify customers, accounts, and relationships.",
            "B: Policy Retrieval - retrieve approved knowledge with citations.",
            "B: Transaction Analysis - describe observed transaction behavior.",
            "B: Pattern Analysis - frame indicators and hypotheses.",
            "B: Verifier - validate every finding against evidence.",
            "B: Evidence Summary - consolidate verified material.",
            "B: Analyst Review - record the human decision.",
            "B: Narrative - generate the final cited report.",
            "K: No route may bypass the Verifier, Evidence Summary, or Analyst Review nodes.",
        ],
    ),
    (
        "Alert Intake Procedure",
        "Starting the case safely",
        [
            "P: Alert intake accepts a supplied alert with its customer and transaction data. The node validates structure, required fields, and data types before initializing shared state.",
            "H: Intake checks",
            "B: Alert identifier, case identifier, alert type, and timestamp are present.",
            "B: Referenced customers and transactions exist in the supplied data.",
            "B: Dates and amounts are parseable and amounts are positive.",
            "B: Unsupported input routes to a controlled error path.",
            "H: State initialization",
            "P: Record the case input, raw alert, workflow status, and an audit entry for the node.",
            "K: Invalid input stops the workflow; it must not be partially analyzed.",
        ],
    ),
    (
        "Input Validation and Data Integrity",
        "Checks before analysis",
        [
            "P: Validation protects downstream nodes from malformed or inconsistent data. It is different from verification: validation checks structure, while verification checks evidentiary support.",
            "H: Validation checks",
            "B: Unique identifiers for alerts, customers, and transactions.",
            "B: Valid date formats and chronological plausibility.",
            "B: Consistent case links between customers and transactions.",
            "B: Valid flag values, for example zero or one for suspicious markers.",
            "H: Failure handling",
            "P: Structural failures go to the controlled error path. Missing optional context is recorded as an evidence gap rather than treated as a structural failure.",
            "K: Validate structure first, then assess evidence.",
        ],
    ),
    (
        "Entity Resolution: Primary Parties",
        "Identifying who is involved",
        [
            "P: Entity resolution identifies the primary customer, related customers, and account references in the alert. It uses supplied data rather than external assumptions.",
            "H: Resolution steps",
            "B: Match alert customer identifiers to customer records.",
            "B: Record account numbers and customer types from the profile.",
            "B: Note risk flags, account open dates, and stated occupations.",
            "B: Preserve source identifiers in state for traceability.",
            "H: Output standard",
            "P: The resolved entity list is a factual inventory. Do not characterize any party as suspicious at this stage.",
            "K: Resolve identities before interpreting behavior.",
        ],
    ),
    (
        "Entity Resolution: Relationships",
        "Linking parties without overclaiming",
        [
            "P: Relationship mapping connects parties through shared accounts, transfers, names, addresses, or counterparties. Each link must be supported by a data field.",
            "H: Link types",
            "B: Direct transfers between two customer accounts.",
            "B: Shared counterparty names across transactions.",
            "B: Family or business association if explicitly recorded.",
            "B: Common branch or account-opening window as weak context only.",
            "H: Caution",
            "P: A shared surname or branch does not establish a relationship by itself. Mark such links as insufficient evidence if no stronger field supports them.",
            "K: Record link strength and the exact field that supports each link.",
        ],
    ),
    (
        "Policy Retrieval Discipline",
        "Using approved knowledge only",
        [
            "P: Policy retrieval queries the vector store for the top three relevant chunks per task. Each result carries source document, page number, and similarity score.",
            "H: Query design",
            "B: Ask one focused question at a time, such as which red flags apply to near-threshold deposits.",
            "B: Include typology terms from the case only when they are supported by observations.",
            "B: Avoid leading questions that request a conclusion.",
            "H: Retrieval handling",
            "P: If no relevant chunks are returned, route to manual review with a partial result. Never invent policy text.",
            "K: Retrieved policy is evidence about expectations; it is not evidence about the customer.",
        ],
    ),
    (
        "Evidence Handling and Chain of Custody",
        "Keeping evidence usable",
        [
            "P: Evidence handling records where each item came from and how it was used. In this prototype, evidence includes transaction rows and retrieved policy chunks.",
            "H: Required metadata",
            "B: Source document or dataset name.",
            "B: Page number for PDF chunks, or row identifier for data records.",
            "B: Retrieval score and query text for vector results.",
            "B: Timestamp and node that captured the evidence.",
            "H: Storage rule",
            "P: Persist retrieved evidence before generating findings that cite it. This prevents citations to unknown material.",
            "K: If evidence cannot be identified, it cannot be cited.",
        ],
    ),
    (
        "Transaction Analysis Preparation",
        "Building a reviewable transaction view",
        [
            "P: Transaction analysis begins by assembling a chronological view of the supplied activity. The view should be limited to the case under review unless cross-case links are explicitly evidenced.",
            "H: Preparation steps",
            "B: Sort by transaction date and time.",
            "B: Group by customer and account where identifiers allow.",
            "B: Tag direction as inbound, outbound, cash, or internal based on transaction type.",
            "B: Retain original descriptions rather than rewriting them.",
            "H: Scope control",
            "P: Do not import outside data or infer unstated accounts.",
            "K: A clean transaction view makes later findings easier to verify.",
        ],
    ),
    (
        "Transaction Analysis: Amounts and Frequency",
        "Describing numerical behavior",
        [
            "P: Analysts calculate counts, totals, averages, and timing gaps. These calculations are facts when derived directly from transaction data.",
            "H: Useful calculations",
            "B: Number of deposits near a reporting threshold.",
            "B: Total inbound and outbound value per customer.",
            "B: Median time between receipt and onward transfer.",
            "B: Percentage of value retained in the account.",
            "H: Writing rule",
            "P: State the calculation and the underlying rows. Avoid words like deliberate or evasive in a fact statement.",
            "K: Numbers are facts; explanations are interpretations that need evidence.",
        ],
    ),
    (
        "Transaction Analysis: Counterparties and Geography",
        "Following the other side of the transfer",
        [
            "P: Counterparty analysis examines who receives or sends value and where they are recorded. Repetition, diversity, and geographic plausibility are central.",
            "H: Review points",
            "B: Repeated counterparties across a short period.",
            "B: Many unrelated senders into one account.",
            "B: Beneficiary country differing from the stated business region.",
            "B: Vague names such as unknown vendor or generic service provider.",
            "H: Evidence boundary",
            "P: If counterparty identity is not recorded beyond a free-text name, state that limitation.",
            "K: A counterparty name in a transaction is evidence of the recorded value, not of the counterparty's true identity.",
        ],
    ),
    (
        "Pattern Analysis Methodology",
        "From observations to indicators",
        [
            "P: Pattern analysis combines facts across transactions and customer history. Its output is an indicator or hypothesis, never a fraud conclusion.",
            "H: Method",
            "B: Group related facts into a timeline.",
            "B: Map the timeline to a typology described in retrieved policy.",
            "B: Write an indicator statement with citations.",
            "B: Note alternative explanations and evidence gaps.",
            "H: Language standard",
            "P: Use wording such as consistent with, may indicate, or requires confirmation. Avoid is guilty or is laundering.",
            "K: Pattern analysis proposes; verification disposes.",
        ],
    ),
    (
        "Pattern Analysis: Typology Mapping",
        "Matching behavior to known scenarios",
        [
            "P: Typology mapping links observed patterns to documented scenario descriptions. A match is acceptable only when the retrieved policy chunk describes the observed features.",
            "H: Mapping checks",
            "B: Does the policy describe the same transaction behavior?",
            "B: Are the key features present in the case data?",
            "B: Is any essential feature missing or contradicted?",
            "H: Handling partial matches",
            "P: Record a partial match as an indicator with Insufficient Evidence for the missing element.",
            "K: A partial typology match is not a complete typology finding.",
        ],
    ),
    (
        "Verifier Review Procedure",
        "The most important control node",
        [
            "P: The Verifier checks every finding for evidence existence, citation presence, and logical support. It can accept, downgrade, or reject a finding.",
            "H: Verification checks",
            "B: Does the cited evidence exist in stored state?",
            "B: Does the evidence actually state the facts claimed?",
            "B: Is the finding type appropriate for the evidence strength?",
            "B: Are contradictions or missing elements recorded?",
            "H: Statuses",
            "P: Verified means supported. Not Evidenced means no supporting record exists. Insufficient Evidence means some support exists but a key element is missing.",
            "K: A finding without a citation must never be displayed as verified.",
        ],
    ),
    (
        "Handling Not Evidenced and Insufficient Evidence",
        "Recording gaps honestly",
        [
            "P: Evidence gaps are normal in a prototype investigation. The important behavior is to record them explicitly rather than silently filling them with assumptions.",
            "H: Not Evidenced",
            "B: No transaction or policy record supports the claim.",
            "B: Remove the claim from verified findings.",
            "H: Insufficient Evidence",
            "B: Some records support part of the claim.",
            "B: Keep the supported portion and identify the missing element.",
            "H: Output rule",
            "P: Downgraded findings can remain in the evidence summary only with their status clearly displayed.",
            "K: A transparent gap is safer than an unsupported conclusion.",
        ],
    ),
    (
        "Evidence Summary Preparation",
        "Building the analyst packet",
        [
            "P: The evidence summary consolidates verified findings, retrieved policy chunks with citations, and validation outcomes. It is written for a human analyst who must make the decision.",
            "H: Packet contents",
            "B: Case overview and alert trigger.",
            "B: Verified facts with transaction references.",
            "B: Indicators and hypotheses with policy citations.",
            "B: Not Evidenced and Insufficient Evidence items.",
            "B: Recommended questions for the analyst.",
            "H: Neutrality rule",
            "P: Do not recommend a disposition in the summary. The analyst decision node is the only place for disposition.",
            "K: The summary informs the analyst; it does not decide for the analyst.",
        ],
    ),
    (
        "Analyst Review and Decision Recording",
        "Human control gate",
        [
            "P: Analyst review pauses the workflow. The authorized analyst chooses Approve, Reject, or Request More Evidence and records a rationale.",
            "H: Decision meanings",
            "B: Approve: accept the proposed disposition with rationale.",
            "B: Reject: decline the proposed disposition with rationale.",
            "B: Request More Evidence: return to policy retrieval and re-run verification and summary.",
            "H: Control requirements",
            "P: The workflow must not proceed to narrative generation until a decision and rationale are stored with analyst identity and timestamp.",
            "K: No decision, no narrative.",
        ],
    ),
    (
        "Narrative Report Creation and Audit Handoff",
        "Finalizing the case",
        [
            "P: The narrative node generates the final report from verified findings and the recorded analyst decision. It distinguishes facts, indicators, hypotheses, and analyst decisions.",
            "H: Report sections",
            "B: Case summary and alert context.",
            "B: Evidence-grounded observations.",
            "B: Indicators and hypotheses with citations.",
            "B: Validation outcomes and evidence gaps.",
            "B: Analyst decision, rationale, identity, and timestamp.",
            "H: Quality checks",
            "P: Confirm that every material statement has a citation and that no automated node labeled a person as fraudulent.",
            "K: The audit trail must reconstruct the full path from alert to report.",
        ],
    ),
]


# ---------------------------------------------------------------------------
# Document 3: Typologies and Case Studies
# ---------------------------------------------------------------------------

TYPOLOGIES_CASE_STUDIES = [
    (
        "Fraud Typologies and Case Studies",
        "Educational knowledge pack - Volume 3 of 3",
        [
            "P: This pack presents original educational scenarios inspired by public financial-crime typologies. Each case is synthetic and is designed to support evidence-grounded analysis rather than factual accusations.",
            "H: How to read a case",
            "B: Identify observed transaction facts before naming a typology.",
            "B: Link each indicator to a source document and page.",
            "B: Record missing evidence as a gap.",
            "B: Leave disposition to the analyst review node.",
            "K: A case study teaches reasoning; it is not a verdict template.",
        ],
    ),
    (
        "Reading Typologies Responsibly",
        "From scenario to hypothesis",
        [
            "P: A typology is a descriptive pattern, not a claim about a specific person. Responsible use means matching features carefully and preserving uncertainty.",
            "H: Safe reasoning pattern",
            "B: Observation: a set of transaction facts exists.",
            "B: Comparison: the facts resemble a documented typology.",
            "B: Hypothesis: the pattern may reflect that typology.",
            "B: Decision: an analyst records the disposition.",
            "H: Unsafe shortcuts",
            "B: Naming a typology before reviewing evidence.",
            "B: Treating a single red flag as a complete pattern.",
            "B: Filling missing documentation with assumptions.",
            "K: Always write the observation before the label.",
        ],
    ),
    (
        "Typology: Structuring Mechanics",
        "How the pattern is constructed",
        [
            "P: Structuring breaks a larger amount into smaller transactions. In training data it often appears as repeated cash deposits near a reporting threshold within a short window.",
            "H: Structural features",
            "B: Multiple deposits below a threshold.",
            "B: Similar amounts and tight timing.",
            "B: Several branches or related accounts.",
            "B: Consolidation or onward transfer after the deposits.",
            "H: Alternative explanations",
            "P: Cash-intensive businesses may deposit similar amounts legitimately. Compare with stated business activity and prior history.",
            "K: Structuring indicators gain strength when the deposit pattern is inconsistent with the customer profile.",
        ],
    ),
    (
        "Case Study: Near-Threshold Deposits",
        "Synthetic walkthrough A",
        [
            "P: A customer makes fourteen cash deposits over three weeks. Amounts range from roughly seven thousand to just under ten thousand dollars, and deposits occur at four branches. Funds are later transferred to a business account.",
            "H: Observed facts",
            "B: Fourteen cash deposits in a twenty-one-day window.",
            "B: Deposits spread across four branches.",
            "B: Deposits are just below a common reporting threshold.",
            "B: Later transfer to a related business account.",
            "H: Indicators",
            "B: Pattern is consistent with structuring guidance in retrieved policy.",
            "B: Branch dispersion may indicate an effort to avoid routine review.",
            "H: Missing evidence",
            "P: Source of cash is not documented in the supplied records.",
            "K: Record the deposit pattern as evidenced and the source of funds as insufficient evidence.",
        ],
    ),
    (
        "Typology: Smurfing and Cash-Intensive Fronts",
        "Distributed small-value activity",
        [
            "P: Smurfing uses multiple people or accounts to distribute small transactions. A cash-intensive business can provide a plausible cover for combining funds.",
            "H: Features",
            "B: Several accounts receiving similar small amounts.",
            "B: Shared counterparties or common timing.",
            "B: Rapid consolidation into one account.",
            "B: Business description that involves substantial cash handling.",
            "H: Analytical caution",
            "P: Cash intensity is a legitimate feature of many businesses. It becomes relevant when combined with unexplained coordination or inconsistent records.",
            "K: Coordination evidence matters more than the existence of cash alone.",
        ],
    ),
    (
        "Typology: Layering Mechanics",
        "Obscuring the trail",
        [
            "P: Layering moves value through accounts and entities so that the original source is harder to identify. Pass-through behavior and vague payment descriptions are common training features.",
            "H: Structural features",
            "B: Inbound and outbound transfers close in time.",
            "B: Similar amounts forwarded with a small retained margin.",
            "B: Intermediary entities with limited apparent business purpose.",
            "B: Cross-border routing unrelated to stated activity.",
            "H: Evidence needs",
            "P: Trade documents, invoices, and contracts help test commercial purpose. Their absence is an evidence gap.",
            "K: Flow structure plus missing documentation creates a stronger indicator than either alone.",
        ],
    ),
    (
        "Case Study: Pass-Through Corporate Account",
        "Synthetic walkthrough B",
        [
            "P: A corporate account receives several large wires from different entities and forwards a high percentage within two days to banks in other jurisdictions. Payment descriptions reference invoices but no invoice records are supplied.",
            "H: Observed facts",
            "B: Large inbound wires from multiple senders.",
            "B: Outbound wires within a short time window.",
            "B: Small share of value retained.",
            "B: Invoice references without supporting documents.",
            "H: Indicators",
            "B: Pattern is consistent with layering guidance.",
            "B: Vague descriptions reduce commercial plausibility.",
            "H: Missing evidence",
            "P: No trade or invoice documentation is present in the case package.",
            "K: Classify the documentation gap explicitly; do not assume fraud from it.",
        ],
    ),
    (
        "Typology: Rapid Fund Movement",
        "Velocity as a pattern",
        [
            "P: Rapid fund movement focuses on how quickly value passes through an account. It overlaps with layering but can be assessed directly from timestamps.",
            "H: Features",
            "B: Short inbound-to-outbound delay.",
            "B: High percentage of value forwarded.",
            "B: Repeated cycles over several days.",
            "B: Low ending balance after each cycle.",
            "H: Context",
            "P: Some treasury and brokerage products naturally show fast turnover. Product type must be considered.",
            "K: Velocity is an indicator when it is unusual for the customer and product.",
        ],
    ),
    (
        "Case Study: Repeated In-and-Out Cycles",
        "Synthetic walkthrough C",
        [
            "P: An account receives seven incoming wires over ten days and forwards most of each amount within forty-eight hours. The counterparties differ on each cycle and no trade records are included.",
            "H: Observed facts",
            "B: Seven inbound wires in ten days.",
            "B: Outbound transfers within forty-eight hours.",
            "B: Most value forwarded rather than retained.",
            "H: Indicators",
            "B: Pattern matches rapid-movement guidance in retrieved policy.",
            "B: Counterparty diversity adds concern.",
            "H: Missing evidence",
            "P: Commercial purpose is not documented.",
            "K: State the cycle facts precisely and mark commercial purpose as insufficient evidence.",
        ],
    ),
    (
        "Typology: Money Mule Networks",
        "Accounts as conduits",
        [
            "P: Money mule networks use accounts to receive and forward funds for others. Recently opened accounts and unrelated senders are common training signals.",
            "H: Features",
            "B: Account opened shortly before activity begins.",
            "B: Inbound transfers from multiple unrelated senders.",
            "B: Outbound transfers to overseas beneficiaries.",
            "B: Small withdrawals consistent with a commission.",
            "H: Intent question",
            "P: Whether an account holder knowingly participated is not established by transaction data alone.",
            "K: Describe mule-like behavior without deciding the person's knowledge.",
        ],
    ),
    (
        "Case Study: Recently Opened Account",
        "Synthetic walkthrough D",
        [
            "P: An account opened in June begins receiving inbound wires in October from several unrelated senders. Each receipt is forwarded within two days to overseas beneficiaries, and small cash withdrawals follow.",
            "H: Observed facts",
            "B: Account age is short relative to the activity.",
            "B: Eight inbound wires from varied senders.",
            "B: Rapid outbound transfers to overseas beneficiaries.",
            "B: Small ATM withdrawals after forwarding.",
            "H: Indicators",
            "B: Pattern is consistent with money mule guidance.",
            "H: Missing evidence",
            "P: No device, login, or communication evidence is supplied.",
            "K: Knowledge and intent remain insufficient evidence in this case package.",
        ],
    ),
    (
        "Typology: International Transfer Abuse",
        "Geography and routing",
        [
            "P: International transfer abuse uses cross-border payments to move value to higher-risk destinations or through unnecessary intermediaries. Geography must be supported by policy classification.",
            "H: Features",
            "B: Transfers to jurisdictions flagged by approved policy.",
            "B: Routing through unrelated intermediary banks.",
            "B: Vague commercial descriptions.",
            "B: Counterparty linked to a sanctions advisory, if recorded.",
            "H: Evidence discipline",
            "P: Use exact country names from the data. Do not upgrade medium-risk to high-risk without a policy source.",
            "K: Policy classification is required before geographic risk can be stated as evidence.",
        ],
    ),
    (
        "Case Study: High-Risk Destination Wires",
        "Synthetic walkthrough E",
        [
            "P: A customer with a PEP flag sends eleven international wires to several higher-risk destinations. Transfers are routed through a related trading company, and one counterparty carries a sanctions advisory.",
            "H: Observed facts",
            "B: Eleven international outbound wires.",
            "B: Destinations recorded in transaction data.",
            "B: Routing through a related trading company.",
            "B: Counterparty sanctions flag in customer profile.",
            "H: Indicators",
            "B: Pattern is consistent with international transfer guidance.",
            "H: Missing evidence",
            "P: Invoice descriptions are generic and no supporting contracts are supplied.",
            "K: Profile flags and transaction facts are distinct evidence sources.",
        ],
    ),
    (
        "Typology: Synthetic Identity Buildup",
        "Creating a believable history",
        [
            "P: Synthetic identity fraud builds a credit or account history around a fabricated or assembled identity. Early activity is often small and regular to appear ordinary.",
            "H: Features",
            "B: New or thin credit file.",
            "B: Short account history with regular small purchases.",
            "B: On-time payments that build an appearance of reliability.",
            "B: Links to other recently opened accounts or businesses.",
            "H: Evidence caution",
            "P: A thin file is not proof of synthetic identity. It becomes meaningful when combined with linkage and later behavior.",
            "K: Buildup behavior is gradual and must be shown across time.",
        ],
    ),
    (
        "Case Study: Buildup and Bust-Out",
        "Synthetic walkthrough F",
        [
            "P: A customer makes small card purchases and on-time payments for several months, then sharply increases spending on high-value goods and cash advances. Linked accounts show similar late-stage spending.",
            "H: Observed facts",
            "B: Months of small, regular purchases.",
            "B: Regular on-time payments.",
            "B: Sudden cluster of high-value purchases.",
            "B: Similar bust-out activity on linked accounts.",
            "H: Indicators",
            "B: Pattern is consistent with synthetic identity growth and bust-out guidance.",
            "H: Missing evidence",
            "P: Identity document verification results are not supplied in the case package.",
            "K: The spending shift is evidenced; the identity fabrication claim is not.",
        ],
    ),
    (
        "Cross-Typology Comparison",
        "Distinguishing overlapping patterns",
        [
            "P: Several typologies share visible features, such as rapid transfers or many small deposits. Distinguishing them requires attention to direction, customer profile, and documentation.",
            "H: Comparison guide",
            "B: Structuring emphasizes deposit size and threshold proximity.",
            "B: Smurfing emphasizes distributed coordination across people or accounts.",
            "B: Layering emphasizes flow complexity and obscuring origin.",
            "B: Mule activity emphasizes receive-and-forward account behavior.",
            "B: Synthetic identity emphasizes identity history and credit buildup.",
            "H: Overlap rule",
            "P: When patterns overlap, record both as hypotheses with separate evidence references rather than forcing one label.",
            "K: Overlap is normal; unsupported certainty is not.",
        ],
    ),
    (
        "Hypothesis Writing Without Conclusions",
        "Language that survives verification",
        [
            "P: Good hypothesis writing is specific, cited, and open to disproof. It avoids assigning intent or guilt to a person.",
            "H: Preferred phrasing",
            "B: The transaction pattern is consistent with the documented red flag for rapid movement.",
            "B: The account profile may fit a mule scenario; intent is not evidenced.",
            "B: The deposit series is unchanged by available policy guidance; source of funds is not documented.",
            "H: Phrasing to avoid",
            "B: The customer is laundering money.",
            "B: The transfers were clearly designed to evade detection.",
            "B: The counterparty must be criminal.",
            "K: Analysts decide dispositions; agents describe evidence.",
        ],
    ),
    (
        "Knowledge Check and Answer Key",
        "Practice for evidence-grounded reasoning",
        [
            "H: Scenario",
            "P: A new account receives eight inbound wires from unrelated senders over fifteen days and forwards most value overseas within two days. A small number of cash withdrawals follow. No device or communication records are supplied.",
            "H: Questions",
            "B: List three observed facts.",
            "B: Name one typology the pattern may fit.",
            "B: Identify one evidence gap.",
            "H: Answer key",
            "P: Facts include account age, eight inbound wires, unrelated senders, rapid overseas forwarding, and small withdrawals. The pattern may fit money mule activity. The gap is evidence of the account holder's knowledge or intent.",
            "K: A correct answer states facts, offers a cited hypothesis, and preserves uncertainty.",
        ],
    ),
]


# ---------------------------------------------------------------------------
# PDF rendering helpers
# ---------------------------------------------------------------------------

def wrap_lines(text: str, font: str, size: float, max_width: float):
    """Simple word wrap using ReportLab font metrics."""
    lines = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if stringWidth(candidate, font, size) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def render_page(pdf: canvas.Canvas, doc_title: str, doc_code: str,
                page_no: int, total_pages: int, page):
    title, subtitle, blocks = page

    # Header / title area
    pdf.setFont("Helvetica", 8)
    pdf.setFillGray(0.35)
    pdf.drawString(MARGIN, PAGE_H - 34, f"{doc_code}  |  EDUCATIONAL KNOWLEDGE PACK")
    pdf.setFillGray(0)

    if page_no == 1:
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawCentredString(PAGE_W / 2, PAGE_H - 150, title)
        pdf.setFont("Helvetica", 11)
        pdf.drawCentredString(PAGE_W / 2, PAGE_H - 178, subtitle)
        y = PAGE_H - 225
    else:
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(MARGIN, PAGE_H - 62, title)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(MARGIN, PAGE_H - 80, subtitle)
        pdf.setLineWidth(0.5)
        pdf.line(MARGIN, PAGE_H - 90, PAGE_W - MARGIN, PAGE_H - 90)
        y = PAGE_H - 112

    for block in blocks:
        marker, _, text = block.partition(":")
        marker = marker.strip().upper()
        text = text.strip()
        if not text:
            continue

        if marker == "H":
            pdf.setFont("Helvetica-Bold", 11)
            for line in wrap_lines(text, "Helvetica-Bold", 11, BODY_WIDTH):
                if y < BOTTOM_LIMIT:
                    raise RuntimeError(f"Page overflow in {doc_code} page {page_no}")
                pdf.drawString(MARGIN, y, line)
                y -= 16
            y -= 4
            continue

        if marker == "K":
            pdf.setLineWidth(0.5)
            pdf.line(MARGIN, y + 8, PAGE_W - MARGIN, y + 8)
            marker_text = "KEY TAKEAWAY: "
            pdf.setFont("Helvetica-Bold", 9.5)
            first_width = stringWidth(marker_text, "Helvetica-Bold", 9.5)
            pdf.drawString(MARGIN, y, marker_text)
            pdf.setFont("Helvetica", 9.5)
            wrapped = wrap_lines(text, "Helvetica", 9.5, BODY_WIDTH - first_width)
            if wrapped:
                pdf.drawString(MARGIN + first_width, y, wrapped[0])
                y -= 13
                for line in wrapped[1:]:
                    pdf.drawString(MARGIN, y, line)
                    y -= 13
            y -= 10
            continue

        if marker == "B":
            bullet = "-  " + text
            pdf.setFont("Helvetica", 9.5)
            for line in wrap_lines(bullet, "Helvetica", 9.5, BODY_WIDTH - 12):
                if y < BOTTOM_LIMIT:
                    raise RuntimeError(f"Page overflow in {doc_code} page {page_no}")
                pdf.drawString(MARGIN + 12, y, line)
                y -= 13
            y -= 3
            continue

        # Default to paragraph
        pdf.setFont("Helvetica", 9.5)
        for line in wrap_lines(text, "Helvetica", 9.5, BODY_WIDTH):
            if y < BOTTOM_LIMIT:
                raise RuntimeError(f"Page overflow in {doc_code} page {page_no}")
            pdf.drawString(MARGIN, y, line)
            y -= 13
        y -= 7

    # Footer
    pdf.setFont("Helvetica", 8)
    pdf.setFillGray(0.35)
    pdf.drawString(MARGIN, 38, "Synthetic training material | Not legal advice")
    pdf.drawRightString(PAGE_W - MARGIN, 38, f"Page {page_no} of {total_pages}")
    pdf.setFillGray(0)
    pdf.showPage()


def make_pdf(filename: str, doc_title: str, doc_code: str, pages):
    path = os.path.join(OUTPUT_DIR, filename)
    pdf = canvas.Canvas(path, pagesize=letter)
    pdf.setTitle(doc_title)
    pdf.setAuthor("Financial Fraud Investigation Multi-Agent System")
    pdf.setSubject("Original educational RAG knowledge pack")
    for index, page in enumerate(pages, start=1):
        render_page(pdf, doc_title, doc_code, index, len(pages), page)
    pdf.save()
    return path, len(pages)


def write_manifest(entries):
    path = os.path.join(OUTPUT_DIR, "knowledge_pack_manifest.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)
    return path


def main():
    documents = [
        (
            "AML_Red_Flags_and_Suspicious_Activity_Indicators.pdf",
            "AML Red Flags and Suspicious Activity Indicators",
            "DOC-AML-REDFLAGS",
            AML_RED_FLAGS,
        ),
        (
            "Financial_Fraud_Investigation_Procedures.pdf",
            "Financial Fraud Investigation Procedures",
            "DOC-FRAUD-PROCEDURES",
            INVESTIGATION_PROCEDURES,
        ),
        (
            "Fraud_Typologies_and_Case_Studies.pdf",
            "Fraud Typologies and Case Studies",
            "DOC-FRAUD-TYPOLOGIES",
            TYPOLOGIES_CASE_STUDIES,
        ),
    ]

    entries = []
    for filename, title, code, pages in documents:
        path, count = make_pdf(filename, title, code, pages)
        assert 18 <= count <= 20, f"{filename} has {count} pages; expected 18-20"
        entries.append({
            "filename": filename,
            "title": title,
            "document_code": code,
            "pages": count,
            "path": path,
        })
        print(f"[OK] {filename} - {count} pages")

    manifest_path = write_manifest(entries)
    print(f"[OK] knowledge_pack_manifest.json - {manifest_path}")


if __name__ == "__main__":
    main()
