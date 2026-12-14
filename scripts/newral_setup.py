"""Recreate Newral's CRM customisations on a fresh site (fields, lead sources, layouts, views, assignment rule).
Run inside the backend container, from frappe-bench/sites:
    ../env/bin/python /tmp/newral_setup.py salescrm.newral.in
Safe to run again: everything is created only if missing."""
import json
import sys

import frappe

SITE = sys.argv[1] if len(sys.argv) > 1 else "salescrm.newral.in"
frappe.init(site=SITE)
frappe.connect()
frappe.set_user("Administrator")

SERVICES = ["Website", "Mobile app", "App rescue (AI-built / unfinished)", "Custom software / SaaS", "UI/UX design",
            "Ads / performance marketing", "Social media management", "LinkedIn management / ghostwriting",
            "Graphic design (pamphlets, brochures)", "DevOps / cloud", "AI automation", "LMS (Synappses)", "Other"]
OUTCOMES = ["Not picked", "Switched off / unreachable", "Wrong number", "Call back later", "Not interested",
            "Interested - send details", "Meeting / demo booked", "Already has a vendor"]
FIELDS = [
    ("brand", "Brand", "Select", "\nNewral\nSynappses", "status"),
    ("priority", "Priority", "Select", "\nHot\nWarm\nCold", "brand"),
    ("service_needed", "Service needed", "Select", "\n" + "\n".join(SERVICES), "lead_score"),
    ("remarks", "Remarks", "Small Text", None, "service_needed"),
    ("call_outcome", "Call outcome", "Select", "\n" + "\n".join(OUTCOMES), "remarks"),
    ("last_called", "Last called", "Date", None, "call_outcome"),
    ("source_link", "Post / source link", "Small Text", None, "website"),
    # Id the lead had in the old CRM / offline store (Dec 2026 outage); lets harvey/import_to_crm.py skip repeats.
    ("old_crm_id", "Old CRM id", "Data", None, "source_link"),
]
for fieldname, label, ftype, options, after in FIELDS:
    if not frappe.db.exists("Custom Field", f"CRM Lead-{fieldname}"):
        frappe.get_doc({"doctype": "Custom Field", "dt": "CRM Lead", "fieldname": fieldname, "label": label,
                        "fieldtype": ftype, "options": options, "insert_after": after}).insert()
        print("field", fieldname)

for src in ["Intent search", "Funding news", "Y Combinator", "Harvey (cold email)", "Running ads, no LMS", "Google Maps",
            "Jaipur data (Prinshi)", "Recovered (old CRM)"]:
    if not frappe.db.exists("CRM Lead Source", src):
        frappe.get_doc({"doctype": "CRM Lead Source", "source_name": src}).insert()

# Lead page: our fields at the top of the side panel.
OURS = ["brand", "priority", "lead_score", "service_needed", "remarks", "call_outcome", "last_called"]
for name in ("CRM Lead-Side Panel",):
    if frappe.db.exists("CRM Fields Layout", name):
        doc = frappe.get_doc("CRM Fields Layout", name)
        layout = json.loads(doc.layout)
        cols = layout[0]["columns"][0]["fields"]
        layout[0]["columns"][0]["fields"] = OURS + [f for f in cols if f not in OURS] + (
            ["source_link"] if "source_link" not in cols else [])
        doc.layout = json.dumps(layout)
        doc.save()
        print("layout", name)

COLS = [{"label": "Priority", "type": "Select", "key": "priority", "width": "6rem"},
        {"label": "Score", "type": "Int", "key": "lead_score", "width": "5rem"},
        {"label": "Full Name", "type": "Data", "key": "lead_name", "width": "12rem"},
        {"label": "Organization", "type": "Link", "key": "organization", "options": "CRM Organization", "width": "12rem"},
        {"label": "Service needed", "type": "Select", "key": "service_needed", "width": "11rem"},
        {"label": "Status", "type": "Link", "options": "CRM Lead Status", "key": "status", "width": "8rem"},
        {"label": "Call outcome", "type": "Select", "key": "call_outcome", "width": "10rem"},
        {"label": "Remarks", "type": "Small Text", "key": "remarks", "width": "16rem"},
        {"label": "Mobile No.", "type": "Data", "key": "mobile_no", "width": "10rem"},
        {"label": "Source", "type": "Link", "key": "source", "options": "CRM Lead Source", "width": "9rem"},
        {"label": "Created", "type": "Datetime", "key": "creation", "width": "8rem"}]
ROWS = ["name", "lead_name", "organization", "status", "email", "mobile_no", "lead_owner", "first_name", "modified",
        "_assign", "brand", "source", "priority", "lead_score", "service_needed", "remarks", "call_outcome",
        "last_called", "creation"]
OPEN = ["in", ["New", "Contacted", "Nurture"]]
VIEWS = [("Newral leads", {"brand": "Newral"}), ("Synappses leads", {"brand": "Synappses"}),
         ("Newral HOT - contact today", {"brand": "Newral", "priority": "Hot", "status": "New"}),
         ("Synappses HOT - ads, no LMS", {"brand": "Synappses", "priority": "Hot", "status": "New"}),
         ("Follow-ups (Contacted / Nurture)", {"status": ["in", ["Contacted", "Nurture"]]}),
         ("Jaipur leads", {"source": "Jaipur data (Prinshi)"}),
         ("To call (has phone)", {"mobile_no": ["is", "set"], "status": OPEN,
                                  "call_outcome": ["not in", ["Wrong number", "Not interested", "Meeting / demo booked"]]})]
for label, filters in VIEWS:
    if frappe.db.exists("CRM View Settings", {"label": label, "dt": "CRM Lead"}):
        continue
    v = frappe.get_doc({"doctype": "CRM View Settings", "label": label, "type": "list", "dt": "CRM Lead",
                        "route_name": "Leads", "pinned": 1, "public": 1, "filters": json.dumps(filters),
                        "order_by": "lead_score desc", "load_default_columns": 0,
                        "columns": json.dumps(COLS), "rows": json.dumps(ROWS)}).insert()
    frappe.db.set_value("CRM View Settings", v.name, "user", "")  # visible to everyone
    print("view", label)

# New open leads go to Prinshi (if her user exists).
if frappe.db.exists("User", "prinshi@newral.in") and not frappe.db.exists("Assignment Rule", "New leads to Prinshi"):
    frappe.get_doc({"doctype": "Assignment Rule", "name": "New leads to Prinshi", "document_type": "CRM Lead",
                    "priority": 0, "description": "Every new open lead is assigned to Prinshi.",
                    "assign_condition": 'status not in ("Unqualified", "Junk")', "rule": "Round Robin",
                    "users": [{"user": "prinshi@newral.in"}],
                    "assignment_days": [{"day": d} for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                                                             "Saturday", "Sunday")]}).insert()
    print("assignment rule")
frappe.db.commit()
print("done")
