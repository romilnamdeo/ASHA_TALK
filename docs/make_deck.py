from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

GITHUB = "[add public GitHub repository link]"
VIDEO = "[add YouTube demo link]"
TEAM = "[add team name and member names]"

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=24, spaceAfter=10, textColor=colors.HexColor("#1e3a8a"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=15, spaceBefore=8, spaceAfter=4)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=12.5, leading=17, spaceAfter=5)
S = ParagraphStyle("S", parent=B, fontSize=10.5, leading=14, textColor=colors.HexColor("#374151"))
CELL = ParagraphStyle("C", parent=B, fontSize=10.5, leading=13.5, spaceAfter=0)
story = []

def page(title, *items):
    story.append(Paragraph(title, H1))
    for it in items:
        if isinstance(it, str):
            story.append(Paragraph(it, B))
        else:
            story.append(it)
    story.append(PageBreak())

def bullets(*lines):
    return [Paragraph("- " + l, B) for l in lines]

def table(rows, widths):
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbeafe")), ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ca3af")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t

# 1 cover
page("ASHA Bol: talk after the visit, the register fills itself",
     "Voice-first maternal health record assistant for ASHA workers in rural India. Scaler x Flow Hackathon, Round 2.",
     "Team: " + TEAM, "Code (public GitHub): " + GITHUB, "Demo video (YouTube): " + VIDEO,
     "Run it: docker compose up --build, then open http://localhost:8000 in Chrome. No API key or .env file is needed to start.",
     Paragraph("All patient data in the prototype and demo is fake. ASHA Bol never diagnoses; it only tells the worker to refer. The danger-sign rules in the prototype are drafts that still need clinical review.", S))

# 2 problem
page("1. The problem",
     "In rural India an ASHA worker is often the first health contact a pregnant woman has. After a day of home visits she writes each visit by hand in registers and forms, usually at night, and often in a language that is not the one she speaks.",
     "Our hypothesis (not yet tested with ASHA workers): this paperwork is where entries are delayed, skipped or mistyped, and where follow-ups get forgotten. We plan to test it through interviews with ASHA workers and ANMs in the pilot.",
     "Why follow-up matters, from the NFHS-5 India fact sheet (2019-21):",
     *bullets("52.2% of pregnant women aged 15-49 are anaemic (54.3% in rural areas; 50.4% in NFHS-4).",
              "58.1% of mothers had at least four antenatal visits (51.2% in NFHS-4); 54.2% in rural areas against 68.1% in urban areas.",
              "Only 22.7% of rural mothers took iron-folic acid for 180 days or more (26.0% overall).",
              "95.9% of registered pregnancies received a Mother and Child Protection (MCP) card, so a structured record already exists."),
     Paragraph("Sources: NFHS-5 India National Fact Sheet (2019-21); ASHA Update FY 2022-23 (NHSRC): about 10.03 lakh ASHAs in position.", S))

# 3 who
page("1. Who has the problem",
     "Primary user: the ASHA worker (about 10.03 lakh in position in FY 2022-23, about 9.2 lakh of them rural). She makes several home visits a day, uses a low-cost Android phone, may have weak internet, speaks Hindi mixed with English or a regional language, and has limited time and typing comfort.",
     "Secondary users: ANMs and PHC staff who receive referrals and need clearer records. Beneficiaries: pregnant women whose warning signs are noticed and followed up on time.",
     "Frequency: every home visit, every working day.")

# 4 solution
page("1. Our solution: how it works",
     "The worker taps one big microphone button and speaks in Hindi, Hinglish, Marathi or English, for example: Sunita seven months pregnant hai, BP 150 by 100 hai, pairon mein swelling hai aur headache bhi hai.",
     *bullets("Speech is converted to text by the browser speech engine; a typed box is the backup.",
              "The text becomes a structured record (name, pregnancy month, BP, symptoms). With an AI key the extraction uses an AI model; without one a built-in parser is used. If the AI call fails the parser takes over.",
              "Missing or impossible values trigger one spoken question at a time (for example: what was the BP?). Nothing is assumed.",
              "The app reads the record back aloud. The worker says yes to save, or says a correction. Nothing is saved without her confirmation.",
              "Plain-code rules (not AI) classify the visit as red, yellow or green and speak a refer-today message for red cases.",
              "For a red case she can confirm a referral alert: a message with the patient details and a Google Maps link from the phone GPS, sent to a Telegram contact when configured, otherwise shown as a preview.",
              "A dashboard shows Urgent, Today's Visits, Overdue, Referrals and Completed. Saving a visit creates the next follow-up and closes the old one."))

# 5 status
page("1. What is built and tested, and what is not",
     table([["Item", "Status"],
            ["Voice input (browser speech API), voice output, clarification, read-back, confirmation, risk rules, referral message with map link, dashboard, follow-up tasks, SQLite storage, demo data", "Implemented. Automated tests: 13 Python tests plus a scripted front-end flow run against the real server with a fake browser."],
            ["Microphone and speech recognition quality in a real browser", "Manual testing only; regional accents untested"],
            ["AI extraction with a real key", "Code written and failure fallback tested; never run against a live key"],
            ["Telegram delivery", "Code written; never run against a live bot. Without keys the alert is a preview"],
            ["Docker Compose start", "Files written and checked for syntax; the full docker compose up run must be confirmed on the team's machine"],
            ["Dedicated Indian-language speech engine, real ambulance (108) integration, true offline mode, clinical validation of rules", "Planned, not implemented"]],
           [370, 400]))

# 6 market
page("2. Addressable market",
     "Users: about 10.03 lakh ASHAs in position (ASHA Update FY 2022-23), of whom about 9.2 lakh are rural. Every ASHA records visits, so every ASHA is a potential user.",
     "Likely payers (our assumption, not yet validated): state and district health missions, NGOs and CSR-funded health programmes that already train and equip ASHA workers. ASHA workers themselves would not pay.",
     "Illustrative revenue range. The price per ASHA per year is an ASSUMPTION for sizing only; no customer has confirmed any price:",
     table([["Assumed price per ASHA per year", "If all 10.03 lakh ASHAs used it", "If 10% adopted"],
            ["Rs. 100", "about Rs. 10.03 crore per year", "about Rs. 1.00 crore per year"],
            ["Rs. 300", "about Rs. 30.09 crore per year", "about Rs. 3.01 crore per year"],
            ["Rs. 500", "about Rs. 50.15 crore per year", "about Rs. 5.02 crore per year"]], [250, 270, 250]),
     Paragraph("Calculation: 10,03,000 ASHAs x price. The realistic first market is far smaller: one pilot block or district. We have not found a verified figure for what health departments currently pay for similar tools, so we do not claim one.", S))

# 7 social value
page("2. Why the opportunity is real",
     *bullets("Scale: more than ten lakh frontline workers do the same recording task.",
              "Need: antenatal follow-up gaps remain, especially in rural India (54.2% rural against 68.1% urban for four or more antenatal visits).",
              "Fit: voice suits a busy worker with limited typing comfort; one mic button replaces forms.",
              "Existing structure: MCP cards and ANC registers already define the fields, so the app maps to what workers already record."),
     "Our edge is narrow focus: one user and one complete flow (speak, clarify, confirm, check, alert, follow up) with safety boundaries, rather than a general voice assistant.")

# 8 dependencies
page("3. Third-party dependencies, cost and availability risk",
     table([["Dependency", "Used for", "Cost", "Availability risk and our mitigation"],
            ["Browser speech recognition (Web Speech API in Chrome)", "Speech to text (current prototype)", "No key or fee for us. Pricing of the underlying browser service is controlled by the browser vendor.", "Needs internet and a supported browser (Chrome); accuracy on regional accents untested. Mitigation: typed backup; plan to add a dedicated Indian-language speech engine."],
            ["Browser speech synthesis", "Spoken questions, read-back and warnings", "Free; uses voices installed on the device", "Hindi or Marathi voice may be missing on some phones; text is always shown on screen too."],
            ["AI model API (Anthropic, optional)", "Better extraction of name, month, BP, symptoms", "Per-token pricing. Check the provider's current price list before budgeting; one visit is a short request.", "Outage, rate limit, price change, patient-data privacy. Mitigation: built-in parser works with no key and takes over automatically on failure (tested)."],
            ["Telegram Bot API (optional)", "Delivering referral alerts to a health contact", "To our knowledge no per-message fee for ordinary bot messages; verify before relying on it.", "Needs internet and a bot token; if sending fails the alert is still saved and shown. Production would need a government-approved channel."],
            ["Google Maps link (URL only)", "Location link in the alert", "No API key used", "GPS may be denied or inaccurate; worker adds village and landmark by text."],
            ["Python, SQLite, Docker (open source)", "Server, storage, packaging", "Free", "Low. Server uses only the Python standard library."],
            ["Planned, not integrated", "Dedicated Indian-language speech engine; 108 or health-department systems", "To be compared / needs partnership", "Not part of the prototype; no cost or quality claim is made."]],
           [150, 150, 215, 255]))

# 9 safety
page("Safety, privacy and honesty",
     *bullets("No diagnosis. The app only says refer; the worker decides.",
              "Danger-sign rules are plain code in a separate file and are marked DRAFT: they must be reviewed against official MoHFW and NHM guidelines by a qualified person before any real use.",
              "Every record needs the worker's spoken or tapped confirmation before saving; every referral needs a second confirmation.",
              "Impossible values (for example BP 80/120) are rejected and asked again.",
              "Prototype data is fake. A real pilot needs consent, minimal data, encryption, access control and approval from the health department.",
              "Known limit: accuracy on our own test sentences is not real-world accuracy; real ASHA speech has not been tested."))

# 10 GTM
page("4. Go-to-market plan",
     table([["Phase", "What we do", "Success signal"],
            ["0. Validate (first weeks)", "Interview ASHA workers and ANMs; observe how they record visits; check our hypothesis; have a clinician review the rules.", "Clear list of the fields and danger signs they actually use"],
            ["1. Pilot", "One block or district, about 50 ASHA workers, with an NGO or district health officer as partner. ANMs train workers; the web app is installed from a link or QR code on existing Android phones.", "Targets (not results): recording time at least 50% lower, at least 90% of visits recorded the same day, at least 90% of key fields correct in read-back checks"],
            ["2. Expand", "More blocks and languages; add a dedicated Indian-language speech engine; supervisor view for ANMs.", "Repeat use over several weeks"],
            ["3. Institutional", "Work with state health missions to connect alerts to real referral contacts and, with approval, to existing registers.", "Signed partnership"]],
           [150, 390, 230]),
     Paragraph("Adoption and distribution: ANMs and block officers already supervise ASHA workers, so training and support flow through them. Likely revenue: licences paid by NGOs, CSR programmes or health departments (assumption to be tested in the pilot). The product is free for ASHA workers.", S))

# 11 impact
page("How we would measure success",
     "In the pilot we first measure the baseline, then track these targets (they are targets, not results):",
     *bullets("Time to record a visit compared with handwriting.",
              "Share of visits recorded the same day.",
              "Share of key fields correct (name, pregnancy month, BP, symptoms) in read-back checks and test sentences.",
              "Share of urgent cases with a recorded referral decision.",
              "Number of overdue follow-ups over the pilot period.",
              "Qualitative feedback from ASHA workers and ANMs on trust and ease of use."),
     "Main risk: speech recognition may mishear accents, noise or numbers, and a wrong record could mislead. We reduce this with one clarifying question at a time, range checks on BP, read-back before saving, and no save without confirmation.")

# 12 next
page("Next steps",
     *bullets("Test with real ASHA workers and ANMs; fix the parser from real speech.",
              "Add a dedicated Indian-language speech engine and measure accuracy by language.",
              "Clinical review of the rules and the follow-up schedule.",
              "On-device operation for weak connectivity.",
              "Partner with a health department or NGO for a pilot."))

SimpleDocTemplate("/home/claude/deck/ASHA_Bol_Pitch_Deck.pdf", pagesize=landscape(A4), leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36,
                  title="ASHA Bol Pitch Deck", author="ASHA Bol team").build(story[:-1] if isinstance(story[-1], PageBreak) else story)
