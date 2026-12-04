import re
import streamlit as st
import pandas as pd
import access_control as ac

st.set_page_config(page_title="Zorba Online Meditation", page_icon="🧘", layout="wide")
ac.initialize()

# Simple public landing page. Customers continue to use the Tkinter application;
# the Streamlit sign-in below is for administrators only.
if "show_admin_login" not in st.session_state:
    st.session_state.show_admin_login = False

st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #f5f7f2 0%, #eef4f1 55%, #f7f1e8 100%);
    }
    .block-container {
        max-width: 1050px;
        padding-top: 2.5rem;
        padding-bottom: 3rem;
    }
    .hero {
        background: rgba(255,255,255,0.94);
        border: 1px solid #e4e9e2;
        border-radius: 24px;
        padding: 3.2rem 3rem;
        box-shadow: 0 14px 40px rgba(35, 62, 48, 0.08);
        text-align: center;
    }
    .eyebrow {
        color: #64816b;
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        margin-bottom: 0.9rem;
    }
    .hero h1 {
        color: #203d31;
        font-size: clamp(2.2rem, 5vw, 3.6rem);
        line-height: 1.12;
        margin: 0 0 1rem 0;
        font-weight: 750;
    }
    .hero p {
        color: #5d6d63;
        font-size: 1.12rem;
        line-height: 1.8;
        max-width: 720px;
        margin: 0 auto;
    }
    .feature {
        background: rgba(255,255,255,0.78);
        border: 1px solid #e6ebe5;
        border-radius: 16px;
        padding: 1.25rem 1.3rem;
        min-height: 145px;
    }
    .feature h3 {
        color: #294c3b;
        font-size: 1.08rem;
        margin: 0 0 0.45rem 0;
    }
    .feature p {
        color: #66746a;
        font-size: 0.96rem;
        line-height: 1.6;
        margin: 0;
    }
    .footer-note {
        color: #78847b;
        text-align: center;
        font-size: 0.86rem;
        padding-top: 1.5rem;
    }
    div.stButton > button[kind="primary"] {
        background: #315c45;
        border: 0;
        border-radius: 999px;
        padding: 0.65rem 1.7rem;
        font-weight: 650;
    }
    div.stButton > button[kind="primary"]:hover {
        background: #244a36;
        border: 0;
    }
</style>
""", unsafe_allow_html=True)

if not st.session_state.show_admin_login and not st.session_state.get("admin_authenticated"):
    st.markdown("""
    <div class="hero">
        <div class="eyebrow">Breathe · Relax · Reconnect</div>
        <h1>Zorba Online Meditation</h1>
        <p>
            Make space for calm, balance, and a healthier everyday rhythm.
            Explore the practice of meditation and take a few moments each day
            to reconnect with yourself.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")
    f1, f2, f3 = st.columns(3)
    with f1:
        st.markdown("""
        <div class="feature">
            <h3>🧘 Mindful Moments</h3>
            <p>Pause, slow down, and bring your attention to the present moment.</p>
        </div>
        """, unsafe_allow_html=True)
    with f2:
        st.markdown("""
        <div class="feature">
            <h3>🌿 Everyday Balance</h3>
            <p>Build a simple, steady meditation habit at your own pace.</p>
        </div>
        """, unsafe_allow_html=True)
    with f3:
        st.markdown("""
        <div class="feature">
            <h3>✨ A Calmer You</h3>
            <p>Give yourself time to relax, reflect, and feel more centered.</p>
        </div>
        """, unsafe_allow_html=True)

    st.write("")
    st.markdown("<div style='text-align:center'>", unsafe_allow_html=True)
    if st.button("Administrator Login", type="primary", use_container_width=False):
        st.session_state.show_admin_login = True
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='footer-note'>Customer access is available through the Customer Hub desktop application.</div>",
        unsafe_allow_html=True
    )
    st.stop()

# Existing administrator setup / sign-in flow.
if not ac.has_admin():
    st.subheader("Create the first administrator")
    with st.form("first_admin"):
        username = st.text_input("Admin username")
        p1 = st.text_input("Admin password", type="password")
        p2 = st.text_input("Confirm password", type="password")
        go = st.form_submit_button("Create administrator", type="primary")
    if go:
        if not username.strip() or len(p1) < 12:
            st.error("Enter a username and a password with at least 12 characters.")
        elif p1 != p2:
            st.error("Passwords do not match.")
        else:
            try:
                ac.create_admin(username, p1)
                st.success("Administrator created. Sign in now.")
                st.session_state.show_admin_login = True
                st.rerun()
            except Exception as e:
                st.error(f"Could not create administrator: {e}")
    if st.button("← Back to home"):
        st.session_state.show_admin_login = False
        st.rerun()
    st.stop()

if not st.session_state.get("admin_authenticated"):
    st.subheader("Administrator sign in")
    with st.form("admin_login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        go = st.form_submit_button("Sign in", type="primary")
    if go:
        if ac.authenticate_admin(username, password):
            st.session_state.admin_authenticated = True
            st.rerun()
        st.error("Incorrect administrator username or password.")
    if st.button("← Back to home"):
        st.session_state.show_admin_login = False
        st.rerun()
    st.stop()

with st.sidebar:
    st.success("Administrator signed in")
    if st.button("Sign out"):
        st.session_state.admin_authenticated = False
        st.session_state.show_admin_login = False
        st.rerun()
    st.caption(f"Account database: {ac.DB_PATH}")
    st.caption("API: port 8765 · Streamlit: port 8501")

rows = ac.customers()
active = sum(1 for r in rows if r["user_id"] is not None and r["access_enabled"])
disabled = sum(1 for r in rows if r["user_id"] is not None and not r["access_enabled"])
a, b, c = st.columns(3)
a.metric("Customers", len(rows))
b.metric("Enabled accounts", active)
c.metric("Disabled accounts", disabled)

st.divider()
left, right = st.columns(2)
with left:
    st.subheader("Add customer and login")
    with st.form("add_customer", clear_on_submit=True):
        name = st.text_input("Customer name")
        email = st.text_input("Email")
        phone = st.text_input("Phone")
        uname = st.text_input("Login username")
        pwd = st.text_input("Temporary password", type="password")
        enabled = st.checkbox("Enable access immediately", value=True)
        go = st.form_submit_button("Create customer account", type="primary")
    if go:
        if not all(x.strip() for x in [name, email, phone, uname, pwd]):
            st.error("Complete every field.")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
            st.error("Enter a valid email address.")
        elif len(pwd) < 10:
            st.error("Temporary password must be at least 10 characters.")
        else:
            try:
                cid = ac.add_customer(name, email, phone, uname, pwd, enabled)
                st.success(f"Customer account created (ID {cid}). Share the username and temporary password securely.")
                st.rerun()
            except Exception as e:
                st.error(f"Could not create account: {e}")

with right:
    st.subheader("Update customer details")
    if rows:
        opts = {f"{r['customer_id']} — {r['name']} ({r['email']})": r for r in rows}
        chosen = st.selectbox("Select customer", list(opts))
        r = opts[chosen]
        with st.form("edit_customer"):
            n = st.text_input("Name", r["name"])
            em = st.text_input("Email", r["email"])
            ph = st.text_input("Phone", r["phone"])
            go = st.form_submit_button("Save customer details")
        if go:
            if not all(x.strip() for x in [n, em, ph]):
                st.error("All fields are required.")
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", em.strip()):
                st.error("Enter a valid email address.")
            else:
                ac.update_customer(r["customer_id"], n, em, ph)
                st.success("Customer updated.")
                st.rerun()
    else:
        st.info("Add your first customer.")

st.divider()
st.subheader("Customer accounts and access")
for r in rows:
    with st.container(border=True):
        c1, c2, c3 = st.columns([2, 1, 2])
        c1.markdown(f"**{r['name']}**  \\n{r['email']} · {r['phone']}  \\nUsername: `{r['username'] or 'Not created'}`")
        if r["user_id"] is None:
            c2.warning("No login account")
        elif r["access_enabled"]:
            c2.success("Access enabled")
        else:
            c2.error("Access disabled")
        c3.caption(f"Last login: {r['last_login_at'] or 'Never'}")
        if r["user_id"] is not None:
            x, y = st.columns(2)
            if x.button("Disable access" if r["access_enabled"] else "Enable access", key=f"toggle_{r['user_id']}"):
                ac.update_access(r["user_id"], not bool(r["access_enabled"]))
                st.rerun()
            with st.expander(f"Reset password — {r['name']}"):
                with st.form(f"reset_{r['user_id']}"):
                    newp = st.text_input("New password", type="password")
                    submit = st.form_submit_button("Reset password and revoke sessions")
                if submit:
                    if len(newp) < 10:
                        st.error("Use at least 10 characters.")
                    else:
                        ac.reset_password(r["user_id"], newp)
                        st.success("Password reset. Existing sessions revoked.")
                        st.rerun()
            if y.button("Revoke active sessions", key=f"revoke_{r['user_id']}"):
                ac.revoke_user_sessions(r["user_id"])
                st.success("Sessions revoked.")
                st.rerun()

st.divider()
st.subheader("Recent login activity")
events = ac.event_rows(200)
if events:
    df = pd.DataFrame([dict(x) for x in events])
    df = df.rename(columns={
        "event_at": "Time", "username": "Username", "event": "Event",
        "name": "Customer", "detail": "Details"
    })
    st.dataframe(df[["Time", "Customer", "Username", "Event", "Details"]],
                 use_container_width=True, hide_index=True)
else:
    st.info("No login events yet.")
