from datetime import datetime, timezone
from typing import Any


def build_email_master_document(
    upload_batch: str,
    is_duplicate: bool,
    uploaded_by: str,
    uploaded_by_name: str,
    row: dict[str, Any],
) -> dict[str, Any]:
    """
    Permanent email record (GLOBAL POOL).  Never mutated after creation except for
    usedInProfiles (updated when a profile list is generated).
    
    Global: All employees can see and use this email.
    Tracking: uploadedBy records who contributed the data.
    """
    now = datetime.now(timezone.utc)
    return {
        # Upload tracking
        "uploadBatch": upload_batch,
        "uploadedBy": uploaded_by,
        "uploadedByName": uploaded_by_name,
        "uploadedDate": now,
        # Duplicate handling (global)
        "isDuplicate": is_duplicate,
        "duplicateOf": None,  # Will be set if this is a duplicate
        # Contact fields
        "fullName": row.get("fullName", ""),
        "email": row["email"],
        "university": row.get("university", ""),
        "universityLink": row.get("universityLink", ""),
        "website": row.get("website", ""),
        "publisher": row.get("publisher", ""),
        "journalName": row.get("journalName", ""),
        "journalSourceWebsite": row.get("journalSourceWebsite", ""),
        "googleScholarLink": row.get("googleScholarLink", ""),
        "country": (row.get("country") or "").strip().upper(),
        "state": row.get("state", "").strip().upper(),
        "city": row.get("city", "").strip().upper(),
        "domain": row.get("domain", "").strip().upper(),
        "domain_group": row.get("domain_group") or [],
        "industry": row.get("industry", "").strip().upper(),
        "designation": row.get("designation", "").strip().upper(),
        "phone": row.get("phone", ""),
        "linkedin": row.get("linkedin", ""),
        "citation": row.get("citation", ""),
        "mailSource": row.get("mailSource", ""),
        # Profile usage tracking
        # List of { profileId, employeeId, usedDate }
        "usedInProfiles": [],
        "profileNames": [],
        
        # Employee assignment tracking (NEW FIELDS)
        "inProfileEmails": False,        # YES/NO - Is it currently locked in a profile?
        "usedByEmployeeIds": [],         # List of employee IDs who claimed this email
        "usedByEmployeeNames": [],       # List of employee names who claimed this email
        "usageCount": 0,                 # How many times this email has been used
        "assignedDate": None,            # When assigned to current employee
        "lastUsedAt": None,               # When the email was successfully sent

        # Reply tracking
        "hasReply": False,
        "replyReason": None,
        "replyCustomReason": None,
        "replyMarkedAt": None,
        "replyMarkedBy": None,
        "replyMarkedByName": None,
        
        "createdAt": now,
        "updatedAt": now,
    }
