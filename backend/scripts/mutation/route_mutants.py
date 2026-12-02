"""Hand-made mutants for FastAPI route functions (mutmut 3 skips decorated functions).

Each mutant replaces one piece of code in a route, runs the matching test files, and restores the file.
Killed = the tests failed. Survived = all tests still passed.

Usage (in the backend folder): python route_mutants.py [results.md]
"""
import subprocess
import sys
import time
from pathlib import Path

TESTS = {
    "app/api/properties.py": ["tests/test_properties.py"],
    "app/api/profile.py": ["tests/test_profile.py"],
    "app/api/auth.py": ["tests/test_auth.py", "tests/test_forgot_password.py"],
    "app/api/ai_search.py": ["tests/test_ai_search.py", "tests/test_ai_search_unit.py"],
}

# (id, file, what it simulates, original text, mutated text, which occurrence (1-based))
MUTANTS = [
    ("RM-01", "app/api/properties.py", "list: status filter inverted",
     "query.filter(Property.status == status)", "query.filter(Property.status != status)", 1),
    ("RM-02", "app/api/properties.py", "list: city filter needs exact match",
     'Property.city.ilike(f"%{city}%")', 'Property.city.ilike(f"{city}")', 1),
    ("RM-03", "app/api/properties.py", "list: min budget >= changed to >",
     "Property.monthly_rent >= budget_min", "Property.monthly_rent > budget_min", 1),
    ("RM-04", "app/api/properties.py", "list: max budget <= changed to <",
     "Property.monthly_rent <= budget_max", "Property.monthly_rent < budget_max", 1),
    ("RM-05", "app/api/properties.py", "list: skip (offset) ignored",
     "query.offset(skip).limit(limit)", "query.limit(limit)", 1),
    ("RM-06", "app/api/properties.py", "my listings: other owners' listings returned",
     "Property.owner_id == current_user.id", "Property.owner_id != current_user.id", 1),
    ("RM-07", "app/api/properties.py", "create: saved as draft instead of published",
     'status="published")', 'status="draft")', 1),
    ("RM-08", "app/api/properties.py", "details: 404 check removed",
     "    if not prop:\n        raise HTTPException(status_code=404", "    if False:\n        raise HTTPException(status_code=404", 1),
    ("RM-09", "app/api/properties.py", "edit: owner check removed",
     "if prop.owner_id != current_user.id:", "if False:", 1),
    ("RM-10", "app/api/properties.py", "delete: owner check removed",
     "if prop.owner_id != current_user.id:", "if False:", 2),
    ("RM-11", "app/api/profile.py", "profile: role not returned",
     'role[0] if role else None', 'None', 1),
    ("RM-12", "app/api/profile.py", "edit profile: first name ignored",
     "if profile_in.first_name: current_user.first_name = profile_in.first_name",
     "pass", 1),
    ("RM-13", "app/api/profile.py", "change password: current password check inverted",
     "if not verify_password(data.current_password", "if verify_password(data.current_password", 1),
    ("RM-14", "app/api/profile.py", "change password: same-password check removed",
     "if data.new_password == data.current_password:", "if False:", 1),
    ("RM-15", "app/api/profile.py", "change password: old password saved again",
     "get_password_hash(data.new_password)", "get_password_hash(data.current_password)", 1),
    ("RM-16", "app/api/profile.py", "change password: Google-only check removed",
     "if not current_user.password_hash:", "if False:", 1),
    ("RM-17", "app/api/profile.py", "preferences: city never saved",
     "if pref_in.city is not None: pref.city = pref_in.city", "pass", 1),
    ("RM-18", "app/api/profile.py", "preferences: another user's row read",
     "RentalPreference.user_id == current_user.id).first()\n    if not pref:\n        return",
     "RentalPreference.user_id != current_user.id).first()\n    if not pref:\n        return", 1),
    ("RM-19", "app/api/auth.py", "register: duplicate email check removed",
     "    if existing_user:\n        raise HTTPException(\n            status_code=400,",
     "    if False:\n        raise HTTPException(\n            status_code=400,", 1),
    ("RM-20", "app/api/auth.py", "register: OTP 'verified' check removed",
     "if not otp_record.is_verified:", "if False:", 1),
    ("RM-21", "app/api/auth.py", "register: chosen role ignored",
     "role=user_in.role", 'role="tenant"', 1),
    ("RM-22", "app/api/auth.py", "login: inactive check removed",
     "    if not user.is_active:\n        raise HTTPException(\n            status_code=status.HTTP_400_BAD_REQUEST, \n            detail=\"Inactive user account\"",
     "    if False:\n        raise HTTPException(\n            status_code=status.HTTP_400_BAD_REQUEST, \n            detail=\"Inactive user account\"", 1),
    ("RM-23", "app/api/auth.py", "google: other-Google-account conflict check removed",
     "if user and user.google_sub and user.google_sub != google_sub:", "if False:", 1),
    ("RM-24", "app/api/auth.py", "google: email_verified not checked",
     'or idinfo.get("email_verified") is not True', "or False", 1),
    ("RM-25", "app/api/auth.py", "google: missing client id not checked",
     "    if not client_id:\n", "    if False:\n", 1),
    ("RM-26", "app/api/auth.py", "forgot password: inactive accounts get a code",
     "if not user or not user.is_active:", "if not user:", 1),
    ("RM-27", "app/api/auth.py", "reset password: new hash not saved",
     "user.password_hash = get_password_hash(payload.new_password)", "pass", 1),
    ("RM-28", "app/api/auth.py", "send signup OTP: cooldown skipped",
     "    _enforce_otp_resend_cooldown(latest, now)\n\n    otp = f\"{secrets.randbelow(1_000_000):06d}\"\n    db.execute(\n        update(EmailVerificationOtp)",
     "    pass\n\n    otp = f\"{secrets.randbelow(1_000_000):06d}\"\n    db.execute(\n        update(EmailVerificationOtp)", 1),
    ("RM-29", "app/api/auth.py", "register: old OTPs not used up",
     ".values(used_at=now)\n    )\n\n    # 5. Save atomically", ".values(used_at=None)\n    )\n\n    # 5. Save atomically", 1),
    ("RM-30", "app/api/ai_search.py", "history: other users' sessions listed",
     "stmt = select(SearchSession).where(SearchSession.user_id == current_user.id)",
     "stmt = select(SearchSession)", 1),
    ("RM-31", "app/api/ai_search.py", "clear history: deletes everyone's sessions",
     "delete(SearchSession).where(SearchSession.user_id == current_user.id)", "delete(SearchSession)", 1),
    ("RM-32", "app/api/ai_search.py", "query: user's min match score ignored",
     "min_match_score=payload.min_match_score", "min_match_score=50", 1),
    ("RM-33", "app/api/ai_search.py", "history: oldest first instead of newest",
     "stmt.order_by(SearchSession.updated_at.desc())", "stmt.order_by(SearchSession.updated_at.asc())", 1),
    ("RM-34", "app/api/ai_search.py", "history search: only title searched",
     "                SearchSession.preview_prompt.ilike(pattern),\n", "", 1),
]


def replace_nth(text, old, new, n):
    start = -1
    for _ in range(n):
        start = text.find(old, start + 1)
        if start == -1:
            raise ValueError("pattern not found")
    return text[:start] + new + text[start + len(old):]


def main():
    results = []
    for mid, path, desc, old, new, nth in MUTANTS:
        src = Path(path)
        original = src.read_text(encoding="utf-8")
        mutated = replace_nth(original, old, new, nth)
        src.write_text(mutated, encoding="utf-8")
        t0 = time.time()
        try:
            proc = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "-W", "ignore",
                                   *TESTS[path]], capture_output=True, text=True, timeout=600)
        finally:
            src.write_text(original, encoding="utf-8")
        status = "killed" if proc.returncode == 1 else ("survived" if proc.returncode == 0 else f"error {proc.returncode}")
        failed = [l.split(" ")[1] for l in proc.stdout.splitlines() if l.startswith("FAILED ")][:1]
        results.append((mid, path, desc, status, failed[0] if failed else "", round(time.time() - t0, 1)))
        print(results[-1], flush=True)

    killed = sum(r[3] == "killed" for r in results)
    print(f"\n{killed}/{len(results)} killed")
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as out:
            out.write("| ID | File | Mutation | Result | First failing test |\n|---|---|---|---|---|\n")
            for mid, path, desc, status, failed, _ in results:
                out.write(f"| {mid} | `{path.split('/')[-1]}` | {desc} | {status} | `{failed}` |\n")
            out.write(f"\n{killed} / {len(results)} killed\n")


if __name__ == "__main__":
    main()
