# ============================================================
# SDESK - IT HELPDESK AUTOMATION SYSTEM
# Backend API - Flask with HUGGING FACE AI Integration
# ============================================================

from flask import Flask, request, jsonify
from flask_cors import CORS
from huggingface_hub import InferenceClient
from sentence_transformers import SentenceTransformer, util
from rapidfuzz import fuzz
from datetime import datetime, timedelta
import json
import uuid
import os
import re
from dotenv import load_dotenv
import warnings
import urllib3

# ============================================================
# SUPPRESS NETWORK WARNINGS
# ============================================================
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings('ignore', category=DeprecationWarning)

os.environ['HF_HUB_OFFLINE'] = '0'
os.environ['TRANSFORMERS_OFFLINE'] = '0'

# ============================================================
# LOAD .env FILE
# ============================================================
load_dotenv()

# ============================================================
# HUGGING FACE CONFIGURATION  ← .env file  load 
# ============================================================

API_TOKEN = os.getenv("HUGGINGFACE_API_KEY")   # .env:  HUGGINGFACE_API_KEY=hf_xxx
MODEL_ID  = os.getenv("HF_MODEL_ID", "Qwen/Qwen2.5-72B-Instruct")

if not API_TOKEN:
    raise ValueError("❌ HUGGINGFACE_API_KEY not found in .env file! Please add it.")

print(f"✅ HuggingFace API Key loaded: {API_TOKEN[:8]}***")
print(f"✅ Model: {MODEL_ID}")

# ←  working script  — api_key parameter
hf_client = InferenceClient(api_key=API_TOKEN)


def query_huggingface(prompt: str):
    """Send prompt to HuggingFace model (from .env) and return text response."""
    try:
        # ←  — chat_completion (underscore instead of dot)  —  model parameter instead of model_id
        response = hf_client.chat_completion(
            model=MODEL_ID,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.1
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"❌ HuggingFace API Error: {e}")
        return None


# ============================================================
# SLA & PRIORITY CONFIGURATION
# ============================================================

PRIORITY_CONFIG = {
    "priority_1": {
        "label":               "Priority 1 – Critical",
        "level":               1,
        "response_minutes":    15,
        "resolution_minutes":  120,
        "response_display":    "15 minutes",
        "resolution_display":  "2 hours",
        "color":               "red"
    },
    "priority_2": {
        "label":               "Priority 2 – High",
        "level":               2,
        "response_minutes":    30,
        "resolution_minutes":  720,
        "response_display":    "30 minutes",
        "resolution_display":  "12 hours",
        "color":               "amber"
    },
    "priority_3": {
        "label":               "Priority 3 – Medium",
        "level":               3,
        "response_minutes":    240,
        "resolution_minutes":  960,
        "response_display":    "4 hours",
        "resolution_display":  "16 hours",
        "color":               "blue"
    }
}

SENIOR_MANAGEMENT_ROLES = [
    "chairman", "ceo", "chief officer", "deputy chief officer",
    "chief executive", "chief operating", "chief financial", "chief technology",
    "chief information", "chief marketing", "chief human", "coo", "cfo", "cto", "cio", "cmo",
    "chairman office", "ceo office"
]

GM_DGM_ROLES = [
    "general manager", "gm", "deputy general manager", "dgm"
]

CRITICAL_SCENARIO_KEYWORDS = {
    "cashiering_critical": [
        "cashiering down", "cashiering offline", "cashiering not working",
        "pos down", "pos offline", "payment system down",
        "customers cannot pay", "external customers affected",
        "cashiering severely affected"
    ],
    "network_mass_failure": [
        "everyone cannot connect", "whole office no internet",
        "all users affected", "network down for all", "complete network failure",
        "site down", "location down", "entire site offline",
        "network failure site", "network down site"
    ],
    "site_isolation": [
        "site isolated", "complete site down", "site offline",
        "site isolation", "full site down", "entire location offline",
        "building no network", "branch offline"
    ],
    "critical_application": [
        "erp down", "crm down", "core system down", "critical application down",
        "billing system down", "main system crashed", "production system down"
    ]
}


class PriorityEngine:
    @staticmethod
    def detect_role_from_description(description: str, reporter_role: str = "") -> str | None:
        text = (description + " " + reporter_role).lower()
        for role in SENIOR_MANAGEMENT_ROLES:
            if role in text:
                print(f"  🔴 P1 role match: '{role}'")
                return "priority_1"
        for role in GM_DGM_ROLES:
            if role in text:
                print(f"  🟡 P2 role match: '{role}'")
                return "priority_2"
        return None

    @staticmethod
    def detect_critical_scenario(description: str) -> str | None:
        d = description.lower()
        for scenario_name, keywords in CRITICAL_SCENARIO_KEYWORDS.items():
            for kw in keywords:
                if kw in d:
                    print(f"  🔴 P1 scenario match: '{kw}' [{scenario_name}]")
                    return "priority_1"
        network_patterns = [
            r"network.{0,30}(\d+)\s*users",
            r"(\d+)\s*users.{0,30}(cannot|no|without).{0,20}(internet|network|connect)",
            r"affecting\s*(\d+)\s*(or more\s*)?users"
        ]
        for pattern in network_patterns:
            match = re.search(pattern, d)
            if match:
                for group in match.groups():
                    try:
                        count = int(group)
                        if count >= 5:
                            print(f"  🔴 P1 network mass failure: {count} users affected")
                            return "priority_1"
                    except (ValueError, TypeError):
                        continue
        return None

    @staticmethod
    def assign_priority(description: str, reporter_role: str = "") -> dict:
        print(f"\n  🎯 PriorityEngine.assign_priority(desc='{description[:60]}...', role='{reporter_role}')")
        priority_key = None

        role_priority = PriorityEngine.detect_role_from_description(description, reporter_role)
        if role_priority:
            priority_key = role_priority

        if not priority_key or priority_key == "priority_2":
            scenario_priority = PriorityEngine.detect_critical_scenario(description)
            if scenario_priority:
                priority_key = scenario_priority

        if not priority_key:
            priority_key = "priority_3"

        cfg                 = PRIORITY_CONFIG[priority_key]
        now                 = datetime.now()
        response_deadline   = now + timedelta(minutes=cfg["response_minutes"])
        resolution_deadline = now + timedelta(minutes=cfg["resolution_minutes"])

        result = {
            "priority_key":           priority_key,
            "priority_level":         cfg["level"],
            "priority_label":         cfg["label"],
            "sla_response_time":      cfg["response_display"],
            "sla_resolution_time":    cfg["resolution_display"],
            "sla_response_minutes":   cfg["response_minutes"],
            "sla_resolution_minutes": cfg["resolution_minutes"],
            "response_deadline":      response_deadline.isoformat(),
            "resolution_deadline":    resolution_deadline.isoformat(),
            "sla_breached":           False
        }
        print(f"  ✅ Priority assigned: {cfg['label']} | Response: {cfg['response_display']} | Resolution: {cfg['resolution_display']}")
        return result


# ============================================================
# COMPLETE IT HELPDESK CATEGORIES
# ============================================================

CATEGORIES_DATABASE = {
    "Email": {
        "subcategories": [
            "E-Mail Not receiving", "E-Mail backup required", "E-Mail common account password reset",
            "E-Mail Lost", "Mailbox filled", "New Email Account", "Email - TAB/phone configuration",
            "Outlook Patch Update", "Email not working"
        ],
        "technician": "Email Support Team",
        "keywords": ["email", "mail", "mailbox", "message", "inbox", "outlook", "receiving",
                     "backup", "configuration", "exchange", "webmail", "email issue", "mail problem"]
    },
    "Cashiering": {
        "subcategories": [
            "Cashiering application fault", "Cashiering printer issue", "Cashiering offline",
            "Cashiering token issue", "Cashiering Invoicing issue"
        ],
        "technician": "POS Support Team",
        "keywords": ["cashiering", "cashier", "pos", "token", "invoicing", "bill",
                     "payment app", "billing", "invoice", "cashiering token"]
    },
    "Hardware - Desktop": {
        "subcategories": [
            "USB Device Installation", "Official Phone Camera", "USB issue", "Hard disk failure",
            "Motherboard Faulty", "Mouse faulty", "Network card faulty", "Power supply faulty",
            "RAM Faulty", "RAM Upgrade", "Patch upgrade", "Data backup", "Additional NW card",
            "Keyboard Faulty", "Monitor Faulty"
        ],
        "technician": "Desktop Hardware Support",
        "keywords": ["desktop pc", "desktop computer", "cpu faulty", "monitor display",
                     "keyboard faulty", "mouse faulty", "desktop hardware", "ram upgrade",
                     "hard disk", "motherboard", "computer", "pc", "desktop", "monitor",
                     "screen", "keyboard", "mouse", "system unit"]
    },
    "Hardware - Laptop": {
        "subcategories": [
            "Additional NW Card", "Keyboard Faulty", "Monitor Faulty", "USB Device Installation",
            "Official Phone Camera", "CD ROM Faulty", "USB issue", "Hard Disk Failure",
            "Motherboard Faulty", "Mouse faulty", "Network Card Faulty", "Power Adapter Faulty",
            "RAM Faulty", "RAM Upgrade", "Patch upgrade", "Data Backup", "Battery Faulty"
        ],
        "technician": "Laptop Hardware Support",
        "keywords": ["laptop battery", "laptop adapter", "notebook hardware", "laptop screen",
                     "laptop keyboard", "power adapter faulty", "cd rom", "touchpad issue",
                     "laptop", "notebook", "portable", "battery", "charger", "adapter"]
    },
    "Printer": {
        "subcategories": [
            "Printer Driver installation", "Printer New Installation",
            "Printer Sharing", "Printer not working"
        ],
        "technician": "Printer Support",
        "keywords": ["printer", "print", "printing", "paper jam", "toner",
                     "cartridge", "driver", "xerox", "canon", "hp"]
    },
    "Scanner": {
        "subcategories": ["Scanner Driver Installation", "Scanner New Installation", "Scanner Issue"],
        "technician": "Scanner Support",
        "keywords": ["scanner", "scanning", "scan", "document digitization", "scan to email"]
    },
    "Software": {
        "subcategories": [
            "Software Issue", "MS office issue", "Dot net issue", "Citrix issue", "Cognos issue",
            "Clarity issue", "Geneva issue", "Java issue", "IE issue", "Firefox issue",
            "Lync/SFB issue", "Other software issue"
        ],
        "technician": "Software Support Team",
        "keywords": ["software error", "application", "crash", "bug", "ms office", "excel",
                     "word", "citrix", "browser", "ie", "firefox", "software", "program",
                     "app", "not responding", "hanging", "slow software", "software issue", "application issue","vstudio code issue", "visual studio code issue","sql developer issue", "sql developer not working", "sql developer error", "vscode issue", "vscode not working", "vscode error","database client issue", "database client not working", "database client error"]
    },
    "Software Installation": {
        "subcategories": [
            "Software New installation", "MS office installation", "Dot net install",
            "Citrix install", "Cognos install", "Clarity install", "Geneva install",
            "Java install", "IE install", "Firefox install", "Lync/SFB install",
            "Oracle client install", "Other software install"
        ],
        "technician": "Software Installation Team",
        "keywords": ["install", "installation", "setup", "deploy", "configure software", "download"]
    },
    "Network": {
        "subcategories": [
            "Network failure LAN", "Cabling New Data Connection", "Cabling New Phone Connection",
            "Cabling Fault", "Static IP request LAN", "VPN issues",
            "Network failure WAN", "Static IP Request WAN"
        ],
        "technician": "Network Admin",
        "keywords": ["network", "internet", "lan", "wan", "wifi", "connection", "vpn",
                     "cabling", "static ip", "ethernet", "slow internet", "no internet",
                     "network down", "connectivity"]
    },
    "Password Issues": {
        "subcategories": [
            "Geneva password issue", "Computer login password New",
            "Computer login password Reset", "Admin password request", "PC login issue"
        ],
        "technician": "Password Reset Team",
        "keywords": ["password", "login", "unlock", "reset", "credential", "access", "forgot"]
    },
    "VDI": {
        "subcategories": ["VDI Hardware", "VDI Profile not Loading", "VDI New Account"],
        "technician": "VDI Support",
        "keywords": ["vdi", "virtual desktop", "remote profile", "virtual machine", "vm",
                     "remote desktop", "vdi login", "virtual desktop login"]
    },
    "QMS": {
        "subcategories": ["QMS (Non IT)"],
        "technician": "QMS Support",
        "keywords": ["qms", "quality management", "queue", "token system", "qms token", "qms issue"]
    },
    "Operating System": {
        "subcategories": ["Operating System Issue", "Operating System Reinstall", "Operating System Upgrade"],
        "technician": "System Admin",
        "keywords": ["os", "windows", "operating system", "boot", "reinstall", "upgrade",
                     "blue screen", "bsod", "windows 10", "windows 11"]
    },
    "Security": {
        "subcategories": [
            "Defender issue", "Sophos issue", "Domain Disjoin", "Security Virus/Spyware infected"
        ],
        "technician": "Security Team",
        "keywords": ["security", "virus", "spyware", "malware", "defender", "sophos",
                     "antivirus", "infected", "hacked", "blocked", "access denied", "threat"]
    },
    "ERP": {
        "subcategories": ["ERP HR", "ERP EAM", "ERP Finance", "ERP Project", "ERP SCM", "ERP Other"],
        "technician": "ERP Support",
        "keywords": ["erp", "hr system", "eam", "finance", "scm", "supply chain",
                     "enterprise resource", "oracle", "sap", "erp login", "oracle login"]
    },
    "CRM / IGen": {
        "subcategories": [
            "CRM Username Password and Privilege related Cases", "CRM Address Related Issues",
            "CRM Asset upload Merge cases", "CRM Customer Account Create and Edit failed",
            "CRM Dialup asset upload Termination", "CRM Order status mismatches",
            "CRM Price related issues", "CRM Products not in CRM", "CRM Reserve Facility Cases",
            "CRM Unable to reg Rev Com packages", "CRM PENDING_MINT_MIGRATION_INFLIGHT_ORDER_ERRORS",
            "CRM Unable to Submit Execute CRM orders and activities",
            "CRM User Errors", "CRM Activity Failed", "Status Update issue"
        ],
        "technician": "CRM Support",
        "keywords": ["crm", "igen", "customer account", "asset upload", "order status",
                     "price", "migration", "customer relation", "crm login"]
    },
    "Clarity OSS": {
        "subcategories": [
            "Clarity OSS Cognos reports or Information requests",
            "Clarity OSS OSS switch code change requests", "Clarity OSS Printing Issues",
            "Clarity OSS Server Down", "Clarity OSS System performance issues",
            "Clarity OSS Unable to Design the Circuit", "Clarity OSS Work group changes"
        ],
        "technician": "OSS Support",
        "keywords": ["clarity", "oss", "circuit", "switch code", "cognos report"]
    },
    "CCTV System": {
        "subcategories": ["Application Issues", "Camera HW Issues", "Power Issues", "Network Issues"],
        "technician": "CCTV Support",
        "keywords": ["cctv system", "cctv camera", "cctv not working", "cctv issue",
                     "cctv problem", "cctv application", "surveillance system",
                     "security camera issue", "cctv"]
    },
    "MDM": {
        "subcategories": ["MDM Customer Cross-ref Issues", "MDM Product Cross-ref Issues"],
        "technician": "MDM Support",
        "keywords": ["mdm", "master data", "cross-ref", "reference data"]
    },
    "SOA": {
        "subcategories": [
            "SOA Issues Enterprise customers", "Resubmission issue",
            "Internal SOA issue", "Complex cases Group II", "Complex cases Group I"
        ],
        "technician": "SOA Support",
        "keywords": ["soa", "enterprise customer", "resubmission", "complex case"]
    },
    "User Mistakes (UM)": {
        "subcategories": [
            "UM-OSS User has not fulfill mandatory attributes value",
            "UM-OSS User has not directed to relevant work group",
            "UM-OSS User has not closed Cancellation SERVICE REQUEST",
            "UM-OSS User has selected different number during same",
            "UM-OSS User has not checked Migration status in Query",
            "UM-MINT-OM User has not press copy to all button",
            "UM-MINT-OM User has not checked In flight orders",
            "UM-MINT-OM User has not Added LEA RTOM Sales details"
        ],
        "technician": "Operations QA Team",
        "keywords": ["user mistake", "um-oss", "um-mint", "wrong selection", "incorrect input", "mistake"]
    },
    "Self-Care": {
        "subcategories": [
            "Inconsistent Billing and Payment information", "Inconsistent Broadband data balance",
            "Any other inconsistent data", "NIC Issue"
        ],
        "technician": "Digital Channels Support",
        "keywords": ["self care", "self-care", "billing info", "data balance", "nic", "app balance"]
    },
    "Power & Facilities": {
        "subcategories": [
            "Light Bulb Fused", "Tube lights", "LED Bulbs", "Flash Bulbs",
            "Electrical Wiring Faults", "No Power Available", "Power Socket",
            "AC out of order", "AC Not Cooling", "AC Water Dripping", "Ceiling Fans", "Wall Fans"
        ],
        "technician": "Facilities / Electrician",
        "keywords": ["power", "electricity", "light", "bulb", "tube light", "wiring", "socket",
                     "ac", "air condition", "cooling", "fan", "facility"]
    },
    "Insurance": {
        "subcategories": ["Insurance Claim", "Insurance Query"],
        "technician": "Insurance Admin",
        "keywords": ["insurance", "claim", "policy"]
    },
    "DP Help Desk": {
        "subcategories": ["Omni Channel Issue", "SOA not responding", "API Gateway issue",
                          "Call Center Solutions", "CQMS issues"],
        "technician": "DP Support",
        "keywords": ["dp help", "omni channel", "api gateway", "call center", "cqms"]
    },
    "Geneva BSS": {
        "subcategories": ["Geneva BSS General Issue"],
        "technician": "BSS Support",
        "keywords": ["geneva", "bss"]
    },
    "Tier 3 Support": {
        "subcategories": ["General Tier 3 Request"],
        "technician": "Tier 3 Expert Team",
        "keywords": ["tier 3", "l3", "advanced support"]
    },
    "General": {
        "subcategories": ["General IT Support"],
        "technician": "General Support",
        "keywords": ["help", "support", "issue", "problem", "assist"]
    }
}

KEYWORD_MAPPING = {cat: data.get("keywords", []) for cat, data in CATEGORIES_DATABASE.items()}
TECHNICIANS     = {cat: data["technician"]        for cat, data in CATEGORIES_DATABASE.items()}

PRIORITY_KEYWORDS = {
    "critical": ["urgent", "critical", "emergency", "down", "offline", "crash"],
    "high":     ["asap", "important", "broken", "failed", "issue", "problem", "not working"],
    "medium":   [],
    "low":      ["when possible", "when available"]
}

# ============================================================
# TICKET DATABASE  (In-Memory)
# ============================================================

class TicketDB:
    def __init__(self):
        self.tickets = []
        self.counter = 1

    def create(self, data):
        tid = f"TKT-{self.counter:06d}"
        self.counter += 1

        sla_info = data.get("sla_info", {})

        ticket = {
            "id":                    tid,
            "uuid":                  str(uuid.uuid4()),
            "description":           data.get("description"),
            "category":              data.get("category"),
            "priority_key":          sla_info.get("priority_key",    "priority_3"),
            "priority_level":        sla_info.get("priority_level",  3),
            "priority_label":        sla_info.get("priority_label",  "Priority 3 – Medium"),
            "sla_response_time":     sla_info.get("sla_response_time",     "4 hours"),
            "sla_resolution_time":   sla_info.get("sla_resolution_time",   "16 hours"),
            "sla_response_minutes":  sla_info.get("sla_response_minutes",  240),
            "sla_resolution_minutes":sla_info.get("sla_resolution_minutes",960),
            "response_deadline":     sla_info.get("response_deadline",   None),
            "resolution_deadline":   sla_info.get("resolution_deadline", None),
            "sla_breached":          False,
            "priority":              _priority_key_to_legacy(sla_info.get("priority_key", "priority_3")),
            "technician":            data.get("technician"),
            "reporter_role":         data.get("reporter_role", ""),
            "status":                "Pending",
            "created_at":            datetime.now().isoformat(),
            "updated_at":            datetime.now().isoformat(),
            "assigned_to":           None,
            "resolution":            None,
            "notes":                 []
        }
        self.tickets.append(ticket)
        return ticket

    def get_stats(self):
        stats = {
            "total": len(self.tickets),
            "by_category": {},
            "by_priority_key": {},
            "by_priority_level": {"1": 0, "2": 0, "3": 0},
            "by_status": {}
        }
        for t in self.tickets:
            for key, field in [("by_category","category"), ("by_status","status")]:
                v = t[field]
                stats[key][v] = stats[key].get(v, 0) + 1
            pk  = t.get("priority_key", "priority_3")
            stats["by_priority_key"][pk] = stats["by_priority_key"].get(pk, 0) + 1
            lvl = str(t.get("priority_level", 3))
            stats["by_priority_level"][lvl] = stats["by_priority_level"].get(lvl, 0) + 1
        return stats


def _priority_key_to_legacy(priority_key: str) -> str:
    mapping = {"priority_1": "critical", "priority_2": "high", "priority_3": "medium"}
    return mapping.get(priority_key, "medium")


db = TicketDB()

# ============================================================
# TROUBLESHOOTING ENGINE
# ============================================================

class TroubleshootingEngine:

    SCENARIOS = {
        "TS_Laptop_Power": {
            "initial_trigger": (
                "my laptop is not working laptop won't turn on "
                "laptop not turning on laptop dead no power laptop"
            ),
            "steps": {
                "step1": {
                    "question": "Is the power adapter plugged in properly?",
                    "options": [
                        {"label": "Yes, it's plugged in", "value": "TS_Laptop_Step2_Yes"},
                        {"label": "No / Not sure",        "value": "TS_Laptop_Step2_No"}
                    ]
                },
                "step2": {
                    "question": "Is the power adapter LED light on?",
                    "options": [
                        {"label": "Yes, light is on",      "value": "TS_Laptop_Step3_Yes"},
                        {"label": "No light / Flickering", "value": "TS_Laptop_Step3_No"}
                    ]
                },
                "step3": {
                    "question": "Does the laptop show any sign of life (fan spin, lights) when you press power?",
                    "options": [
                        {"label": "Yes, something happens", "value": "TS_Laptop_Finish_Yes"},
                        {"label": "No, completely dead",    "value": "TS_Laptop_Finish_No"}
                    ]
                },
                "finish": {
                    "action": "create_ticket",
                    "category": "Hardware - Laptop",
                    "technician": "Laptop Hardware Support"
                }
            }
        },
        "TS_SlowPC": {
            "initial_trigger": (
                "my pc is very slow computer running slow "
                "desktop is sluggish pc taking long time to respond"
            ),
            "steps": {
                "step1": {
                    "question": "Is your C: Drive storage almost full (less than 10% free)?",
                    "options": [
                        {"label": "Yes, almost full",    "value": "TS_SlowPC_Yes"},
                        {"label": "No, plenty of space", "value": "TS_SlowPC_No"}
                    ]
                }
            }
        },
        "TS_NoInternet": {
            "initial_trigger": (
                "internet is not working no internet connection "
                "cannot browse wifi not connecting network down"
            ),
            "steps": {
                "step1": {
                    "question": "Is the issue only on your machine or affecting everyone around you?",
                    "options": [
                        {"label": "Only my machine",      "value": "TS_Net_Step2_Single"},
                        {"label": "Everyone is affected", "value": "TS_Net_Step2_All"}
                    ]
                },
                "step2_single": {
                    "question": "Have you tried restarting your network adapter? (Right-click network icon → Disable, then Enable)",
                    "options": [
                        {"label": "Yes, still no internet", "value": "TS_Net_Finish_Ticket"},
                        {"label": "Yes, that fixed it!",    "value": "TS_Net_Finish_Resolved"}
                    ]
                },
                "step2_all": {
                    "question": "Is the network switch/router in your area showing normal lights?",
                    "options": [
                        {"label": "No, lights look wrong", "value": "TS_Net_Finish_Ticket"},
                        {"label": "Yes, looks normal",     "value": "TS_Net_Finish_Ticket"}
                    ]
                },
                "finish": {"action": "create_ticket", "category": "Network", "technician": "Network Admin"}
            }
        },
        "TS_PrinterNotWorking": {
            "initial_trigger": (
                "printer is not working cannot print printer offline printer not printing"
            ),
            "steps": {
                "step1": {
                    "question": "Is the printer powered on and showing 'Ready' status?",
                    "options": [
                        {"label": "Yes, shows Ready",   "value": "TS_Printer_Step2_Ready"},
                        {"label": "No / Shows Offline", "value": "TS_Printer_Step2_Offline"}
                    ]
                },
                "step2_ready": {
                    "question": "Try printing a test page from the printer itself. Did it print?",
                    "options": [
                        {"label": "Yes, test page printed", "value": "TS_Printer_Finish_Driver"},
                        {"label": "No, still nothing",      "value": "TS_Printer_Finish_Ticket"}
                    ]
                },
                "finish": {"action": "create_ticket", "category": "Printer", "technician": "Printer Support"}
            }
        },
        "TS_Cashiering": {
            "initial_trigger": (
                "cashiering not working cashiering is down cashiering offline "
                "pos not working pos down payment system not working "
                "cashiering application fault cashiering issue cashiering problem "
                "cannot process payment billing system down invoicing not working"
            ),
            "steps": {
                "step1": {
                    "question": "How many cashiering terminals are affected?",
                    "options": [
                        {"label": "Only one terminal",        "value": "TS_Cash_Step2_Single"},
                        {"label": "Multiple / All terminals", "value": "TS_Cash_Step2_All"}
                    ]
                },
                "step2_single": {
                    "question": "Are external customers currently waiting and unable to make payments?",
                    "options": [
                        {"label": "Yes, customers are waiting", "value": "TS_Cash_Step3_Single_ExtImpact"},
                        {"label": "No, no customers affected",  "value": "TS_Cash_Step3_Single_NoImpact"}
                    ]
                },
                "step2_all": {
                    "question": "Are external customers affected and unable to complete transactions?",
                    "options": [
                        {"label": "Yes, customers cannot pay", "value": "TS_Cash_Finish_Critical_All"},
                        {"label": "No, internal issue only",   "value": "TS_Cash_Step3_All_Internal"}
                    ]
                },
                "step3_single_ext": {
                    "question": "Can you redirect customers to another working terminal temporarily?",
                    "options": [
                        {"label": "Yes, redirecting now",  "value": "TS_Cash_Finish_Critical_Redirect"},
                        {"label": "No, no other terminal", "value": "TS_Cash_Finish_Critical_NoAlt"}
                    ]
                },
                "step3_single_noimpt": {
                    "question": "Is the cashiering application showing an error message?",
                    "options": [
                        {"label": "Yes, shows an error",   "value": "TS_Cash_Finish_AppFault"},
                        {"label": "No error, just frozen", "value": "TS_Cash_Finish_Frozen"}
                    ]
                },
                "step3_all_internal": {
                    "question": "Is this affecting end-of-day billing or reporting?",
                    "options": [
                        {"label": "Yes, billing/reporting blocked", "value": "TS_Cash_Finish_Critical_Billing"},
                        {"label": "No, can continue manually",      "value": "TS_Cash_Finish_High"}
                    ]
                },
                "finish": {
                    "action": "create_ticket",
                    "category": "Cashiering",
                    "technician": "POS Support Team"
                }
            }
        }
    }

    def __init__(self):
        try:
            print("⏳ Loading Sentence Transformer Model...")
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                self.model = SentenceTransformer('all-MiniLM-L6-v2')
            print("✅ Sentence Transformer loaded!")
            self.trigger_embeddings = {
                sid: self.model.encode(data["initial_trigger"], convert_to_tensor=True)
                for sid, data in self.SCENARIOS.items()
            }
            print(f"✅ Embeddings pre-computed for {len(self.trigger_embeddings)} scenarios")
        except Exception as e:
            print(f"⚠️  Could not load Sentence Transformer: {e}")
            self.model = None
            self.trigger_embeddings = {}

    def check_trigger(self, description: str):
        if self.model is None:
            return None
        try:
            user_emb = self.model.encode(description, convert_to_tensor=True)
            best_score, best_sid = -1.0, None
            for sid, emb in self.trigger_embeddings.items():
                score = util.cos_sim(user_emb, emb).item()
                print(f"  SIM '{description}' vs {sid}: {score:.4f}")
                if score > best_score:
                    best_score, best_sid = score, sid

            THRESHOLD = 0.45
            print(f"  Best → {best_sid} ({best_score:.4f}), threshold={THRESHOLD}")
            if best_score >= THRESHOLD:
                s = self.SCENARIOS[best_sid]["steps"]["step1"]
                return {"status": "troubleshoot", "flow_id": best_sid,
                        "step_id": "step1", "question": s["question"], "options": s["options"]}
        except Exception as e:
            print(f"❌ check_trigger error: {e}")
        return None

    @staticmethod
    def get_next_step(value: str):
        S = TroubleshootingEngine.SCENARIOS

        if value == "TS_SlowPC_Yes":
            return {"status": "open_pdf", "pdf_url": "/DiskCleanup.pdf",
                    "message": "Opening Disk Cleanup Guide..."}
        if value == "TS_SlowPC_No":
            return {"status": "create_ticket", "category": "Hardware - Desktop",
                    "technician": "Desktop Hardware Support",
                    "description_add": " - Slow PC; C: Drive NOT full."}

        if value in ("TS_Laptop_Step2_Yes", "TS_Laptop_Step2_No"):
            s = S["TS_Laptop_Power"]["steps"]["step2"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value in ("TS_Laptop_Step3_Yes", "TS_Laptop_Step3_No"):
            s = S["TS_Laptop_Power"]["steps"]["step3"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value in ("TS_Laptop_Finish_Yes", "TS_Laptop_Finish_No"):
            f = S["TS_Laptop_Power"]["steps"]["finish"]
            return {"status": "create_ticket", "category": f["category"],
                    "technician": f["technician"],
                    "description_add": " - Completed laptop power troubleshooting."}

        if value == "TS_Net_Step2_Single":
            s = S["TS_NoInternet"]["steps"]["step2_single"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Net_Step2_All":
            s = S["TS_NoInternet"]["steps"]["step2_all"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Net_Finish_Resolved":
            return {"status": "resolved", "message": "✅ Issue resolved by restarting network adapter."}
        if value == "TS_Net_Finish_Ticket":
            return {"status": "create_ticket", "category": "Network",
                    "technician": "Network Admin",
                    "description_add": " - Completed network troubleshooting."}

        if value == "TS_Printer_Step2_Ready":
            s = S["TS_PrinterNotWorking"]["steps"]["step2_ready"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Printer_Step2_Offline":
            return {"status": "create_ticket", "category": "Printer",
                    "technician": "Printer Support",
                    "description_add": " - Printer showing Offline."}
        if value == "TS_Printer_Finish_Driver":
            return {"status": "create_ticket", "category": "Printer",
                    "technician": "Printer Support",
                    "description_add": " - Test page prints but PC cannot. Likely driver issue."}
        if value == "TS_Printer_Finish_Ticket":
            return {"status": "create_ticket", "category": "Printer",
                    "technician": "Printer Support",
                    "description_add": " - Printer not printing even test page."}

        if value == "TS_Cash_Step2_Single":
            s = S["TS_Cashiering"]["steps"]["step2_single"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Cash_Step2_All":
            s = S["TS_Cashiering"]["steps"]["step2_all"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Cash_Step3_Single_ExtImpact":
            s = S["TS_Cashiering"]["steps"]["step3_single_ext"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Cash_Step3_Single_NoImpact":
            s = S["TS_Cashiering"]["steps"]["step3_single_noimpt"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}
        if value == "TS_Cash_Step3_All_Internal":
            s = S["TS_Cashiering"]["steps"]["step3_all_internal"]
            return {"status": "troubleshoot", "question": s["question"], "options": s["options"]}

        if value == "TS_Cash_Finish_Critical_All":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team", "force_priority": "priority_1",
                "description_add": (
                    " - [CRITICAL] ALL cashiering terminals affected. "
                    "External customers unable to complete transactions."
                )
            }
        if value == "TS_Cash_Finish_Critical_Redirect":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team", "force_priority": "priority_1",
                "description_add": " - [CRITICAL] Terminal down. Customers redirected temporarily."
            }
        if value == "TS_Cash_Finish_Critical_NoAlt":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team", "force_priority": "priority_1",
                "description_add": " - [CRITICAL] Terminal down. NO alternate. Emergency escalation required."
            }
        if value == "TS_Cash_Finish_Critical_Billing":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team", "force_priority": "priority_1",
                "description_add": " - [CRITICAL] Cashiering blocking end-of-day billing."
            }
        if value == "TS_Cash_Finish_AppFault":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team",
                "description_add": " - App error. Single terminal. No external customer impact."
            }
        if value == "TS_Cash_Finish_Frozen":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team",
                "description_add": " - App frozen. No error shown. No external customer impact."
            }
        if value == "TS_Cash_Finish_High":
            return {
                "status": "create_ticket", "category": "Cashiering",
                "technician": "POS Support Team",
                "description_add": " - Multiple terminals (internal only). Manual workaround possible."
            }

        return None


troubleshooter = TroubleshootingEngine()

# ============================================================
# CLASSIFIER
# ============================================================

class TicketClassifier:

    @staticmethod
    def force_keyword_category(description: str):
        d = description.lower()
        all_keywords = []
        for cat, keywords in KEYWORD_MAPPING.items():
            for kw in keywords:
                all_keywords.append((kw, cat))

        best_result  = None
        best_score   = 0
        best_len     = 0
        FUZZY_THRESHOLD = 75

        for kw, cat in all_keywords:
            if kw in d:
                if len(kw) > best_len:
                    best_len    = len(kw)
                    best_result = {
                        "category":        cat,
                        "confidence":      0.95,
                        "method":          "keyword_exact",
                        "matched_keyword": kw,
                        "_len":            len(kw)
                    }
                continue

            if len(kw) < 4:
                continue

            words = d.split()
            for word in words:
                if len(word) < 3:
                    continue
                score = fuzz.ratio(word, kw)
                if score >= FUZZY_THRESHOLD and score > best_score and len(kw) > best_len:
                    best_score  = score
                    best_len    = len(kw)
                    best_result = {
                        "category":        cat,
                        "confidence":      round(score / 100 * 0.90, 2),
                        "method":          "keyword_fuzzy",
                        "matched_keyword": kw,
                        "fuzzy_score":     score,
                        "_len":            len(kw)
                    }

        if best_result:
            best_result.pop("_len", None)
        return best_result

    @staticmethod
    def detect_vague_input(description: str) -> bool:
        vague = ["not working", "broken", "issue", "problem", "help", "doesn't work",
                 "can't", "unable", "fail", "error", "bug", "stuck", "freeze", "hang"]
        d     = description.lower().strip()
        count = sum(1 for k in vague if k in d)
        if len(d) < 30 and count > 0: return True
        if count >= 2:                return True
        return False

    @staticmethod
    def analyze_with_ai(description: str):
        d = description.lower().strip()

        if d == "other":
            return {
                "status": "clarify",
                "question": "What type of IT issue are you experiencing?",
                "suggestions": [
                    {"label": "Hardware Problem",       "category": "Hardware - Desktop"},
                    {"label": "Software/App Issue",     "category": "Software"},
                    {"label": "Network/Internet",       "category": "Network"},
                    {"label": "Email Issue",            "category": "Email"},
                    {"label": "Password/Login Problem", "category": "Password Issues"},
                    {"label": "Printer/Scanner Issue",  "category": "Printer"}
                ]
            }

        is_vague       = TicketClassifier.detect_vague_input(description)
        categories_str = "\n".join(f"- {cat}" for cat in CATEGORIES_DATABASE.keys())

        if is_vague:
            prompt = f"""You are an IT helpdesk assistant. The user's description is vague.
User said: "{description}"

Return ONLY a JSON object, no markdown, no explanation:
{{
  "status": "clarify",
  "question": "Can you tell me more about what is not working?",
  "suggestions": [
    {{"label": "Laptop Hardware Issue",    "category": "Hardware - Laptop"}},
    {{"label": "Desktop Hardware Issue",   "category": "Hardware - Desktop"}},
    {{"label": "Software / App Issue",     "category": "Software"}},
    {{"label": "Network / Internet",       "category": "Network"}},
    {{"label": "Password / Login Issue",   "category": "Password Issues"}},
    {{"label": "Something Else",           "category": "General"}}
  ]
}}"""
        else:
            prompt = f"""You are an IT helpdesk ticket classifier.

The user reported this issue (may contain typos or informal language):
"{description}"

Classify it into EXACTLY ONE category from the list below.
Even if there are spelling mistakes, pick the closest matching category.

Available categories:
{categories_str}

Rules:
1. Return ONLY a valid JSON object — no markdown, no backticks, no explanation.
2. The "category" value must exactly match one of the category names above.
3. If unsure, pick the most likely category rather than saying unknown.

JSON format:
{{"status": "success", "category": "EXACT_CATEGORY_NAME", "confidence": 0.85, "reason": "brief reason"}}"""

        print(f"  🤖 Calling HuggingFace [{MODEL_ID}] for: '{description[:60]}'")
        output = query_huggingface(prompt)

        if not output:
            return {
                "status": "clarify",
                "question": "Could not analyze. Please select a category:",
                "suggestions": [
                    {"label": "Hardware Issue",   "category": "Hardware - Desktop"},
                    {"label": "Network Issue",    "category": "Network"},
                    {"label": "Software Problem", "category": "Software"},
                    {"label": "Email Issue",      "category": "Email"},
                    {"label": "Password Issue",   "category": "Password Issues"},
                    {"label": "Other",            "category": "General"}
                ]
            }

        print(f"  🤖 AI raw output: {output[:200]}")

        try:
            clean = re.sub(r"```(?:json)?", "", output).strip().rstrip("`").strip()
            match = re.search(r'\{.*?\}', clean, re.DOTALL)
            if match:
                result = json.loads(match.group(0))
                if result.get("status") == "success":
                    cat = result.get("category", "")
                    if cat not in CATEGORIES_DATABASE:
                        result["category"] = "General"
                return result
        except Exception as e:
            print(f"  ❌ AI JSON parse error: {e}")

        return {"status": "success", "category": "General", "confidence": 0.50}

    @staticmethod
    def assign_priority(description: str) -> str:
        d = description.lower()
        if any(k in d for k in PRIORITY_KEYWORDS["critical"]): return "critical"
        if any(k in d for k in PRIORITY_KEYWORDS["high"]):     return "high"
        if any(k in d for k in PRIORITY_KEYWORDS["low"]):      return "low"
        return "medium"

    @staticmethod
    def is_it_related(description: str) -> bool:
        it_kw = [
            "computer", "laptop", "desktop", "email", "password", "network", "wifi", "internet",
            "printer", "software", "hardware", "monitor", "keyboard", "mouse", "login",
            "application", "system", "file", "crash", "error", "bug", "install", "update",
            "backup", "device", "screen", "power", "battery", "connection", "server",
            "database", "account", "security", "virus", "malware", "disk", "memory",
            "processor", "cable", "port", "usb", "ethernet", "vpn", "phone", "tablet",
            "mobile", "app", "website", "browser", "download", "deleted", "missing",
            "corrupt", "broken", "offline", "slow", "freeze", "hang",
            "not working", "doesn't work", "problem", "issue", "help",
            "cctv", "surveillance", "camera"
        ]
        d = description.lower().strip()
        if len(d) < 5: return False
        words = d.split()
        for word in words:
            if len(word) < 4:
                continue
            for kw in it_kw:
                if fuzz.ratio(word, kw) >= 80:
                    return True
        return any(kw in d for kw in it_kw)

    @staticmethod
    def classify(description: str):
        print(f"\nDEBUG ===== classify: '{description}' =====")

        RESOURCE_INTENTS = [
            {"triggers": ["password issue", "password problem", "cant login", "login issue","pasword issue","pasword problem",
                          "forgot password", "reset password", "change password"],
             "response": {"status": "open_pdf",
                          "pdf_url": "/How%20to%20Domain%20Account%20Password%20Reset.pdf",
                          "message": "Opening Domain Password Reset Guide..."}},
            {"triggers": ["proxy", "internet settings", "configure proxy", "proxy setting"],
             "response": {"status": "open_pdf",
                          "pdf_url": "/How%20to%20configure%20proxy%20settings.pdf",
                          "message": "Opening Proxy Configuration Guide..."}},
            {"triggers": ["ie mode", "edge compatible", "internet explorer mode",
                          "compatibility mode", "clarity not working"],
             "response": {"status": "open_pdf",
                          "pdf_url": "/Internet%20Explorer%20mode%20in%20Microsoft%20Edge.pdf",
                          "message": "Opening IE Mode in Edge Guide..."}},
            {"triggers": ["shared mailbox", "access shared mail", "open shared mailbox", "group email"],
             "response": {"status": "open_pdf",
                          "pdf_url": "/User%20guide%20for%20access%20shared%20mailbox.pdf",
                          "message": "Opening Shared Mailbox Access Guide..."}},
            {"triggers": ["bss password", "oss password", "clarity password", "geneva password"],
             "response": {"status": "open_pdf",
                          "pdf_url": "/BSS%20OSS%20Domain%20Password%20reset.pdf",
                          "message": "Opening BSS/OSS Password Reset Guide..."}}
        ]

        d = description.lower()
        for intent in RESOURCE_INTENTS:
            if any(t in d for t in intent["triggers"]):
                return intent["response"]

        if not TicketClassifier.is_it_related(description):
            return {
                "status": "clarify", "reason": "non_it_related",
                "question": "Your input doesn't seem IT-related. Could you clarify?",
                "options": ["Hardware - Desktop", "Hardware - Laptop", "Software", "Network",
                            "Email", "Password Issues", "Printer", "Other"],
                "method": "fallback_mechanism"
            }

        ts = troubleshooter.check_trigger(description)
        if ts:
            return ts

        vague_phrases = ["not work", "doesn't work", "not working", "broken", "issue", "problem"]
        if any(vp in d for vp in vague_phrases):
            specific_map = {
                "cctv": "CCTV System", "surveillance": "CCTV System", "security camera": "CCTV System",
                "laptop": "Hardware - Laptop", "desktop": "Hardware - Desktop",
                "monitor": "Hardware - Desktop", "display": "Hardware - Desktop",
                "printer": "Printer", "scanner": "Scanner",
                "software": "Software", "application": "Software",
                "network": "Network", "wifi": "Network", "internet": "Network",
                "email": "Email", "password": "Password Issues", "login": "Password Issues",
                "vdi": "VDI", "operating system": "Operating System"
            }
            for kw in sorted(specific_map, key=len, reverse=True):
                if kw in d:
                    return {"category": specific_map[kw], "confidence": 0.95,
                            "method": "special_case_vague_specific"}

        kw = TicketClassifier.force_keyword_category(description)
        if kw and kw["confidence"] >= 0.70:
            return kw

        print(f"  ⚡ No keyword match — escalating to HuggingFace AI [{MODEL_ID}]")
        ai = TicketClassifier.analyze_with_ai(description)
        if ai.get("status") == "success":
            return {
                "category":   ai.get("category", "General"),
                "confidence": ai.get("confidence", 0.75),
                "method":     "ai_huggingface"
            }

        return {
            "status": "clarify", "reason": "low_confidence",
            "question": "Could you clarify the issue? Select the most relevant category:",
            "options": ["Hardware - Desktop", "Hardware - Laptop", "Software", "Network",
                        "Email", "Cashiering", "Printer", "Scanner", "Password Issues",
                        "VDI", "Operating System", "Security", "Power", "CRM", "ERP", "Other"],
            "method": "fallback_mechanism"
        }


classifier = TicketClassifier()

# ============================================================
# SLA HELPER
# ============================================================

def build_ticket_with_sla(description: str, category: str, reporter_role: str = "") -> dict:
    tech     = TECHNICIANS.get(category, TECHNICIANS["General"])
    sla_info = PriorityEngine.assign_priority(description, reporter_role)
    return {
        "description":   description,
        "category":      category,
        "technician":    tech,
        "reporter_role": reporter_role,
        "sla_info":      sla_info
    }

# ============================================================
# FLASK APP
# ============================================================

app = Flask(__name__)
CORS(app)

# ============================================================
# ROUTES
# ============================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        "status":        "healthy",
        "service":       "Sdesk API",
        "model":         MODEL_ID,
        "scenarios":     len(troubleshooter.SCENARIOS),
        "categories":    len(CATEGORIES_DATABASE),
        "total_tickets": len(db.tickets),
        "sla_config":    {k: {"label": v["label"],
                               "response": v["response_display"],
                               "resolution": v["resolution_display"]}
                          for k, v in PRIORITY_CONFIG.items()}
    })


@app.route('/api/sla', methods=['GET'])
def get_sla_config():
    return jsonify({
        "status":     "success",
        "sla_config": PRIORITY_CONFIG,
        "priority_rules": {
            "priority_1_roles":     SENIOR_MANAGEMENT_ROLES,
            "priority_2_roles":     GM_DGM_ROLES,
            "priority_1_scenarios": list(CRITICAL_SCENARIO_KEYWORDS.keys())
        }
    })


@app.route('/api/ticket', methods=['POST'])
def handle_ticket_request():
    try:
        data          = request.json
        action        = data.get('action', 'create')
        description   = data.get('description', '').strip()
        reporter_role = data.get('reporter_role', '').strip()
        print(f"\n🔹 REQUEST: action={action}  desc='{description}'  role='{reporter_role}'")

        if action == 'get_subcategories':
            cat = data.get('category', '').strip()
            if not cat:
                return jsonify({"error": "Category required"}), 400
            subs = CATEGORIES_DATABASE.get(cat, {}).get("subcategories", [])
            return jsonify({"status": "subcategories_found" if subs else "no_subcategories",
                            "category": cat, "subcategories": subs})

        elif action in ['clarify', 'troubleshoot', 'subcategory_select']:
            sel_cat = data.get('selected_category', '')
            sel_sub = data.get('selected_subcategory', '')

            if sel_cat.startswith("TS_"):
                nxt = troubleshooter.get_next_step(sel_cat)
                if nxt:
                    if nxt["status"] == "create_ticket":
                        final_desc  = description + nxt.get("description_add", "")
                        cat         = nxt["category"]
                        forced_pri  = nxt.get("force_priority")
                        ticket_data = build_ticket_with_sla(final_desc, cat, reporter_role)
                        if forced_pri:
                            cfg = PRIORITY_CONFIG[forced_pri]
                            now = datetime.now()
                            ticket_data["sla_info"] = {
                                "priority_key":           forced_pri,
                                "priority_level":         cfg["level"],
                                "priority_label":         cfg["label"],
                                "sla_response_time":      cfg["response_display"],
                                "sla_resolution_time":    cfg["resolution_display"],
                                "sla_response_minutes":   cfg["response_minutes"],
                                "sla_resolution_minutes": cfg["resolution_minutes"],
                                "response_deadline":      (now + timedelta(minutes=cfg["response_minutes"])).isoformat(),
                                "resolution_deadline":    (now + timedelta(minutes=cfg["resolution_minutes"])).isoformat(),
                                "sla_breached":           False
                            }
                        ticket = db.create(ticket_data)
                        return jsonify({
                            "status":     "success",
                            "ticket":     ticket,
                            "technician": ticket["technician"],
                            "priority":   ticket["priority_label"],
                            "sla": {
                                "response_time":      ticket["sla_response_time"],
                                "resolution_time":    ticket["sla_resolution_time"],
                                "response_deadline":  ticket["response_deadline"],
                                "resolution_deadline":ticket["resolution_deadline"]
                            },
                            "message": (
                                f"Ticket {ticket['id']} routed to {ticket['technician']} | "
                                f"{ticket['priority_label']} | "
                                f"Response: {ticket['sla_response_time']} | "
                                f"Resolution: {ticket['sla_resolution_time']}"
                            )
                        }), 201
                    return jsonify(nxt)

            if not sel_cat:
                return jsonify({"error": "Category selection required"}), 400

            final_desc  = f"{description} - {sel_sub}" if sel_sub else description
            ticket_data = build_ticket_with_sla(final_desc, sel_cat, reporter_role)
            ticket      = db.create(ticket_data)
            return jsonify({
                "status":     "success",
                "ticket":     ticket,
                "technician": ticket["technician"],
                "priority":   ticket["priority_label"],
                "sla": {
                    "response_time":      ticket["sla_response_time"],
                    "resolution_time":    ticket["sla_resolution_time"],
                    "response_deadline":  ticket["response_deadline"],
                    "resolution_deadline":ticket["resolution_deadline"]
                },
                "message": (
                    f"Ticket {ticket['id']} routed to {ticket['technician']} | "
                    f"{ticket['priority_label']} | "
                    f"Response: {ticket['sla_response_time']} | "
                    f"Resolution: {ticket['sla_resolution_time']}"
                )
            }), 201

        else:
            if not description:
                return jsonify({"error": "Description required"}), 400

            result = classifier.classify(description)
            if result.get("status") in ("troubleshoot", "open_pdf", "clarify"):
                return jsonify(result)

            cat         = result.get("category", "General")
            ticket_data = build_ticket_with_sla(description, cat, reporter_role)
            ticket      = db.create(ticket_data)
            return jsonify({
                "status":     "success",
                "ticket":     ticket,
                "technician": ticket["technician"],
                "confidence": result.get("confidence", 0.9),
                "priority":   ticket["priority_label"],
                "sla": {
                    "response_time":      ticket["sla_response_time"],
                    "resolution_time":    ticket["sla_resolution_time"],
                    "response_deadline":  ticket["response_deadline"],
                    "resolution_deadline":ticket["resolution_deadline"]
                },
                "message": (
                    f"Ticket {ticket['id']} routed to {ticket['technician']} | "
                    f"{ticket['priority_label']} | "
                    f"Response: {ticket['sla_response_time']} | "
                    f"Resolution: {ticket['sla_resolution_time']}"
                )
            }), 201

    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route('/api/stats', methods=['GET'])
def get_stats():
    stats = db.get_stats()
    return jsonify({"status": "success", "stats": stats})


@app.errorhandler(404)
def not_found(e):    return jsonify({"error": "Not found"}), 404
@app.errorhandler(500)
def server_error(e): return jsonify({"error": "Internal server error"}), 500

# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    print("=" * 60)
    print("  SDESK  –  IT Helpdesk Automation")
    print("=" * 60)
    print(f"  Model      : {MODEL_ID}")
    print(f"  Categories : {len(CATEGORIES_DATABASE)}")
    print(f"  TS Flows   : {len(troubleshooter.SCENARIOS)}")
    print(f"  SLA Tiers  : {len(PRIORITY_CONFIG)}")
    print("  Fuzzy      : rapidfuzz (threshold=75)")
    print("  Server     : http://localhost:5000")
    print("=" * 60)
    app.run(port=5000, debug=True)