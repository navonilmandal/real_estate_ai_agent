import sys
import io

# Force UTF-8 stdout encoding for Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from app.db.database import SessionLocal
from app.db.models import LeadModel, SiteVisitBookingModel, HumanCallbackModel, FollowUpModel, ChatMessageModel


def view_all_data():
    db = SessionLocal()
    try:
        leads = db.query(LeadModel).all()
        bookings = db.query(SiteVisitBookingModel).all()
        callbacks = db.query(HumanCallbackModel).all()

        print("\n========================================================")
        print("                NORTHSTAR HOMES DATABASE                ")
        print("========================================================")

        # 1. LEADS TABLE
        print(f"\n[REGISTERED LEADS] ({len(leads)} Total):")
        print("-" * 80)
        if not leads:
            print("No leads recorded yet.")
        else:
            for l in leads:
                print(f"* Lead ID       : {l.lead_id}")
                print(f"  Session ID    : {l.session_id}")
                print(f"  Customer Name : {l.name or 'Not specified'}")
                print(f"  Phone Number  : {l.phone or 'Not provided'}")
                print(f"  Email Address : {l.email or 'Not provided'}")
                print(f"  Config Interest: {l.configuration or 'Not specified'}")
                print(f"  Budget        : {l.budget or 'Not specified'}")
                print(f"  Site Visit    : {l.site_visit_status}")
                print(f"  Human Call Req: {l.human_requested}")
                print(f"  Opted Out     : {l.opted_out}")
                print("-" * 80)

        # 2. SITE VISIT BOOKINGS TABLE
        print(f"\n[SITE VISIT BOOKINGS] ({len(bookings)} Total):")
        print("-" * 80)
        if not bookings:
            print("No site visit bookings recorded yet.")
        else:
            for b in bookings:
                print(f"* Booking ID    : {b.booking_id}")
                print(f"  Lead ID       : {b.lead_id}")
                print(f"  Customer Name : {b.customer_name or 'Valued Client'}")
                print(f"  Phone Number  : {b.phone}")
                print(f"  Email Address : {b.email or 'Not provided'}")
                print(f"  Visit Date    : {b.visit_date}")
                print(f"  Visit Time    : {b.visit_time}")
                print(f"  Assigned Agent: Garry")
                print(f"  Status        : {b.status}")
                print("-" * 80)

        # 3. HUMAN CALLBACK REQUESTS TABLE
        print(f"\n[HUMAN CALLBACK REQUESTS] ({len(callbacks)} Total):")
        print("-" * 80)
        if not callbacks:
            print("No human callback requests recorded yet.")
        else:
            for c in callbacks:
                print(f"* Callback ID   : {c.callback_id}")
                print(f"  Customer Name : {c.customer_name or 'Not specified'}")
                print(f"  Phone Number  : {c.phone}")
                print(f"  Email Address : {c.email or 'Not provided'}")
                print(f"  Status        : {c.status}")
                print("-" * 80)

        print("\n========================================================\n")
    finally:
        db.close()


if __name__ == "__main__":
    view_all_data()
