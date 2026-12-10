import sys
import asyncio
from pathlib import Path
import streamlit as st

sys.path.insert(0, str(Path.cwd()))
from agents.review_agent import get_invoice_status


def show_claim_milestones(status: str) -> None:
    """Visualise the invoice review status in status section"""
    
    stages = ["Draft", "Submitted", "Under Review", "Approved", "Paid"]

    if status == "Rejected":
        stages = ["Draft", "Submitted", "Under Review", "Rejected"]

    if status not in stages:
        st.warning("Claim status is unavailable.")
        return
    
    current_index = stages.index(status)
    milestones = []

    for index, stage in enumerate(stages):
        label = stage
        marker = str(index + 1)
        state = "pending"
        current = ""

        if index < current_index:
            state = "complete"
            marker = "✓"
        elif index == current_index:
            state = "active"
            current = ' aria-current="step"'
            if stage == "Rejected":
                state = "rejected"
                marker = "×"
        elif stage == "Approved":
            label = "Approved"

        milestones.append(
            f'<li class="{state}"{current}>'
            f'<span class="dot" aria-hidden="true">{marker}</span>'
            f'<span class="label">{label}</span>'
            '</li>'
        )

    st.html("""
    <style>
    .claim-track { overflow-x: auto; padding: 8px 0; }
    .claim-track ol {
        display: flex;
        min-width: 520px;
        margin: 0;
        padding: 0;
        list-style: none;
    }
    .claim-track li {
        position: relative;
        flex: 1;
        text-align: center;
        font-size: 0.875rem;
    }
    .claim-track li:not(:last-child)::after {
        content: "";
        position: absolute;
        top: 16px;
        left: calc(50% + 20px);
        width: calc(100% - 40px);
        height: 3px;
        background: #cbd5e1;
    }
    .claim-track li.complete::after { background: #15803d; }
    .claim-track .dot {
        display: grid;
        place-items: center;
        width: 36px;
        height: 36px;
        margin: 0 auto 8px;
        border-radius: 50%;
        background: #e2e8f0;
        color: #475569;
        font-weight: 700;
    }
    .claim-track .complete .dot { background: #15803d; color: white; }
    .claim-track .active .dot   { background: #1d4ed8; color: white; }
    .claim-track .rejected .dot { background: #b91c1c; color: white; }
    .claim-track .active .label,
    .claim-track .rejected .label { font-weight: 700; }
    </style>
    """ + '<div class="claim-track"><ol aria-label="Claim milestones">'
        + "".join(milestones) + "</ol></div>")
  

def upload_invoice():
    """Read the uploaded invoice and review. Return the status Approved/Rejected"""

    comment = {
            "Draft": "Brows and upload your invoice. Only PDF format is allowed with max 10 MB size.",
            "Submitted": "Invoice uploaded successfully. Please submit for the reivew",
            "Under Review": "Please wait! Invoice under the AI Agent review. Agent validate the invoice and approve only when the conditions are met.",
            "Approved": "Your claim has been approved",
            "Rejected": "Your claim has been rejected",
            "Paid": "Payment has been initiated"
        }

    # ── session-state initialisation ───────────────────────────────────────
    if "claim_status" not in st.session_state:
        st.session_state["claim_status"] = "Draft"

    # Widget state is available at the top of each rerun, so we can update
    # the status *before* the milestone tracker renders.
    has_file = st.session_state.get("reimbursement_invoice") is not None

    if has_file and st.session_state["claim_status"] == "Draft":
        # File just attached → advance to Submitted
        st.session_state["claim_status"] = "Submitted"
    elif not has_file and st.session_state["claim_status"] == "Submitted":
        # File removed before submitting → revert to Draft
        st.session_state["claim_status"] = "Draft"
    elif not has_file and st.session_state["claim_status"] == "Under Review":
        # File removed before Review → revert to Draft
        st.session_state["claim_status"] = "Draft"
    elif has_file and st.session_state["claim_status"] == "Under Review":
        # Call the AI agent to review the invoice
        invoice_file = st.session_state["reimbursement_invoice"]
        invoice_path = Path(__file__).parent.parent / "data" / "invoice_uploaded.pdf"
        invoice_path.write_bytes(invoice_file.read())
        result = asyncio.run(get_invoice_status(str(invoice_path)))
        status = result["Status"]
        reason = result["Comment"]

        if status == "Approved":
            st.session_state["claim_status"] = "Paid"
        else:
            comment["Rejected"] = f"Your claim has been rejected: {reason}"
            st.session_state["claim_status"] = "Rejected"
    elif not has_file and st.session_state["claim_status"] == "Rejected":
            # Invoice rejected → revert to Draft
            st.session_state["claim_status"] = "Draft"
    elif not has_file and st.session_state["claim_status"] == "Paid":
                # Invoice rejected → revert to Draft
                st.session_state["claim_status"] = "Draft"
    

    # ── status tracker ─────────────────────────────────────────────────────
    status_container = st.container(height=250, border=True)
    with status_container:
        st.subheader("Claim Status")
        show_claim_milestones(st.session_state["claim_status"])
        st.write("**Comment:** ",comment[st.session_state["claim_status"]])
    # ── upload card ────────────────────────────────────────────────────────
    
    st.html("""
    <style>
    .st-key-invoice_upload_card {
        padding: 1.25rem;
        border: 2px dashed #6366f1;
        border-radius: 16px;
        background-color: rgba(99, 102, 241, 0.08);
    }
    </style>
    """)

    with st.container(key="invoice_upload_card"):
        st.subheader("Upload your invoice")
        st.caption("PDF only · Up to 10 MB")
        
        invoice = st.file_uploader(
            "Choose an invoice file",
            type=["pdf"],
            max_upload_size=10,
            label_visibility="collapsed",
            key="reimbursement_invoice",
        )
    
        if invoice is not None:
            st.success("File uploaded successfully")
            st.caption(f"{invoice.name} · {invoice.size / 1024:,.1f} KB")
        
        if st.button("Submit", type="primary", disabled=invoice is None 
                     or st.session_state["claim_status"] == "Under Review" 
                     or st.session_state["claim_status"] == "Approved"
                     or st.session_state["claim_status"] == "Rejected"
                     or st.session_state["claim_status"] == "Paid"):
            st.session_state["claim_status"] = "Under Review"
            st.rerun()

